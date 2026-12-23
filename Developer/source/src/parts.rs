//! The parts of the mod. Each starts on its own: a part whose place in the game's code is held
//! by another mod stays off and the others work. The menu's Status row shows them.
use std::sync::Mutex;

use crate::hook::{self, Patch};

#[derive(Clone, Copy, PartialEq, Debug)]
pub(crate) enum Part {
    Clothing,
    Speech,
    Videos,
    Pictures,
    Loading,
    Text,
}
use Part::*;
const ALL: [(Part, &str); 6] = [
    (Clothing, "Clothing"),
    (Speech, "Speech and cutscenes"),
    (Videos, "Videos"),
    (Pictures, "Pictures"),
    (Loading, "Loading screens"),
    (Text, "Subtitles and text"),
];

/// Whether a part works, and if not why, as the menu says it.
#[derive(Clone, Copy, PartialEq, Debug)]
pub(crate) enum State {
    Starting,
    On,
    Partly(&'static str),
    Off(&'static str),
}
use State::*;
const TAKEN: &str = "another mod uses its place in the game";
const REFUSED: &str = "the game's code could not be changed";
pub(crate) const NO_TABLE: &str = "its data is missing";
pub(crate) const OTHER_WAY: &str = "this runner loads pictures another way";
pub(crate) const MAY_SMEAR: &str = "the picture around a cover may smear";
pub(crate) const NO_FILE: &str = "the game's data.rpf was not found";
pub(crate) const ODD_CODE: &str = "the game's code is not the one this version knows";

/// Why nothing starts beside the old version, with the folder it runs from (said once per game).
pub(crate) fn old_version(file: &std::path::Path, there: bool) -> &'static str {
    let folder = file.parent().unwrap_or(file).display();
    let name = file.file_name().unwrap_or_default().to_string_lossy();
    Box::leak(if there {
        format!("an older version is running too. Close the game, delete {name} from {folder} and start the game again")
    } else {
        "an older version was still there when the game started. Close the game and start it again".to_owned()
    }.into_boxed_str())
}

/// A part's state and what the log says about it.
pub(crate) type Started = (State, String);

static STATES: Mutex<[State; ALL.len()]> = Mutex::new([Starting; ALL.len()]);

/// Keeps what starting a part gave, with one line in the log.
pub(crate) fn set(part: Part, (state, detail): Started) {
    STATES.lock().unwrap_or_else(|e| e.into_inner())[part as usize] = state;
    crate::log(&format!("{}. {detail}", line(ALL[part as usize].1, state)));
}
/// Nothing starts, for one reason.
pub(crate) fn none(why: &'static str) {
    *STATES.lock().unwrap_or_else(|e| e.into_inner()) = [Off(why); ALL.len()];
    crate::log(&format!("every part is off: {why}"));
}
/// The parts now; two of them can only be judged while the game runs.
fn states() -> [State; ALL.len()] {
    let mut now = *STATES.lock().unwrap_or_else(|e| e.into_inner());
    if now[Pictures as usize] == On && crate::pictures::notice().is_some() {
        now[Pictures as usize] = Off(OTHER_WAY);
    }
    if now[Loading as usize] == On {
        // They come through the same queue as the pictures; the older way may still work.
        if crate::loading::notice().is_some() {
            now[Loading as usize] = Off(NO_FILE);
        } else if now[Pictures as usize] == Off(OTHER_WAY) {
            now[Loading as usize] = Partly(OTHER_WAY);
        }
    }
    now
}

/// Why a hook was not placed, for the menu; the log has the hook's own words.
pub(crate) fn why(error: &str) -> &'static str {
    let taken = ["bytes at", "differs", "mismatch", "bytes changed"];
    if taken.iter().any(|t| error.contains(t)) { TAKEN } else { REFUSED }
}
/// Writes a part's hooks: those that fit, or with `every` only if every one fits.
pub(crate) fn place(hooks: Vec<Result<Patch, String>>, every: bool) -> Started {
    let (mut fit, mut left) = (Vec::new(), Vec::new());
    for h in hooks {
        match h {
            Ok(p) => fit.push(p),
            Err(e) => left.push(e),
        }
    }
    if fit.is_empty() || (every && !left.is_empty()) {
        let left = left.join("; ");
        return (Off(why(&left)), left);
    }
    if let Err(e) = hook::write_live(&fit) {
        return (Off(why(&e)), e);
    }
    let names: Vec<_> = fit.iter().map(|p| p.what).collect();
    let placed = format!("Hooks: {}", names.join(", "));
    if left.is_empty() {
        (On, placed)
    } else {
        let left = left.join("; ");
        (Partly(why(&left)), format!("{placed}. Left out: {left}"))
    }
}

fn line(name: &str, state: State) -> String {
    match state {
        Starting => format!("{name}: starting"),
        On => format!("{name}: on"),
        Partly(why) => format!("{name}: partly, {why}"),
        Off(why) => format!("{name}: off, {why}"),
    }
}
/// For the menu's row.
pub(crate) fn short() -> String {
    shorten(&states())
}
fn shorten(now: &[State]) -> String {
    match now.iter().filter(|s| **s == On).count() {
        _ if now.contains(&Starting) => "Starting".into(),
        n if n == now.len() => "All on".into(),
        n => format!("{n} of {} on", now.len()),
    }
}
/// For the menu's panel: a line for each part.
pub(crate) fn full() -> String {
    describe(&states())
}
fn describe(now: &[State; ALL.len()]) -> String {
    if let Off(why) = now[0] {
        if now.iter().all(|s| *s == now[0]) {
            return format!("Every part is off: {why}.");
        }
    }
    let lines: Vec<_> = ALL.iter().zip(now).map(|((_, name), s)| line(name, *s)).collect();
    lines.join("\n")
}
/// Whether something does not work, for the menu's notice.
pub(crate) fn lacking() -> bool {
    states().iter().any(|s| matches!(s, Partly(_) | Off(_)))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_status_names_every_part_and_why_it_is_off() {
        assert!(ALL.iter().enumerate().all(|(i, (p, _))| *p as usize == i));
        let mut now = [On; ALL.len()];
        assert_eq!(shorten(&now), "All on");
        now[Speech as usize] = Off(TAKEN);
        now[Text as usize] = Partly(TAKEN);
        assert_eq!(shorten(&now), "4 of 6 on");
        let text = describe(&now);
        assert_eq!(text.lines().count(), 6);
        assert!(text.contains("Clothing: on\nSpeech and cutscenes: off, another mod uses its place in the game\nVideos: on"));
        assert!(text.ends_with("Subtitles and text: partly, another mod uses its place in the game"));
        now[Loading as usize] = Starting;
        assert_eq!(shorten(&now), "Starting");
        let there = old_version(std::path::Path::new("D:/extra mods/protagonist-swap.dll"), true);
        assert!(there.contains("from D:/extra mods and start the game again"));
        assert_eq!(describe(&[Off(there); 6]), format!("Every part is off: {there}."));
        assert!(!old_version(std::path::Path::new("D:/mods/protagonist-swap.dll"), false).contains("delete"));
    }

    /// The old mod is found by what runs, under any name a second download gives it.
    #[test]
    fn an_old_version_is_found_under_any_name() {
        use windows_sys::Win32::{Foundation::FreeLibrary, System::LibraryLoader::LoadLibraryW};
        assert_eq!(crate::old_version(), None);
        let dir = std::env::temp_dir().join(format!("content-filter-renamed-{}", std::process::id()));
        std::fs::create_dir_all(&dir).unwrap();
        // Any small library stands for the old mod: only the file's name counts.
        let system = std::path::PathBuf::from(std::env::var("SystemRoot").unwrap()).join("System32/version.dll");
        for name in ["protagonist-swap.dll", "Protagonist-Swap (1).dll", "protagonist_swap.asi"] {
            let file = dir.join(name);
            std::fs::copy(&system, &file).unwrap();
            let wide: Vec<u16> = file.to_string_lossy().encode_utf16().chain([0]).collect();
            // SAFETY: a zero-terminated path of a library that does nothing when loaded.
            let module = unsafe { LoadLibraryW(wide.as_ptr()) };
            assert!(!module.is_null(), "{name}");
            let found = crate::old_version().expect(name);
            assert_eq!(found.file_name().unwrap().to_string_lossy(), name);
            let said = old_version(&found, found.exists());
            assert!(said.contains(&format!("delete {name} from ")), "{said}");
            // SAFETY: loaded just above.
            unsafe { FreeLibrary(module) };
            assert_eq!(crate::old_version(), None);
        }
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn a_taken_place_turns_off_its_own_part_only() {
        extern "C" fn none(_: *mut hook::Regs) {}
        // A routine another mod has already hooked: a jump stands where its first bytes were.
        let taken = [0xE9u8, 1, 2, 3, 4, 0x90, 0x90];
        let hook = || {
            // SAFETY: only makes the patch, which does not fit and is never written.
            let before: hook::Before = unsafe { std::mem::transmute(none as extern "C" fn(*mut hook::Regs)) };
            hook::hook_entry(taken.as_ptr() as usize, &[0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x60], before, "a test")
        };
        let (state, detail) = place(vec![hook()], true);
        assert_eq!(state, Off(TAKEN));
        assert!(detail.starts_with("a test: bytes at"));
        assert_eq!(place(vec![hook(), hook()], false).0, Off(TAKEN));
        assert_eq!(taken, [0xE9, 1, 2, 3, 4, 0x90, 0x90]);
        assert_eq!(why("dress hook: VirtualProtect failed (at 0x10)"), REFUSED);
        assert_eq!(why("dress hook: the bytes changed before they were written (at 0x10)"), TAKEN);
    }
}
