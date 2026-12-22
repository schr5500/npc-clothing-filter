//! Videos and subtitles, and the log of what the media parts see.
//!
//! - Pre-rendered videos (Bink): the name of each video the game opens. Logged.
//! - Subtitles: every caption the game queues is censored in place, per the audio settings
//!   (profanity, mild language, sexual), with asterisks of the same length. Tags such as
//!   `~sl:..~` are left alone.
//!
//! Events go to `media-events.log` beside the DLL. Hook places are from an offline reading of
//! the game's code (see Developer\tools): each hook checks its bytes and is left out, with a
//! log line, when they differ.
use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};
use std::sync::{LazyLock, Mutex};
use std::time::Instant;

use crate::hook::{self, Regs};
use crate::parts::{self, Part};
use crate::{mem, settings, words};

/// Movie open, `rdx` = the descriptor: the name (`Category/NAME`) at +0, the path prefix at
/// +0x100.
const MOVIE_OPEN: usize = 0x199_ef20;
const MOVIE_PROLOGUE: [u8; 7] = [0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x53];
/// In the caption message builder, right after the caption text was copied to the heap: `rax`
/// is the copy (`mov [rbx],rax; mov dword [rbx+8],0`).
const CAPTION_COPIED: usize = 0x27f_72cc;
const CAPTION_BYTES: [u8; 10] = [0x48, 0x89, 0x03, 0xc7, 0x43, 0x08, 0, 0, 0, 0];

static START: LazyLock<Instant> = LazyLock::new(Instant::now);
fn now_ms() -> u64 {
    START.elapsed().as_millis() as u64
}

/// The lines waiting for the log; written once a second by the worker.
static QUEUE: Mutex<Vec<String>> = Mutex::new(Vec::new());
pub(crate) fn note(line: String) {
    if !crate::FULL_LOG {
        return;
    }
    if let Ok(mut q) = QUEUE.try_lock() {
        if q.len() < 4000 {
            q.push(format!("{:>9.3}  {line}", now_ms() as f64 / 1000.0));
        }
    }
}

static CAPTIONS: AtomicUsize = AtomicUsize::new(0);
static CENSORED: AtomicUsize = AtomicUsize::new(0);
static VIDEOS: AtomicUsize = AtomicUsize::new(0);

/// A NUL-terminated string at `at`, if it is plain printable text.
fn text_at(at: usize, most: usize) -> Option<String> {
    let mut out = crate::text::read(at)?;
    out.truncate(most);
    (!out.is_empty() && out.iter().all(|&b| (0x20..0x7f).contains(&b)))
        .then(|| String::from_utf8_lossy(&out).into_owned())
}

unsafe extern "C" fn movie_open(regs: *mut Regs) {
    let d = unsafe { (*regs).rdx } as usize;
    VIDEOS.fetch_add(1, Relaxed);
    let name = text_at(d, 255)
        .or_else(|| mem::u64(d).and_then(|p| text_at(p as usize, 255)))
        .unwrap_or_else(|| "?".into());
    let prefix = text_at(d + 0x100, 255).unwrap_or_default();
    let player = unsafe { (*regs).rcx } as usize;
    let mapped = crate::video::opened(player, &name);
    note(format!(
        "video open {name} prefix={prefix} key={:08x}{}",
        crate::video::key_of(&name),
        if mapped { " (mapped)" } else { "" }
    ));
}

unsafe extern "C" fn caption_copied(regs: *mut Regs, _: usize, _: usize) {
    let at = unsafe { (*regs).rax } as usize;
    if at == 0 {
        return;
    }
    let n = CAPTIONS.fetch_add(1, Relaxed);
    let Some(mut buf) = crate::text::read(at) else { return };
    let wanted = word_bits(settings::media());
    let before = (n < 40).then(|| String::from_utf8_lossy(&buf).into_owned());
    let changed = if wanted != 0 { censor(&mut buf, wanted) } else { 0 };
    if changed > 0 {
        // SAFETY: the caption's own heap copy, just made by the game, `buf.len()` bytes long
        // before its NUL; the same bytes are written back with letters replaced.
        unsafe { std::ptr::copy_nonoverlapping(buf.as_ptr(), at as *mut u8, buf.len()) };
        let k = CENSORED.fetch_add(1, Relaxed);
        if k < 300 {
            note(format!("caption censored ({changed} words): {}", String::from_utf8_lossy(&buf)));
        }
    } else if let Some(s) = before {
        note(format!("caption: {s}"));
    }
}

/// The same for words in other text on screen.
pub(crate) fn text_bits(media: usize) -> u8 {
    word_bits(media)
}
/// Word-list bits for the subtitle switches: strong words, slurs, mild words, sexual talk.
fn word_bits(media: usize) -> u8 {
    [
        (settings::SUB_PROFANITY, 1),
        (settings::SUB_SLURS, 2),
        (settings::SUB_MILD, 4),
        (settings::SUB_SEX_TALK, 8),
    ]
    .iter()
    .filter(|(m, _)| media & m != 0)
    .fold(0, |b, (_, w)| b | w)
}

fn lookup(word: &str) -> u8 {
    words::WORDS
        .binary_search_by(|(w, _)| (*w).cmp(word))
        .map_or(0, |i| words::WORDS[i].1)
}

/// "shit'll", "fuck're", "bitch's": the word before a contraction.
fn stem(w: &str) -> Option<&str> {
    ["'s", "'ll", "'re", "'d", "'ve", "'em"].iter().find_map(|x| w.strip_suffix(x))
}

/// The kinds of a listed word written with signs for letters: "f*ck", "a**hole", "f***", "pu$$y",
/// "b!!!tch". A `*` stands for any one letter, `$` for s, `@` for a and a run of `!` for i.
fn masked(run: &[u8]) -> u8 {
    let mut w: Vec<u8> = Vec::with_capacity(run.len());
    for (i, &c) in run.iter().enumerate() {
        match c {
            b'$' => w.push(b's'),
            b'@' => w.push(b'a'),
            b'!' if i > 0 && run[i - 1] == b'!' => {}
            b'!' => w.push(b'i'),
            _ => w.push(c.to_ascii_lowercase()),
        }
    }
    let shown = w.iter().filter(|c| c.is_ascii_alphabetic()).count();
    let whole = w.last().is_some_and(u8::is_ascii_alphanumeric);
    if !w[0].is_ascii_alphabetic() || w.len() < if whole { 3 } else { 4 } || shown < 1 + usize::from(whole) {
        return 0;
    }
    if !w.contains(&b'*') {
        return std::str::from_utf8(&w).map_or(0, lookup);
    }
    let fits = |x: &str| x.len() == w.len() && x.bytes().zip(&w).all(|(a, &b)| a == b || b == b'*' && a.is_ascii_alphabetic());
    words::WORDS.iter().filter(|(x, _)| fits(x)).fold(0, |b, (_, k)| b | k)
}

/// Replaces the letters of every listed word (and phrase) whose bits meet `wanted` with `*`.
/// `~tags~` are skipped. Returns how many words were changed.
pub(crate) fn censor(text: &mut [u8], wanted: u8) -> usize {
    // Words: runs of letters, digits, apostrophes, `*` and `-`, outside tags.
    let mut tokens: Vec<(usize, usize, String)> = Vec::new();
    let mut i = 0;
    while i < text.len() {
        let c = text[i];
        if c == b'~' {
            if let Some(k) = text[i + 1..].iter().position(|&b| b == b'~' || b == b' ') {
                if text[i + 1 + k] == b'~' {
                    i += k + 2;
                    continue;
                }
            }
            i += 1;
            continue;
        }
        if c.is_ascii_alphanumeric() || c == b'*' {
            let s = i;
            while i < text.len()
                && (text[i].is_ascii_alphanumeric() || matches!(text[i], b'\'' | b'*' | b'-'))
            {
                i += 1;
            }
            let mut e = i;
            while e > s && matches!(text[e - 1], b'\'' | b'-') {
                e -= 1;
            }
            let w = String::from_utf8_lossy(&text[s..e]).to_ascii_lowercase();
            tokens.push((s, e, w));
        } else {
            i += 1;
        }
    }
    let mut hide = vec![false; tokens.len()];
    let mut parts: Vec<(usize, usize)> = Vec::new();
    // Words with signs for letters are looked at in their own runs, for a `$` or `!` ends a token.
    if text.iter().any(|c| matches!(c, b'*' | b'$' | b'!' | b'@')) {
        let inside = |c: u8| c.is_ascii_alphanumeric() || matches!(c, b'*' | b'$' | b'!' | b'@');
        let mut s = 0;
        while s < text.len() {
            if !inside(text[s]) {
                s += 1;
                continue;
            }
            let end = s + text[s..].iter().position(|&c| !inside(c)).unwrap_or(text.len() - s);
            let mut e = end;
            while e > s && matches!(text[e - 1], b'$' | b'!' | b'@') {
                e -= 1;
            }
            let run = &text[s..e];
            let tag = s > 0 && text[s - 1] == b'~' && text.get(end) == Some(&b'~');
            if !tag && run.iter().any(|c| !c.is_ascii_alphanumeric()) && masked(run) & wanted != 0 {
                parts.push((s, e));
            }
            s = end;
        }
    }
    for (k, (s, _, w)) in tokens.iter().enumerate() {
        if lookup(w) & wanted != 0 {
            hide[k] = true;
        } else if let Some(stem) = stem(w).filter(|t| lookup(t) & wanted != 0) {
            parts.push((*s, *s + stem.len()));
        } else if w.contains('-') {
            // "mother-fucking": each part on its own.
            let mut at = *s;
            for p in w.split('-') {
                // "un-fuckin'-believable": the part without its apostrophe.
                let q = p.trim_end_matches('\'');
                let q = if lookup(q) & wanted != 0 { q } else { stem(q).unwrap_or("") };
                if !q.is_empty() && lookup(q) & wanted != 0 {
                    parts.push((at, at + q.len()));
                }
                at += p.len() + 1;
            }
        }
    }
    for (phrase, bits) in words::PHRASES {
        if bits & wanted == 0 {
            continue;
        }
        for k in 0..tokens.len().saturating_sub(phrase.len() - 1) {
            // A word written "+word" must be there but is context only: it stays as it is.
            if phrase.iter().enumerate().all(|(j, p)| tokens[k + j].2 == p.trim_start_matches('+')) {
                for (j, p) in phrase.iter().enumerate() {
                    if !p.starts_with('+') {
                        hide[k + j] = true;
                    }
                }
            }
        }
    }
    for phrase in words::KEEP {
        for k in 0..tokens.len().saturating_sub(phrase.len() - 1) {
            if phrase.iter().enumerate().all(|(j, p)| tokens[k + j].2 == p.trim_start_matches('+')) {
                for (j, p) in phrase.iter().enumerate() {
                    if !p.starts_with('+') {
                        hide[k + j] = false;
                        let (s, e, _) = tokens[k + j];
                        parts.retain(|&(a, b)| b <= s || a >= e);
                    }
                }
            }
        }
    }
    let mut changed = parts.len();
    for (k, (s, e, _)) in tokens.iter().enumerate() {
        if hide[k] {
            changed += 1;
            parts.push((*s, *e));
        }
    }
    for (s, e) in parts {
        for b in &mut text[s..e] {
            if b.is_ascii_alphanumeric() || matches!(*b, b'$' | b'!' | b'@') {
                *b = b'*';
            }
        }
    }
    changed
}

pub(crate) const PLACES: [(usize, &[u8]); 2] = [(MOVIE_OPEN, &MOVIE_PROLOGUE), (CAPTION_COPIED, &CAPTION_BYTES)];
/// The media parts with hooks in the game's code, each on its own.
pub(crate) fn install(base: usize) {
    LazyLock::force(&START);
    parts::set(Part::Speech, crate::speech::install(base));
    let movies = hook::hook_entry(base + MOVIE_OPEN, &MOVIE_PROLOGUE, movie_open, "video open");
    parts::set(Part::Videos, crate::video::install(base, movies));
    let captions = hook::hook_mid(base + CAPTION_COPIED, &CAPTION_BYTES, caption_copied, "subtitle text");
    parts::set(Part::Text, crate::text::install(base, captions));
}

/// Once a second: the queued lines are written.
pub(crate) fn flush() {
    let ms = now_ms();
    #[cfg(feature = "full-log")]
    {
        static TURN: AtomicUsize = AtomicUsize::new(0);
        if TURN.fetch_add(1, Relaxed) % 10 == 9 {
            note(format!("in 10 s: {}", crate::speech::packets()));
        }
    }
    static LAST: Mutex<(u64, String)> = Mutex::new((0, String::new()));
    if let Ok(mut last) = LAST.lock() {
        let d = details();
        if ms.saturating_sub(last.0) >= 60_000 && d != last.1 {
            *last = (ms, d.clone());
            note(d);
        }
    }
    let lines = std::mem::take(&mut *QUEUE.lock().unwrap_or_else(|e| e.into_inner()));
    if lines.is_empty() {
        return;
    }
    let Some(path) = crate::SELF_PATH.get() else { return };
    let file = path.with_file_name("media-events.log");
    if std::fs::metadata(&file).is_ok_and(|m| m.len() > 4 * 1024 * 1024) {
        let _ = std::fs::rename(&file, file.with_extension("log.old"));
    }
    if let Ok(mut f) = std::fs::OpenOptions::new().create(true).append(true).open(&file) {
        use std::io::Write;
        for l in lines {
            let _ = writeln!(f, "{l}");
        }
    }
}

/// For the summary line.
pub(crate) fn details() -> String {
    format!(
        "videos_opened={} captions={} captions_censored={} {} {} {} {} {}",
        VIDEOS.load(Relaxed),
        CAPTIONS.load(Relaxed),
        CENSORED.load(Relaxed),
        crate::speech::details(),
        crate::pictures::details(),
        crate::video::details(),
        crate::loading::details(),
        crate::text::details()
    )
}

#[cfg(test)]
pub(crate) fn subtitle_bits(media: usize) -> u8 {
    word_bits(media)
}
#[cfg(test)]
mod tests {
    use super::*;

    fn run(s: &str, bits: u8) -> String {
        let mut b = s.as_bytes().to_vec();
        censor(&mut b, bits);
        String::from_utf8(b).unwrap()
    }

    #[test]
    fn word_list_is_sorted_and_unique() {
        assert!(words::WORDS.windows(2).all(|w| w[0].0 < w[1].0));
    }

    #[test]
    fn profanity_is_starred_in_place() {
        assert_eq!(
            run("What the fuck are you doing?", 3),
            "What the **** are you doing?"
        );
        assert_eq!(run("Motherfucker! Shit.", 3), "************! ****.");
        // Nothing asked for: unchanged. Mild words only when asked.
        assert_eq!(run("What the fuck", 0), "What the fuck");
        assert_eq!(run("What the hell", 3), "What the hell");
        assert_eq!(run("What the hell", 4), "What the ****");
    }

    #[test]
    fn contractions_hyphens_and_quotes() {
        assert_eq!(run("Fuck're you, shit'll do", 1), "****'re you, ****'ll do");
        assert_eq!(run("un-fuckin'-believable", 1), "un-******'-believable");
        assert_eq!(run("'Fuck now?'", 1), "'**** now?'");
    }

    #[test]
    fn innocent_uses_of_listed_words_are_kept() {
        for s in ["The dog will cock its leg", "Sorry to butt in", "A cigarette butt", "Ho ho ho!", "Don't screw this up"] {
            assert_eq!(run(s, 15), s);
        }
        assert_eq!(run("You dirty ho", 1), "You dirty **");
        assert_eq!(run("Get your butt in here", 4), "Get your **** in here");
    }

    #[test]
    fn innocent_words_and_tags_are_kept() {
        let s = "~HC_0x12345678~Class:~s~ ~sl:0.0:1.2~The assassin passed the glass.";
        assert_eq!(run(s, 15), s);
    }

    #[test]
    fn tags_are_skipped_and_words_after_them_are_checked() {
        assert_eq!(run("~sl:0.0:1.2~Fuck~n~off", 3), "~sl:0.0:1.2~****~n~off");
    }

    #[test]
    fn sexual_words_and_phrases() {
        assert_eq!(run("Hey, sexy.", 8), "Hey, ****.");
        assert_eq!(run("Hey, sexy.", 3), "Hey, sexy.");
        assert_eq!(run("Go get laid, bro!", 8), "Go *** ****, bro!");
    }

    #[test]
    fn context_words_stay_and_innocent_uses_are_kept() {
        // "bloody" only as a swear word; the word after it is context and stays.
        assert_eq!(run("I'm bloody serious!", 4), "I'm ****** serious!");
        assert_eq!(run("One Bloody Mary, please.", 15), "One Bloody Mary, please.");
        assert_eq!(run("Sleep with one eye open.", 15), "Sleep with one eye open.");
        assert_eq!(run("She sleeps with him.", 8), "She ****** **** him.");
        assert_eq!(run("Don't bang your head.", 15), "Don't bang your head.");
        assert_eq!(run("Fuckin' hell", 5), "******' ****");
    }

    #[test]
    fn words_with_signs_for_letters() {
        for w in ["f*ck", "F***", "f**king", "sh!t", "a**hole", "B!!!TCH", "motherf***ers", "mother****ing", "b*tch", "sh*thole"] {
            let t = run(&format!("Oh {w}, now."), 1);
            assert!(!t.bytes().any(|c| c.is_ascii_alphabetic() && !b"Ohnow".contains(&c)), "{w}: {t}");
        }
        assert_eq!(run("p*ssed off", 4), "****** off");
        assert_eq!(run("a pu$$y here", 1), "a ***** here");
        // Names, prices, exclamations and ratings are not such words; another kind stays.
        for s in ["D*Face T-Shirt", "Ca$h!", "mm!i", "5***", "G*D", "Hi!You", "2*3*4", "me@host", "What! Ship it!", "$hop", "A** *"] {
            assert_eq!(run(s, 15), s);
        }
        assert_eq!(run("What the f*ck", 4), "What the f*ck");
        assert_eq!(run("~s*x~ing", 15), "~s*x~ing");
    }

    /// Every text of a file (one a line) that the rule for signs alone changes.
    #[test]
    #[ignore]
    fn signs_in_a_file() {
        let text = std::fs::read(std::env::var("SIGNS_FILE").unwrap()).unwrap();
        for l in text.split(|&c| c == b'\n').filter(|l| l.iter().any(|c| b"*$!@".contains(c))) {
            let inside = |c: &u8| !(c.is_ascii_alphanumeric() || b"*$!@".contains(c));
            for w in l.split(inside).filter(|w| w.len() > 1) {
                let mut e = w;
                while matches!(e.last(), Some(b'$' | b'!' | b'@')) {
                    e = &e[..e.len() - 1];
                }
                if e.iter().any(|c| !c.is_ascii_alphanumeric()) && masked(e) != 0 {
                    println!("{} {}", masked(e), String::from_utf8_lossy(e));
                }
            }
        }
    }

    #[test]
    fn hyphens_and_possessives() {
        assert_eq!(run("mother-fucking", 3), "mother-*******");
        assert_eq!(run("That bitch's car", 3), "That *****'s car");
    }
}
