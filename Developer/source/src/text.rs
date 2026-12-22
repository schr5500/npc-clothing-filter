//! Words on screen outside the subtitles: phone messages, e-mails, web pages, the social feed,
//! menus. The game looks every such text up by its label in its text tables. A string leaves
//! the tables at two places only: the core lookup, and the resolver of the text objects that
//! bound texts, prompts and captions use. At both the string (in the table itself) gets the
//! same `****` as a subtitle, by the subtitle switches of each word kind. So every later
//! reader of that string sees it censored too.
//!
//! The original letters are kept, and put back when the switches change; each string is
//! checked once per content, so a lookup that repeats every frame costs a hash and no more.

use std::collections::HashMap;
use std::ffi::c_void;
use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};
use std::sync::Mutex;

use windows_sys::Win32::System::Diagnostics::Debug::WriteProcessMemory;
use windows_sys::Win32::System::Threading::GetCurrentProcess;

use crate::hook::{self, Patch, Regs};
use crate::{mem, parts, settings};

/// In the core text lookup (`label hash -> const char*`, used by the game's GetText and its
/// wrappers), at the common exit after `mov rax, rsi`: `add rsp, 0x40; pop rbx; pop rdi; pop rsi`
/// (then `ret`), `rax` = the string or 0.
const LOOKUP_EXIT: usize = 0x375_d2c2;
const LOOKUP_EXIT_BYTES: [u8; 7] = [0x48, 0x83, 0xc4, 0x40, 0x5b, 0x5f, 0x5e];

/// What a text object does with the table string it has just found (its only caller is the
/// resolver, `0xc3f3e0`): `rcx` = the object, `rdx` = the string. It then keeps the pointer or
/// makes its own copy with the parameters filled in, so the letters must change before it runs.
const OBJECT_TEXT: usize = 0xc3_fa80;
const OBJECT_TEXT_BYTES: [u8; 8] = [0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54];
/// In the object: bit 0 = the text was given by the caller (a name), it is in no table.
const OBJECT_FLAGS: usize = 0x2f;

static LOOKUPS: AtomicUsize = AtomicUsize::new(0);
static OBJECTS: AtomicUsize = AtomicUsize::new(0);
static CENSORED: AtomicUsize = AtomicUsize::new(0);
static UNWRITABLE: AtomicUsize = AtomicUsize::new(0);

struct Seen {
    /// The switches the strings were censored for.
    wanted: u8,
    /// Each string's place -> a hash of what it holds now (censored or clean).
    done: HashMap<usize, u64>,
    /// Censored strings: place -> (the game's letters, ours), to put back.
    original: HashMap<usize, (Vec<u8>, Vec<u8>)>,
}
static SEEN: Mutex<Option<Seen>> = Mutex::new(None);
/// Strings longer than this are left alone (no text the player reads is that long).
const MOST: usize = 8192;

fn fnv(b: &[u8]) -> u64 {
    b.iter().fold(0xcbf2_9ce4_8422_2325u64, |h, &c| (h ^ u64::from(c)).wrapping_mul(0x100_0000_01b3))
}

/// The NUL-terminated string at `at` (without its NUL), if readable and not too long.
pub(crate) fn read(at: usize) -> Option<Vec<u8>> {
    let mut out = Vec::new();
    let mut chunk = [0u8; 64];
    while out.len() < MOST {
        if !mem::bytes(at + out.len(), &mut chunk) {
            // The last piece may end right before an unreadable page.
            for k in 0..64 {
                let b = mem::u8(at + out.len())?;
                if b == 0 {
                    return Some(out);
                }
                out.push(b);
                if k == 63 {
                    break;
                }
            }
            continue;
        }
        match chunk.iter().position(|&b| b == 0) {
            Some(n) => {
                out.extend_from_slice(&chunk[..n]);
                return Some(out);
            }
            None => out.extend_from_slice(&chunk),
        }
    }
    None
}

fn write(at: usize, b: &[u8]) -> bool {
    let mut n = 0;
    // SAFETY: our own process; a page that cannot be written makes the call fail.
    let ok = unsafe { WriteProcessMemory(GetCurrentProcess(), at as *const c_void, b.as_ptr().cast(), b.len(), &mut n) };
    ok != 0 && n == b.len()
}

/// The switches for words in text: the subtitle ones.
fn wanted() -> u8 {
    crate::media::text_bits(settings::media())
}

/// One looked-up string.
fn check(at: usize) {
    check_for(at, wanted());
}
fn check_for(at: usize, wanted: u8) {
    let Ok(mut seen) = SEEN.lock() else { return };
    let seen = seen.get_or_insert_with(|| Seen { wanted, done: HashMap::new(), original: HashMap::new() });
    if seen.wanted != wanted {
        // The switches changed: the game's own letters back, then all is checked again.
        for (p, (game, ours)) in seen.original.drain() {
            if read(p).is_some_and(|now| now == ours) {
                write(p, &game);
            }
        }
        seen.done.clear();
        seen.wanted = wanted;
    }
    // SAFETY: the string the game's lookup has just returned for its own use.
    let now = unsafe { std::ffi::CStr::from_ptr(at as *const std::ffi::c_char) }.to_bytes();
    if now.len() > MOST {
        return;
    }
    let now = now.to_vec();
    let h = fnv(&now);
    if seen.done.get(&at) == Some(&h) {
        return;
    }
    if seen.done.len() > 1 << 18 {
        seen.done.clear();
    }
    let mut out = now.clone();
    let changed = if wanted != 0 && out.iter().any(u8::is_ascii_alphabetic) { crate::media::censor(&mut out, wanted) } else { 0 };
    if changed == 0 {
        seen.done.insert(at, h);
        return;
    }
    if !write(at, &out) {
        UNWRITABLE.fetch_add(1, Relaxed);
        seen.done.insert(at, h);
        return;
    }
    let k = CENSORED.fetch_add(1, Relaxed);
    if k < 200 {
        crate::media::note(format!("text censored ({changed} words): {}", String::from_utf8_lossy(&out)));
    }
    seen.done.insert(at, fnv(&out));
    // The latest one: a string that had this address before is gone with its table.
    seen.original.insert(at, (now, out));
}

unsafe extern "C" fn looked_up(regs: *mut Regs, _: usize, _: usize) {
    let _spent = crate::spent::on(crate::spent::TEXT);
    let at = unsafe { (*regs).rax } as usize;
    LOOKUPS.fetch_add(1, Relaxed);
    if at >= 0x1_0000 {
        check(at);
    }
}

/// The table string a text object found, or 0 for a text that is in no table.
fn table_text(object: usize, text: usize) -> usize {
    match mem::u8(object + OBJECT_FLAGS) {
        Some(flags) if flags & 1 == 0 && text >= 0x1_0000 => text,
        _ => 0,
    }
}

unsafe extern "C" fn object_text(regs: *mut Regs) {
    let _spent = crate::spent::on(crate::spent::BOUND);
    let (object, text) = unsafe { ((*regs).rcx as usize, (*regs).rdx as usize) };
    OBJECTS.fetch_add(1, Relaxed);
    let at = table_text(object, text);
    if at != 0 {
        check(at);
    }
}

/// Only counts and logs, never changes: listed words that still reach a text on screen, for
/// example in a name or a text that is in no table. In the update of an interface text, after
/// its final text was built at `rsp + 0x248` (0x1800 bytes).
#[cfg(feature = "full-log")]
mod shown {
    use super::*;
    pub(super) const PLACE: usize = 0x7b_edf2;
    pub(super) const BYTES: [u8; 9] = [0x48, 0x89, 0xf9, 0x4c, 0x89, 0xea, 0x41, 0x89, 0xc0];
    pub(super) static TEXTS: AtomicUsize = AtomicUsize::new(0);
    pub(super) static LEFT: AtomicUsize = AtomicUsize::new(0);

    pub(super) unsafe extern "C" fn built(regs: *mut Regs, _: usize, _: usize) {
        TEXTS.fetch_add(1, Relaxed);
        let wanted = wanted();
        if wanted == 0 {
            return;
        }
        // The stack pointer at the place is the address of `ret` (see `hook_mid`).
        let at = unsafe { std::ptr::addr_of!((*regs).ret) } as usize + 0x248;
        let Some(mut text) = read(at) else { return };
        if text.iter().any(u8::is_ascii_alphabetic) && crate::media::censor(&mut text, wanted) != 0 {
            if LEFT.fetch_add(1, Relaxed) < 200 {
                crate::media::note(format!("text still shown: {}", String::from_utf8_lossy(&text)));
            }
        }
    }
}

pub(crate) const PLACES: [(usize, &[u8]); 2] =
    [(LOOKUP_EXIT, &LOOKUP_EXIT_BYTES), (OBJECT_TEXT, &OBJECT_TEXT_BYTES)];
/// `captions`: the subtitles' own hook. Each covers texts of its own, so those that fit are kept.
pub(crate) fn install(base: usize, captions: Result<Patch, String>) -> parts::Started {
    let hooks = vec![
        captions,
        hook::hook_mid(base + LOOKUP_EXIT, &LOOKUP_EXIT_BYTES, looked_up, "game text"),
        hook::hook_entry(base + OBJECT_TEXT, &OBJECT_TEXT_BYTES, object_text, "bound text"),
        #[cfg(feature = "full-log")]
        hook::hook_mid(base + shown::PLACE, &shown::BYTES, shown::built, "shown text"),
    ];
    parts::place(hooks, false)
}

/// For the summary line.
pub(crate) fn details() -> String {
    #[allow(unused_mut)]
    let mut line = format!(
        "text_lookups={} text_objects={} text_censored={} text_unwritable={}",
        LOOKUPS.load(Relaxed),
        OBJECTS.load(Relaxed),
        CENSORED.load(Relaxed),
        UNWRITABLE.load(Relaxed)
    );
    #[cfg(feature = "full-log")]
    line.push_str(&format!(
        " text_shown={} text_left={}",
        shown::TEXTS.load(Relaxed),
        shown::LEFT.load(Relaxed)
    ));
    line
}

#[cfg(test)]
mod tests {
    use super::*;
    /// The switches the strings were censored for are one for all: one test at a time.
    static ONE: Mutex<()> = Mutex::new(());
    #[test]
    fn words_in_text_are_censored_in_place_and_come_back() {
        let _one = ONE.lock().unwrap_or_else(|e| e.into_inner());
        let mut buf = b"~b~New message~s~: what the fuck, call me back\0".to_vec();
        let at = buf.as_mut_ptr() as usize;
        let text = |b: &[u8]| String::from_utf8_lossy(&b[..b.len() - 1]).into_owned();
        check_for(at, 1);
        assert_eq!(text(&buf), "~b~New message~s~: what the ****, call me back");
        // Looked up again: nothing more to do, nothing changes.
        check_for(at, 1);
        assert_eq!(text(&buf), "~b~New message~s~: what the ****, call me back");
        // The switch off: the game's own letters are back.
        check_for(at, 0);
        assert_eq!(text(&buf), "~b~New message~s~: what the fuck, call me back");
        // A clean text is left as it is.
        let mut clean = b"Class pass: hello, assassin in the cockpit\0".to_vec();
        let c = clean.as_mut_ptr() as usize;
        check_for(c, 0xf);
        assert_eq!(text(&clean), "Class pass: hello, assassin in the cockpit");
    }
    #[test]
    fn a_string_at_a_reused_address_gets_its_own_letters_back() {
        let _one = ONE.lock().unwrap_or_else(|e| e.into_inner());
        let mut buf = b"what the fuck, call me back\0".to_vec();
        let at = buf.as_mut_ptr() as usize;
        check_for(at, 1);
        assert_eq!(&buf[..], b"what the ****, call me back\0");
        // The table is gone and another one has a string at the same place.
        buf.copy_from_slice(b"oh shit, he is here already\0");
        check_for(at, 1);
        assert_eq!(&buf[..], b"oh ****, he is here already\0");
        check_for(at, 0);
        assert_eq!(&buf[..], b"oh shit, he is here already\0");
    }
    #[test]
    fn a_bound_text_is_censored_only_when_it_comes_from_a_table() {
        let text = b"what the fuck\0".to_vec();
        let at = text.as_ptr() as usize;
        let mut object = [0u8; 0x30];
        let o = object.as_ptr() as usize;
        assert_eq!(table_text(o, at), at);
        // Other flags (not found, points into the table) do not matter.
        object[OBJECT_FLAGS] = 0b110;
        assert_eq!(table_text(object.as_ptr() as usize, at), at);
        // A text the caller gave (a name): not ours to change.
        object[OBJECT_FLAGS] = 0b101;
        assert_eq!(table_text(object.as_ptr() as usize, at), 0);
        assert_eq!(table_text(object.as_ptr() as usize, 0), 0);
    }
}
