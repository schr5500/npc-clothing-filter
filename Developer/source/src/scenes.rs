//! What a cutscene shows, by the scene, its playlist and the second of it (`scenes2.bin`).
//!
//! The game steps every scene once a frame, in all of its states. The last routine of that step
//! gets the scene when its state, playlist and time are final for the frame: there they are
//! published together, in one word per scene of the table. The menu's thread judges them.
//!
//! Cost: one read and a search among the table's scenes for each scene stepped; three reads and
//! one write more for a scene of the table.
use std::sync::atomic::{AtomicBool, AtomicU64, AtomicUsize, Ordering::Relaxed};
use std::sync::Mutex;

use crate::hook::Regs;
use crate::settings;

/// The end of a scene's step: `rcx` = the scene. Its one caller is the step of 0x50F89C0.
pub(crate) const STEPPED: usize = 0x50f_9670;
pub(crate) const PROLOGUE: [u8; 6] = [0x41, 0x57, 0x41, 0x56, 0x41, 0x55];
/// In a scene: its name hash, its state (6 plays, 7 held or timed from outside, 8 jumps, 9 ends or
/// goes on to another list), the second of the list (f32) and the list (0 = none chosen).
const HASH: usize = 0x5c;
const STATE: usize = 0x43c;
const TIME: usize = 0x460;
const LIST: usize = 0x9a8;

/// "SCN2", u32 count, then rows of five u32: scene, list (0 = every list), from and to in 1/100 s,
/// what shows (hug 1, kiss 2, sexual 4 | women's levels << 8 | men's levels << 16); sorted.
static TABLE: &[u8] = include_bytes!("scenes2.bin");
const ROWS: usize = (TABLE.len() - 8) / 20;
fn cell(row: usize, column: usize) -> u32 {
    let at = 8 + row * 20 + column * 4;
    u32::from_le_bytes(TABLE[at..at + 4].try_into().unwrap())
}
/// The scene's first row; a scene's slot has the same number.
pub(crate) fn find(hash: u32) -> Option<usize> {
    let (mut lo, mut hi) = (0, ROWS);
    while lo < hi {
        let mid = (lo + hi) / 2;
        if cell(mid, 0) < hash { lo = mid + 1 } else { hi = mid }
    }
    (lo < ROWS && cell(lo, 0) == hash).then_some(lo)
}
/// Everything the scene whose first row this is shows at that time of that list.
fn shows(first: usize, list: u32, time: u32) -> u64 {
    (first..ROWS)
        .take_while(|&r| cell(r, 0) == cell(first, 0))
        .filter(|&r| (cell(r, 1) == 0 || cell(r, 1) == list) && (cell(r, 2)..cell(r, 3)).contains(&time))
        .fold(0, |all, r| all | u64::from(cell(r, 4)))
}

/// A scene of the table as its last step left it: list << 32 | time in 1/100 s << 12 | steps
/// (8 bits, going round) << 4 | state; 0 = not there. One word, so its parts are of one step.
struct Slot {
    /// The object that wrote it: of an ending scene and its next run, the one that plays counts.
    scene: AtomicUsize,
    unit: AtomicU64,
}
static SLOTS: [Slot; ROWS] = [const { Slot::new() }; ROWS];
impl Slot {
    const fn new() -> Self {
        Slot { scene: AtomicUsize::new(0), unit: AtomicU64::new(0) }
    }
    fn step(&self, scene: usize, state: u32, list: u32, time: f32) {
        let mine = self.scene.load(Relaxed);
        if mine != scene {
            if mine != 0 && !matches!(state, 6 | 7) {
                return;
            }
            self.scene.store(scene, Relaxed);
        }
        let steps = (self.unit.load(Relaxed) >> 4) as u8;
        let time = ((time * 100.0) as u32).min(0xf_ffff); // below 0 or no number: 0
        let unit = u64::from(list) << 32 | u64::from(time) << 12 | u64::from(steps.wrapping_add(1)) << 4 | u64::from(state & 15);
        self.unit.store(unit, Relaxed);
    }
    fn clear(&self) {
        self.scene.store(0, Relaxed);
        self.unit.store(0, Relaxed);
    }
}

/// The switches that ask what a cutscene shows: four for its picture, one for its voices.
pub(crate) const WATCHED: usize = settings::MEDIA_HUGS
    | settings::MEDIA_KISSES
    | settings::MEDIA_SEX_SCENES
    | settings::MEDIA_SCENES
    | settings::MEDIA_SEX_SOUNDS;

pub(crate) unsafe extern "C" fn stepped(regs: *mut Regs) {
    unsafe { sample((*regs).rcx as usize, settings::media(), &SLOTS) };
}
/// # Safety
/// `scene` is a scene of the game: the routine hooked writes to it right after this.
unsafe fn sample(scene: usize, media: usize, slots: &[Slot]) {
    if media & WATCHED == 0 {
        return;
    }
    let Some(first) = find(unsafe { *((scene + HASH) as *const u32) }) else {
        return;
    };
    let (state, list, time) = unsafe {
        (
            *((scene + STATE) as *const u32),
            *((scene + LIST) as *const u32),
            *((scene + TIME) as *const f32),
        )
    };
    slots[first].step(scene, state, list, time);
}

/// Without a step for this long, and with the game drawing, the scene is gone.
const ALIVE_MS: u64 = 250;
/// A hitch longer than that leaves the same picture on the screen: so many frames must pass too.
const ALIVE_FRAMES: u32 = 3;
/// Out of the states that play, hold or jump, the last answer stays this long at most.
const ENDING_MS: u64 = 500;

/// The time without the pauses, the game's frame number and whether it is loading.
#[derive(Clone, Copy)]
pub(crate) struct Now {
    pub ms: u64,
    pub frame: u32,
    pub loading: bool,
}
/// What the menu's thread knows of a slot.
#[derive(Clone, Copy)]
struct Seen {
    unit: u64,
    steps: u32,
    /// The last step: when, and the game's frame then.
    at: u64,
    frame: u32,
    /// When it last played, was held or jumped.
    played: u64,
    /// The turn before the one that found it running (6 to 9); 0 while it does not run.
    began: u64,
    info: u64,
}
impl Seen {
    const NONE: Seen = Seen { unit: 0, steps: 0, at: 0, frame: 0, played: 0, began: 0, info: 0 };
    fn state(&self) -> u32 {
        self.unit as u32 & 15
    }
    fn list(&self) -> u32 {
        (self.unit >> 32) as u32
    }
    fn time(&self) -> u32 {
        (self.unit >> 12) as u32 & 0xf_ffff
    }
    /// One turn, of the scene whose first row this is. False when the scene is gone.
    fn turn(&mut self, first: usize, unit: u64, now: Now) -> bool {
        if unit != self.unit {
            if self.unit == 0 {
                *self = Seen { played: now.ms, ..Seen::NONE };
            }
            self.steps += u32::from(((unit >> 4) as u8).wrapping_sub((self.unit >> 4) as u8));
            (self.unit, self.at, self.frame) = (unit, now.ms, now.frame);
        } else if now.ms.saturating_sub(self.at) > ALIVE_MS
            && (now.loading || now.frame.wrapping_sub(self.frame) >= ALIVE_FRAMES)
        {
            *self = Seen::NONE;
            return false;
        }
        match self.state() {
            // Held is no promise that the time stands: it may be set from outside.
            6 | 7 => (self.info, self.played) = (shows(first, self.list(), self.time()), now.ms),
            8 => self.played = now.ms,
            _ if now.ms.saturating_sub(self.played) > ENDING_MS => self.info = 0,
            _ => {}
        }
        true
    }
}
/// Only the menu's thread takes it.
static SEEN: Mutex<[Seen; ROWS]> = Mutex::new([Seen::NONE; ROWS]);
/// What the scenes running now show, all together.
static INFO: AtomicU64 = AtomicU64::new(0);
/// A scene of the table is there (being made ready, or running); one runs.
static NEAR: AtomicBool = AtomicBool::new(false);
static RUNS: AtomicBool = AtomicBool::new(false);
static STARTED: AtomicUsize = AtomicUsize::new(0);

pub(crate) fn info() -> u64 {
    INFO.load(Relaxed)
}
pub(crate) fn near() -> bool {
    NEAR.load(Relaxed)
}
pub(crate) fn runs() -> bool {
    RUNS.load(Relaxed)
}
pub(crate) fn started() -> usize {
    STARTED.load(Relaxed)
}

/// When the last turn was.
static TURNED: AtomicU64 = AtomicU64::new(0);

/// Every turn of the menu's thread. When a scene of the table was left: the time before which
/// everything its sound had counted is over (what came later is of a scene that runs now).
pub(crate) fn turn(now: Now) -> Option<u64> {
    let mut seen = SEEN.lock().unwrap_or_else(|e| e.into_inner());
    let all = judge(&SLOTS, &mut seen[..], TURNED.swap(now.ms, Relaxed), now);
    INFO.store(all.info, Relaxed);
    NEAR.store(all.near, Relaxed);
    RUNS.store(all.runs, Relaxed);
    all.over
}
struct All {
    info: u64,
    near: bool,
    runs: bool,
    over: Option<u64>,
}
fn judge(slots: &[Slot], seen: &mut [Seen], last: u64, now: Now) -> All {
    let (mut info, mut near, mut left, mut began) = (0, false, false, u64::MAX);
    for (first, (slot, s)) in slots.iter().zip(seen).enumerate() {
        let unit = slot.unit.load(Relaxed);
        if unit == 0 {
            continue;
        }
        let before = *s;
        if !s.turn(first, unit, now) {
            slot.clear();
            left |= before.began != 0;
            log(first, &before, Some("gone"));
            continue;
        }
        if before.unit == 0 {
            STARTED.fetch_add(1, Relaxed);
        }
        let changed = (before.state(), before.list(), before.info) != (s.state(), s.list(), s.info);
        if changed || before.steps / 60 != s.steps / 60 {
            log(first, s, None);
        }
        near = true;
        info |= s.info;
        if !(6..=9).contains(&s.state()) {
            left |= s.began != 0;
            s.began = 0;
        } else {
            if s.began == 0 {
                s.began = last.max(1);
            }
            began = began.min(s.began);
        }
    }
    All { info, near, runs: began != u64::MAX, over: left.then_some(began) }
}
/// At every change, and every 60 steps.
fn log(first: usize, s: &Seen, end: Option<&str>) {
    if !crate::FULL_LOG {
        return;
    }
    let hides = crate::speech::hides(s.info, settings::media(), settings::rules());
    crate::media::note(format!(
        "scene {:08x} list {:08x} state {} t={:.2} steps={} info={:06x} cover={}{}",
        cell(first, 0),
        s.list(),
        s.state(),
        f64::from(s.time()) / 100.0,
        s.steps,
        s.info,
        if end.is_none() && hides { "on" } else { "off" },
        end.map(|e| format!(" {e}")).unwrap_or_default()
    ));
}

#[cfg(test)]
pub(crate) fn infos() -> Vec<u64> {
    (0..ROWS).map(|r| u64::from(cell(r, 4))).collect()
}
#[cfg(test)]
mod tests {
    use super::*;

    /// A scene of the table with a moment in two of its lists, and the one where every second counts.
    const HOME: u32 = 0x6994_f8dd;
    const WHOLE: u32 = 0x58ed_7ae4;
    /// Hidden from 7.63 to 11.47, and from 0 to 6.43.
    const MAIN: u32 = 0x0b0c_17f2;
    const OTHER: u32 = 0x9b04_37e4;

    fn now(ms: u64) -> Now {
        Now { ms, frame: (ms / 16) as u32, loading: false }
    }
    /// A scene stepped at `now`, then judged.
    fn step(slot: &Slot, seen: &mut Seen, state: u32, list: u32, time: f32, at: Now) -> u64 {
        slot.step(0x1000, state, list, time);
        assert!(seen.turn(find(HOME).unwrap(), slot.unit.load(Relaxed), at));
        seen.info
    }

    #[test]
    fn the_table_is_sorted_and_answers_by_list_and_time() {
        let key = |r| (cell(r, 0), cell(r, 1), cell(r, 2));
        assert!(&TABLE[..4] == b"SCN2" && u32::from_le_bytes(TABLE[4..8].try_into().unwrap()) as usize == ROWS);
        assert!((1..ROWS).all(|r| key(r - 1) <= key(r)));
        assert!((0..ROWS).all(|r| cell(r, 2) < cell(r, 3) && cell(r, 4) != 0));
        for r in 0..ROWS {
            let first = find(cell(r, 0)).unwrap();
            assert!(first <= r && (first == 0 || cell(first - 1, 0) != cell(r, 0)));
            assert_eq!(shows(first, cell(r, 1), cell(r, 2)) & u64::from(cell(r, 4)), u64::from(cell(r, 4)));
        }
        let home = find(HOME).unwrap();
        assert_eq!(shows(home, MAIN, 900), 6);
        // The same second of another list, and a list the table does not know.
        assert_eq!((shows(home, OTHER, 900), shows(home, OTHER, 500), shows(home, 1, 900)), (0, 6, 0));
        let whole = find(WHOLE).unwrap();
        assert_eq!((shows(whole, 0, 0), shows(whole, MAIN, 0xf_ffff)), (6, 6));
        // ban_carte_ext shows nothing.
        assert!(find(0x2cb7_d982).is_none() && find(0).is_none() && find(u32::MAX).is_none());
    }

    #[test]
    fn the_home_scenes_hide_for_what_they_are_known_to_show() {
        let hides = |hash: u32, media: usize, rules: usize| crate::speech::hides(shows(find(hash).unwrap(), 1, 0), media, rules);
        let level = |sex: usize, k: usize| settings::normalized(settings::LEVELS[sex][k]);
        for hash in [0x58ed_7ae4, 0x5196_10a4, 0x8354_f421, 0xb5e6_5a3b, 0x2132_e0ae, 0xcf38_ebdc, 0xe7b7_bc85, 0xc554_057b] {
            assert!(hides(hash, settings::MEDIA_KISSES, 0) && hides(hash, settings::MEDIA_SEX_SCENES, 0));
            // Nothing says what is worn there.
            assert!(!hides(hash, settings::MEDIA_SCENES, settings::ALL_RULES));
        }
        // Women nude, men in underwear; the same with men shirtless; women in a bikini, men shirtless.
        for (hash, nude, briefs, shirtless) in [(0x75f3_b4fc, true, true, true), (0x0a56_5dc3, true, false, true), (0x7379_ecd1, false, false, true)] {
            assert!(hides(hash, settings::MEDIA_KISSES, 0) && hides(hash, settings::MEDIA_SEX_SCENES, 0));
            assert_eq!(hides(hash, settings::MEDIA_SCENES, level(0, 7)), nude);
            assert!(hides(hash, settings::MEDIA_SCENES, level(0, 6)) && hides(hash, settings::MEDIA_SCENES, level(0, 3)));
            assert_eq!(hides(hash, settings::MEDIA_SCENES, level(1, 6)), briefs);
            assert_eq!(hides(hash, settings::MEDIA_SCENES, level(1, 3)), shirtless);
        }
    }

    #[test]
    fn a_step_is_read_from_the_scene_whole() {
        let slots: Vec<Slot> = (0..ROWS).map(|_| Slot::new()).collect();
        let mut memory = vec![0u32; 0xa00 / 4];
        let mut set = |hash: u32, state: u32, list: u32, time: f32| {
            for (at, v) in [(HASH, hash), (STATE, state), (LIST, list), (TIME, time.to_bits())] {
                memory[at / 4] = v;
            }
            // SAFETY: every field is inside the vector.
            unsafe { sample(memory.as_ptr() as usize, WATCHED, &slots) };
        };
        let read = || {
            let s = Seen { unit: slots[find(HOME).unwrap()].unit.load(Relaxed), ..Seen::NONE };
            (s.state(), s.list(), s.time())
        };
        set(HOME, 6, MAIN, 9.0);
        assert_eq!(read(), (6, MAIN, 900));
        set(HOME, 7, OTHER, f32::NAN);
        assert_eq!(read(), (7, OTHER, 0));
        set(HOME, 7, OTHER, -1.0);
        assert_eq!(read(), (7, OTHER, 0));
        set(HOME, 6, OTHER, 1e9);
        assert_eq!(read(), (6, OTHER, 0xf_ffff));
        // A scene that is not in the table leaves everything as it is.
        set(0x1234_5678, 6, MAIN, 9.0);
        assert_eq!(slots.iter().filter(|s| s.unit.load(Relaxed) != 0).count(), 1);
    }

    #[test]
    fn a_scene_is_followed_for_its_picture_or_its_voices() {
        let mut memory = vec![0u32; 0xa00 / 4];
        (memory[HASH / 4], memory[STATE / 4]) = (HOME, 6);
        let seen = |media: usize| {
            let slots: Vec<Slot> = (0..ROWS).map(|_| Slot::new()).collect();
            // SAFETY: every field is inside the vector.
            unsafe { sample(memory.as_ptr() as usize, media, &slots) };
            slots[find(HOME).unwrap()].unit.load(Relaxed) != 0
        };
        for one in [settings::MEDIA_HUGS, settings::MEDIA_KISSES, settings::MEDIA_SEX_SCENES, settings::MEDIA_SCENES, settings::MEDIA_SEX_SOUNDS] {
            assert!(seen(one), "{one:#x}");
        }
        assert!(!seen(0) && !seen(settings::MEDIA_PROFANITY | settings::MEDIA_LOADING));
    }

    #[test]
    fn a_scene_left_for_another_one_is_told_with_the_time() {
        let slots: Vec<Slot> = (0..ROWS).map(|_| Slot::new()).collect();
        let mut seen = vec![Seen::NONE; ROWS];
        let (a, b) = (&slots[find(HOME).unwrap()], &slots[find(WHOLE).unwrap()]);
        let mut turn = |ms: u64| {
            let all = judge(&slots, &mut seen, ms - 16, now(ms));
            (all.runs, all.over)
        };
        a.step(0x1000, 5, MAIN, 0.0);
        assert_eq!(turn(1000), (false, None));
        a.step(0x1000, 6, MAIN, 9.0);
        assert_eq!(turn(1016), (true, None));
        // The other one is made ready, then plays; the first is removed without another step.
        b.step(0x2000, 5, MAIN, 0.0);
        assert_eq!(turn(1032), (true, None));
        b.step(0x2000, 6, MAIN, 0.0);
        assert_eq!(turn(1048), (true, None));
        b.step(0x2000, 6, MAIN, 0.25);
        assert_eq!(turn(1296), (true, Some(1032)));
        b.step(0x2000, 6, MAIN, 0.3);
        assert_eq!(turn(1312), (true, None));
        // Back in the first, which ends in its own steps while the other one plays on.
        a.step(0x3000, 6, MAIN, 0.0);
        assert_eq!(turn(1328), (true, None));
        a.step(0x3000, 9, MAIN, 0.1);
        b.step(0x2000, 6, MAIN, 0.4);
        assert_eq!(turn(1344), (true, None));
        a.step(0x3000, 10, MAIN, 0.1);
        assert_eq!(turn(1360), (true, Some(1032)));
        a.step(0x3000, 10, MAIN, 0.1);
        assert_eq!(turn(1376), (true, None));
        // The last one goes too: nothing runs, so nothing is kept.
        b.step(0x2000, 10, MAIN, 0.5);
        assert_eq!(turn(1392), (false, Some(u64::MAX)));
        assert_eq!(turn(1408), (false, None));
    }

    #[test]
    fn states_are_judged_each_by_its_rule() {
        let (slot, mut seen) = (Slot::new(), Seen::NONE);
        let mut go = |state, list, time, ms| step(&slot, &mut seen, state, list, time, now(ms));
        assert_eq!(go(5, MAIN, 9.0, 1000), 0); // ready, not playing
        assert_eq!(go(6, MAIN, 7.5, 1016), 0);
        assert_eq!(go(6, MAIN, 8.2, 1032), 6);
        // Held with the time standing, for as long as it takes, and with the time set from outside.
        assert_eq!(go(7, MAIN, 8.2, 60_000), 6);
        assert_eq!(go(7, MAIN, 4.0, 60_016), 0);
        assert_eq!(go(7, MAIN, 9.0, 60_032), 6);
        // Jumping: the last answer, until it plays at the new place (the same time, another list).
        assert_eq!(go(8, OTHER, 9.0, 60_048), 6);
        assert_eq!(go(6, OTHER, 9.0, 60_064), 0);
        assert_eq!(go(8, MAIN, 9.0, 60_080), 0);
        assert_eq!(go(6, OTHER, 2.0, 60_096), 6);
        // Ending and going on in another list: no gap, then the new list's answer.
        assert_eq!(go(9, OTHER, 6.5, 60_112), 6);
        assert_eq!(go(9, OTHER, 6.5, 60_596), 6);
        assert_eq!(go(6, MAIN, 2.0, 60_612), 0);
        // Ending for good, though it is still stepped.
        assert_eq!(go(6, MAIN, 9.0, 60_628), 6);
        assert_eq!(go(9, MAIN, 9.0, 61_128), 6);
        assert_eq!(go(10, MAIN, 9.0, 61_129), 0);
        assert_eq!(seen.steps, 16);
    }

    #[test]
    fn a_scene_without_steps_is_gone_but_not_in_a_pause_or_a_hitch() {
        let first = find(HOME).unwrap();
        let (slot, mut seen) = (Slot::new(), Seen::NONE);
        assert_eq!(step(&slot, &mut seen, 6, MAIN, 9.0, now(1000)), 6);
        let unit = slot.unit.load(Relaxed);
        // A pause: neither the play clock nor the frame number moves.
        for _ in 0..10_000 {
            assert!(seen.turn(first, unit, now(1000)));
        }
        assert_eq!(seen.info, 6);
        // A hitch: time passes, no frame is drawn.
        let hitch = Now { ms: 9000, ..now(1000) };
        assert!(seen.turn(first, unit, hitch) && seen.info == 6);
        // Unless the game loads: then the scene's picture is not on the screen any more.
        let mut loaded = seen;
        assert!(!loaded.turn(first, unit, Now { loading: true, ..hitch }));
        // The scene object removed while it played.
        assert!(seen.turn(first, unit, now(1250)) && seen.info == 6);
        assert!(!seen.turn(first, unit, now(1251)) && seen.info == 0 && seen.unit == 0);
    }

    #[test]
    fn an_ending_scene_does_not_speak_for_its_next_run() {
        let slot = Slot::new();
        slot.step(0x1000, 6, MAIN, 9.0);
        // The next run is made ready beside it, then plays while the first is cleaned up.
        slot.step(0x2000, 5, MAIN, 0.0);
        assert_eq!(slot.unit.load(Relaxed) & 15, 6);
        slot.step(0x2000, 6, MAIN, 0.0);
        slot.step(0x1000, 10, MAIN, 15.0);
        assert_eq!((slot.unit.load(Relaxed) & 15, slot.scene.load(Relaxed)), (6, 0x2000));
    }

    #[test]
    fn two_scenes_on_two_threads_stay_apart_and_whole() {
        let slots = [const { Slot::new() }; 2];
        let done = AtomicBool::new(false);
        std::thread::scope(|s| {
            for (i, slot) in slots.iter().enumerate() {
                let done = &done;
                s.spawn(move || {
                    for n in 0..400_000u32 {
                        // The list tells the time, and the scene.
                        let t = n % 100_000;
                        slot.step(0x1000 + i, 6 + i as u32, t << 1 | i as u32, t as f32 / 100.0 + 0.001);
                    }
                    done.store(true, Relaxed);
                });
            }
            while !done.load(Relaxed) {
                for (i, slot) in slots.iter().enumerate() {
                    let s = Seen { unit: slot.unit.load(Relaxed), ..Seen::NONE };
                    if s.unit != 0 {
                        assert!(s.state() == 6 + i as u32 && s.list() & 1 == i as u32);
                        assert!((s.list() >> 1).abs_diff(s.time()) <= 1);
                    }
                }
            }
        });
    }

    /// What the hook costs for one scene (run with --ignored --nocapture).
    #[test]
    #[ignore]
    fn step_time() {
        let slots: Vec<Slot> = (0..ROWS).map(|_| Slot::new()).collect();
        let mut memory = vec![0u32; 0xa00 / 4];
        (memory[STATE / 4], memory[LIST / 4]) = (6, MAIN);
        for (name, hash) in [("another scene", 0x1234_5678), ("a scene of the table", HOME)] {
            memory[HASH / 4] = hash;
            let t = std::time::Instant::now();
            for _ in 0..1_000_000 {
                unsafe { sample(std::hint::black_box(memory.as_ptr()) as usize, WATCHED, &slots) };
            }
            println!("{name}: {:.1} ns", t.elapsed().as_secs_f64() * 1e3);
        }
        let t = std::time::Instant::now();
        for i in 0..10_000 {
            turn(now(i));
        }
        println!("a turn of the menu's thread: {:.0} ns", t.elapsed().as_secs_f64() * 1e5);
    }
}
