//! Speech muting: words and sounds found offline in the game's own recordings.
//!
//! Every recording is Opus in 20 ms packets, and every packet goes through one routine
//! (0x4F20AD0) right before the audio hardware decodes it. The table (`mute.bin`, built from
//! transcripts of the recordings) holds, for each word to hide, the hash of a packet unique in
//! the game (the trigger) at or before the word, how many packets after it the word starts and
//! how long it lasts. When a stream plays the trigger, the word's packets are replaced with the
//! standard Opus silence frame. Music, effects and the rest of the line play on.
//!
//! Cost: one 64-bit hash of a ~200-byte packet and a binary search per packet, only while a
//! speech filter is on. Nothing else runs.

use std::sync::atomic::{AtomicU32, AtomicU64, AtomicUsize, Ordering::Relaxed};

use crate::hook::{self, Regs};
use crate::{mem, parts, scenes, settings};

/// `ProcessPacket(request*)`: request {+0 packet (u16 length, then the Opus bytes),
/// +8 size including the length, +0x14 APU stream, +0x20 samples the decoder leaves out first:
/// the codec's lead-in (312), given with the packet at a sound's beginning only}.
const PROCESS_PACKET: usize = 0x4f2_0ad0;
const PROLOGUE: [u8; 7] = [0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x60];

/// u16 length 3, then the Opus silence frame (CELT, full band, 20 ms).
static SILENCE: [u8; 5] = [3, 0, 0xf8, 0xff, 0xfe];

static TABLE: &[u8] = include_bytes!("mute.bin");
/// Per stream: packets still to let through (low byte) and to replace (next byte).
static STATE: [AtomicU32; 1024] = [const { AtomicU32::new(0) }; 1024];
static MUTED: AtomicUsize = AtomicUsize::new(0);

/// Scenes (`scene.bin`, from the cutscenes' audio-description track): trigger packets in the
/// cutscene's own audio, each arming "from `skip` packets on, for `left` packets, this scene
/// shows {hug 1, kiss 2, sexual 4; 8 = a channel without voices, never muted} and
/// these clothing levels (women byte, men byte)". meta = skip | left << 16 | info << 32.
/// The second net beside `scenes`, until that has been seen to work in the game.
static SCENES: &[u8] = include_bytes!("scene.bin");
static SCENE_STATE: [AtomicU64; 1024] = [const { AtomicU64::new(0) }; 1024];
/// When a trigger last armed each of them, on the play clock.
static SCENE_ARMED: [AtomicU64; 1024] = [const { AtomicU64::new(0) }; 1024];
/// What the scene playing now shows (info as above) and when a packet of it last played.
static SCENE_INFO: AtomicU64 = AtomicU64::new(0);
static SCENE_AT: AtomicU64 = AtomicU64::new(0);
static SCENE_TRIGGERS: AtomicUsize = AtomicUsize::new(0);
/// A scene counts as showing until this long after its last packet, on the play clock.
const SCENE_HOLD_MS: u64 = 1500;
/// When a packet of each stream last came, on the play clock.
static LAST: [AtomicU64; 1024] = [const { AtomicU64::new(0) }; 1024];
/// A stream silent for this long plays another sound when it goes on (the game keeps at most a
/// quarter of a second decoded ahead).
const GAP_MS: u64 = 500;

/// The game empties a stream for the next sound: `rcx` = its voice, the stream at +0x5B58.
const STREAM_RESET: usize = 0x4_8390;
const RESET_PROLOGUE: [u8; 9] = [0x56, 0x48, 0x83, 0xec, 0x60, 0xc5, 0xf8, 0x57, 0xc0];
const VOICE_STREAM: usize = 0x5b58;
/// Whether that drops the word left on the stream, in place of the silence of `GAP_MS`. Off until
/// a full-log session has shown that it never comes inside a line: until then it is only counted.
const RESET_DROPS: bool = false;
/// Resets, and those with something left; the last ones for the log:
/// thread << 32 | what was left << 12 | a scene runs << 11 | 1 << 10 | stream.
static RESETS: AtomicUsize = AtomicUsize::new(0);
static RESETS_LEFT: AtomicUsize = AtomicUsize::new(0);
static RESET_LOG: [AtomicU64; 64] = [const { AtomicU64::new(0) }; 64];

/// The game's image, for its pause and loading marks; 0 until the hook is placed.
static BASE: AtomicUsize = AtomicUsize::new(0);
/// The game's time stands still while any of these bytes is set.
const PAUSED: [usize; 3] = [0xabb_e2e0, 0xabb_e2e1, 0x744_6278];
/// The loading screen on now (u32), 0 for none.
const LOADING: usize = 0x745_3ed0;
/// Goes up by one each frame and stands still in a pause (u32).
const FRAME: usize = 0xabb_ef44;

/// Time without the pauses: a sound that a pause cut in two is still one sound, and a moment
/// hidden when the pause came stays hidden in it.
struct PlayClock {
    turn: AtomicU64,
    held: AtomicU64,
}
static CLOCK: PlayClock = PlayClock { turn: AtomicU64::new(0), held: AtomicU64::new(0) };
impl PlayClock {
    /// Every turn of the menu's thread.
    fn turn(&self, now: u64, paused: bool) {
        let before = self.turn.swap(now, Relaxed);
        if paused && before != 0 {
            self.held.fetch_add(now.saturating_sub(before), Relaxed);
        }
    }
    fn at(&self, now: u64) -> u64 {
        now.saturating_sub(self.held.load(Relaxed))
    }
}
fn paused() -> bool {
    let base = BASE.load(Relaxed);
    base != 0
        && PAUSED.iter().any(|&at| mem::u8(base + at).is_some_and(|b| b != 0))
        && !loading()
}
fn loading() -> bool {
    mem::u32(BASE.load(Relaxed) + LOADING) != Some(0)
}

/// What a scene had counted goes with it: all that was armed before `over`.
fn forget_scene(states: &[AtomicU64], armed: &[AtomicU64], over: u64) {
    for (state, at) in states.iter().zip(armed) {
        if at.load(Relaxed) < over {
            state.store(0, Relaxed);
        }
    }
}
/// Every turn of the menu's thread (16 ms).
pub fn turn() {
    let ms = now_ms();
    CLOCK.turn(ms, paused());
    let ms = CLOCK.at(ms);
    let frame = mem::u32(BASE.load(Relaxed) + FRAME).unwrap_or(ms as u32);
    if let Some(over) = scenes::turn(scenes::Now { ms, frame, loading: loading() }) {
        // A scene that runs now brings its own with its next packet.
        SCENE_AT.store(0, Relaxed);
        forget_scene(&SCENE_STATE, &SCENE_ARMED, over);
    }
    if crate::FULL_LOG {
        for r in RESET_LOG.iter().map(|r| r.swap(0, Relaxed)).filter(|&r| r != 0) {
            crate::media::note(format!(
                "stream {} emptied by thread {}: left {:#x}, a scene of the table runs: {}",
                r & 0x3ff, r >> 32, r >> 12 & 0xffff, r >> 11 & 1
            ));
        }
    }
}

/// Drops what an earlier sound left on a stream when another begins: at a sound's first packet
/// (`lead`), or after a silence, which a scene still running may have of its own. True when
/// something was left.
fn begin(word: &AtomicU32, scene: &AtomicU64, lead: bool, silent: u64, running: bool) -> bool {
    let gap = silent > GAP_MS;
    let mut left = false;
    if lead || (gap && !RESET_DROPS) {
        left |= word.swap(0, Relaxed) != 0;
    }
    if lead || (gap && !running) {
        left |= scene.swap(0, Relaxed) != 0;
    }
    left
}
fn now_ms() -> u64 {
    static START: std::sync::OnceLock<std::time::Instant> = std::sync::OnceLock::new();
    START.get_or_init(std::time::Instant::now).elapsed().as_millis() as u64 + 1
}
static TRIGGERS: AtomicUsize = AtomicUsize::new(0);

/// Table bits: 1 strong, 2 slurs, 4 mild, 8 sexual talk, 16 sexual sounds.
fn wanted(media: usize) -> u32 {
    [
        (settings::MEDIA_PROFANITY, 1),
        (settings::MEDIA_SLURS, 2),
        (settings::MEDIA_MILD, 4),
        (settings::MEDIA_SEX_TALK, 8),
        (settings::MEDIA_SEX_SOUNDS, 16),
    ]
    .iter()
    .filter(|(m, _)| media & m != 0)
    .fold(0, |b, (_, w)| b | w)
}

pub(crate) fn fnv(b: &[u8]) -> u64 {
    let mut h: u64 = 0xcbf2_9ce4_8422_2325;
    for &x in b {
        h ^= u64::from(x);
        h = h.wrapping_mul(0x100_0000_01b3);
    }
    h
}

fn entries() -> usize {
    if TABLE.len() < 12 || &TABLE[..4] != b"MUTE" {
        return 0;
    }
    let n = u32::from_le_bytes(TABLE[8..12].try_into().unwrap()) as usize;
    if TABLE.len() < 12 + n * 12 { 0 } else { n }
}

/// The entry for a packet hash: skip | count << 8 | bits << 16.
pub(crate) fn find(hash: u64) -> Option<u32> {
    let n = entries();
    let key = |i: usize| u64::from_le_bytes(TABLE[12 + i * 8..20 + i * 8].try_into().unwrap());
    let (mut lo, mut hi) = (0, n);
    while lo < hi {
        let mid = (lo + hi) / 2;
        match key(mid).cmp(&hash) {
            std::cmp::Ordering::Less => lo = mid + 1,
            std::cmp::Ordering::Greater => hi = mid,
            std::cmp::Ordering::Equal => {
                let at = 12 + n * 8 + mid * 4;
                return Some(u32::from_le_bytes(TABLE[at..at + 4].try_into().unwrap()));
            }
        }
    }
    None
}

fn scene_entries() -> usize {
    if SCENES.len() < 12 || &SCENES[..4] != b"SCNE" {
        return 0;
    }
    let n = u32::from_le_bytes(SCENES[8..12].try_into().unwrap()) as usize;
    if SCENES.len() < 12 + n * 16 { 0 } else { n }
}
pub(crate) fn scene_find(hash: u64) -> Option<u64> {
    let n = scene_entries();
    let key = |i: usize| u64::from_le_bytes(SCENES[12 + i * 8..20 + i * 8].try_into().unwrap());
    let (mut lo, mut hi) = (0, n);
    while lo < hi {
        let mid = (lo + hi) / 2;
        match key(mid).cmp(&hash) {
            std::cmp::Ordering::Less => lo = mid + 1,
            std::cmp::Ordering::Greater => hi = mid,
            std::cmp::Ordering::Equal => {
                let at = 12 + n * 8 + mid * 8;
                return Some(u64::from_le_bytes(SCENES[at..at + 8].try_into().unwrap()));
            }
        }
    }
    None
}

/// One packet of a stream for scenes: the info of the scene it shows, if any.
pub(crate) fn scene_step(state: &AtomicU64, entry: Option<u64>) -> Option<u64> {
    let mut s = state.load(Relaxed);
    if let Some(e) = entry {
        s = e;
        SCENE_TRIGGERS.fetch_add(1, Relaxed);
    }
    let (skip, left, info) = (s & 0xffff, (s >> 16) & 0xffff, s >> 32);
    if left == 0 {
        return None;
    }
    if skip > 0 {
        state.store(s - 1, Relaxed);
        return None;
    }
    state.store(if left == 1 { 0 } else { s - (1 << 16) }, Relaxed);
    Some(info)
}

/// What a scene shows, for `hides`: its info without the channel bit.
pub(crate) fn shown(info: u64) -> u64 {
    info & !8
}
static ARMED: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);

/// Whether the scene showing now is one the user's filters hide (blur), from its info.
pub(crate) fn hides(info: u64, media: usize, rules: usize) -> bool {
    let cats = info & 0xff;
    let wanted = |c: u64, m: usize| cats & c != 0 && media & m != 0;
    if wanted(1, settings::MEDIA_HUGS) || wanted(2, settings::MEDIA_KISSES) || wanted(4, settings::MEDIA_SEX_SCENES) || wanted(8, settings::MEDIA_SEX_HINTS) {
        return true;
    }
    if media & settings::MEDIA_SCENES == 0 {
        return false;
    }
    (0..2).any(|sex| {
        let lv = (info >> (8 + 8 * sex)) & 0xff;
        (0..8).any(|k| lv & 1 << k != 0 && rules & settings::LEVELS[sex][k] != 0)
    })
}

/// What cutscenes show right now: by their own time, and by the sound that plays.
pub fn scene_info() -> u64 {
    let at = SCENE_AT.load(Relaxed);
    let heard = at != 0 && CLOCK.at(now_ms()).saturating_sub(at) < SCENE_HOLD_MS;
    scenes::info() | if heard { SCENE_INFO.load(Relaxed) } else { 0 }
}
/// For the screen cover: a cutscene is showing something the filters hide right now.
pub fn scene_blur() -> bool {
    hides(scene_info(), settings::media(), settings::rules())
}

/// What to do with one packet of `stream`; true = replace it. `state` is that stream's state.
pub(crate) fn step(state: &AtomicU32, entry: Option<u32>, bits: u32) -> bool {
    let mut s = state.load(Relaxed);
    if let Some(e) = entry.filter(|e| (e >> 16) & bits != 0) {
        s = e & 0xffff;
        TRIGGERS.fetch_add(1, Relaxed);
    }
    if s == 0 {
        return false;
    }
    let (skip, count) = (s & 0xff, s >> 8);
    let replace = skip == 0;
    s = if skip > 0 { skip - 1 | count << 8 } else { (count - 1) << 8 };
    state.store(s, Relaxed);
    replace
}

unsafe extern "C" fn process_packet(regs: *mut Regs) {
    let _spent = crate::spent::on(crate::spent::SPEECH);
    #[cfg(feature = "full-log")]
    PACKETS.fetch_add(1, Relaxed);
    let media = settings::media();
    let bits = wanted(media);
    let scenes = media & scenes::WATCHED != 0 && scene_entries() > 0;
    if bits == 0 && !scenes {
        // Switched off: nothing counted before may act once it is on again.
        if ARMED.swap(false, Relaxed) {
            STATE.iter().for_each(|s| s.store(0, Relaxed));
            SCENE_STATE.iter().for_each(|s| s.store(0, Relaxed));
        }
        return;
    }
    ARMED.store(true, Relaxed);
    let req = unsafe { (*regs).rcx };
    if req < 0x1_0000 {
        return;
    }
    // SAFETY: the routine reads the same fields right after this hook.
    let (packet, size, stream, lead) = unsafe {
        (
            *(req as *const usize),
            *((req + 8) as *const usize),
            *((req + 0x14) as *const i32),
            *((req + 0x20) as *const u32),
        )
    };
    let Some(state) = usize::try_from(stream).ok().and_then(|s| STATE.get(s)) else {
        return;
    };
    if packet < 0x1_0000 || !(3..=4096).contains(&size) {
        return;
    }
    let s = stream as usize;
    let now = CLOCK.at(now_ms());
    let silent = now.saturating_sub(LAST[s].swap(now, Relaxed));
    if begin(state, &SCENE_STATE[s], lead != 0, silent, scenes::runs()) && crate::FULL_LOG {
        crate::media::note(format!("stream {stream}: another sound begins (lead {lead}, silent {silent} ms), what the last one left is dropped"));
    }
    let bytes = unsafe { std::slice::from_raw_parts((packet + 2) as *const u8, size - 2) };
    let hash = fnv(bytes);
    let mut replace = bits != 0 && step(state, find(hash), bits);
    if scenes {
        let entry = scene_find(hash);
        if entry.is_some() {
            SCENE_ARMED[s].store(now, Relaxed);
        }
        if let Some(info) = scene_step(&SCENE_STATE[s], entry) {
            // 8 only tells which channel the trigger is on; for pictures the same bit is a hint.
            SCENE_INFO.store(shown(info), Relaxed);
            SCENE_AT.store(now, Relaxed);
            // Sexual sounds on: a sexual scene's voices go quiet (not a channel without any),
            // whether or not the picture is blurred.
            if info & 4 != 0 && info & 8 == 0 && media & settings::MEDIA_SEX_SOUNDS != 0 {
                replace = true;
            }
        }
    }
    if replace {
        unsafe {
            *(req as *mut usize) = SILENCE.as_ptr() as usize;
            *((req + 8) as *mut usize) = SILENCE.len();
        }
        MUTED.fetch_add(1, Relaxed);
    }
}

unsafe extern "C" fn stream_reset(regs: *mut Regs) {
    // SAFETY: the routine reads the same field right after this hook.
    let stream = unsafe { *(((*regs).rcx as usize + VOICE_STREAM) as *const u32) } as usize;
    let Some(state) = STATE.get(stream).filter(|_| stream < 256) else {
        return;
    };
    let running = scenes::runs();
    let left = state.load(Relaxed);
    let n = RESETS.fetch_add(1, Relaxed);
    RESETS_LEFT.fetch_add(usize::from(left != 0), Relaxed);
    if crate::FULL_LOG {
        // SAFETY: a question about the thread itself.
        let thread = unsafe { windows_sys::Win32::System::Threading::GetCurrentThreadId() };
        let line = u64::from(thread) << 32 | u64::from(left & 0xffff) << 12 | u64::from(running) << 11 | 1 << 10 | stream as u64;
        RESET_LOG[n % RESET_LOG.len()].store(line, Relaxed);
    }
    if RESET_DROPS {
        emptied(state, &SCENE_STATE[stream], running);
    }
}
/// The stream's word goes with the sound it was in. What a cutscene counted stays while one runs:
/// its sound may be emptied and filled again on the way (a jump).
fn emptied(word: &AtomicU32, scene: &AtomicU64, running: bool) {
    word.store(0, Relaxed);
    if !running {
        scene.store(0, Relaxed);
    }
}

pub(crate) const PLACES: [(usize, &[u8]); 3] =
    [(PROCESS_PACKET, &PROLOGUE), (scenes::STEPPED, &scenes::PROLOGUE), (STREAM_RESET, &RESET_PROLOGUE)];
/// Without the cutscenes' own hook the words are muted, and scenes hidden by their sound alone.
pub(crate) fn install(base: usize) -> parts::Started {
    if entries() == 0 && scene_entries() == 0 {
        return (parts::State::Off(parts::NO_TABLE), "speech mute: no table".into());
    }
    BASE.store(base, Relaxed);
    let packets = hook::hook_entry(base + PROCESS_PACKET, &PROLOGUE, process_packet, "speech mute");
    let every = packets.is_err();
    let mut hooks = vec![packets, hook::hook_entry(base + scenes::STEPPED, &scenes::PROLOGUE, scenes::stepped, "cutscene step")];
    if RESET_DROPS || crate::FULL_LOG {
        hooks.push(hook::hook_entry(base + STREAM_RESET, &RESET_PROLOGUE, stream_reset, "stream reset"));
    }
    parts::place(hooks, every)
}

/// How many sound packets came since this was last asked, muted or not and with the filters on
/// or off: whether the game still plays out its sounds with the volume at 0, for example.
#[cfg(feature = "full-log")]
static PACKETS: AtomicUsize = AtomicUsize::new(0);
#[cfg(feature = "full-log")]
pub(crate) fn packets() -> String {
    format!("{} audio packets{}", PACKETS.swap(0, Relaxed), if paused() { " (paused now)" } else { "" })
}

pub(crate) fn details() -> String {
    format!(
        "speech_words={} speech_triggers={} speech_packets_muted={} stream_resets={} (with something left {}) scenes_started={} scene_triggers={}/{}",
        entries(),
        TRIGGERS.load(Relaxed),
        MUTED.load(Relaxed),
        RESETS.load(Relaxed),
        RESETS_LEFT.load(Relaxed),
        scenes::started(),
        SCENE_TRIGGERS.load(Relaxed),
        scene_entries()
    )
}

/// The info of every scene span, the bits of every muted line and the bits a setting
/// mutes, for the tests.
#[cfg(test)]
pub(crate) fn scene_infos() -> Vec<u64> {
    let n = scene_entries();
    (0..n).map(|i| u64::from_le_bytes(SCENES[12 + n * 8 + i * 8..20 + n * 8 + i * 8].try_into().unwrap()) >> 32).collect()
}
#[cfg(test)]
pub(crate) fn mute_bits() -> Vec<u32> {
    let n = entries();
    (0..n).map(|i| u32::from_le_bytes(TABLE[12 + n * 8 + i * 4..16 + n * 8 + i * 4].try_into().unwrap()) >> 16).collect()
}
#[cfg(test)]
pub(crate) fn mutes(media: usize) -> u32 {
    wanted(media)
}
#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn table_is_sorted_and_found() {
        let n = entries();
        assert!(n > 0);
        let key = |i: usize| u64::from_le_bytes(TABLE[12 + i * 8..20 + i * 8].try_into().unwrap());
        assert!((1..n).all(|i| key(i - 1) < key(i)));
        for i in [0, n / 2, n - 1] {
            assert!(find(key(i)).is_some());
        }
        assert_eq!(find(key(0).wrapping_sub(1)).filter(|_| key(0) > 0), None);
    }

    #[test]
    fn trigger_skips_then_replaces() {
        let s = AtomicU32::new(0);
        // Trigger: skip 2 packets (the trigger is the first), then replace 3.
        let e = Some(2 | 3 << 8 | 1 << 16);
        let got: Vec<bool> = [e, None, None, None, None, None]
            .iter()
            .map(|&x| step(&s, x, 1))
            .collect();
        assert_eq!(got, [false, false, true, true, true, false]);
        // A word whose filter is off does nothing.
        let s = AtomicU32::new(0);
        assert!(!step(&s, Some(1 << 8 | 4 << 16), 1));
        assert!(!step(&s, None, 1));
        // Starting on the trigger itself.
        let s = AtomicU32::new(0);
        assert!(step(&s, Some(2 << 8 | 8 << 16), 8 | 1));
        assert!(step(&s, None, 9));
        assert!(!step(&s, None, 9));
    }

    #[test]
    fn scene_table_arms_and_runs_out() {
        assert!(scene_entries() > 0);
        let st = AtomicU64::new(0);
        // skip 1, then 2 packets of a kiss.
        let e = 1 | 2 << 16 | 2u64 << 32;
        let got: Vec<Option<u64>> = [Some(e), None, None, None].iter().map(|&x| scene_step(&st, x)).collect();
        assert_eq!(got, [None, Some(2), Some(2), None]);
    }

    #[test]
    fn a_sound_takes_nothing_from_the_one_before_it() {
        // A kiss with 71 s to go and a word with 5 s, both cut off by a skip.
        let left = || (AtomicU32::new(255 << 8), AtomicU64::new(3550 << 16 | 2u64 << 32));
        // Another sound's first packet, right after.
        let (w, s) = left();
        assert!(begin(&w, &s, true, 20, true));
        assert!(!step(&w, None, 31) && scene_step(&s, None).is_none());
        // Its own trigger may be that very packet.
        assert!(step(&w, Some(2 << 8 | 1 << 16), 1));
        // The same sound going on.
        let (w, s) = left();
        assert!(!begin(&w, &s, false, 20, false) && !begin(&w, &s, false, 240, false));
        assert!(step(&w, None, 31) && scene_step(&s, None) == Some(2));
        // A sound begun in its middle has no first packet, but a silence before it.
        assert!(begin(&w, &s, false, 501, false));
        assert!(!step(&w, None, 31) && scene_step(&s, None).is_none());
        // A cutscene that still runs keeps its moment over a silence.
        let (w, s) = left();
        assert!(begin(&w, &s, false, 501, true));
        assert!(!step(&w, None, 31) && scene_step(&s, None) == Some(2));
    }

    #[test]
    fn a_scene_left_for_another_one_takes_only_its_own_along() {
        // The first scene's voices with 71 s to go, armed before the next one began, and that one's.
        let states = [AtomicU64::new(3550 << 16 | 4u64 << 32), AtomicU64::new(100 << 16 | 4u64 << 32)];
        let armed = [AtomicU64::new(1_000), AtomicU64::new(1_040)];
        forget_scene(&states, &armed, 1_032);
        assert_eq!(scene_step(&states[0], None), None);
        assert_eq!(scene_step(&states[1], None), Some(4));
        // Nothing runs any more.
        forget_scene(&states, &armed, u64::MAX);
        assert_eq!(scene_step(&states[1], None), None);
    }

    #[test]
    fn an_emptied_stream_takes_no_word_along() {
        for silent in [0, 20, 499] {
            // Begun in its middle: neither a first packet nor a silence tells it from the last one.
            let (w, s) = (AtomicU32::new(255 << 8), AtomicU64::new(3550 << 16 | 2u64 << 32));
            emptied(&w, &s, true);
            begin(&w, &s, false, silent, true);
            assert!(!step(&w, None, 31));
            // The cutscene goes on, and so does what it shows; without one that goes too.
            assert_eq!(scene_step(&s, None), Some(2));
            emptied(&w, &s, false);
            assert!(scene_step(&s, None).is_none());
        }
    }

    #[test]
    fn a_pause_does_not_count() {
        let c = PlayClock { turn: AtomicU64::new(0), held: AtomicU64::new(0) };
        c.turn(1000, true);
        assert_eq!(c.at(1000), 1000);
        c.turn(1016, false);
        let shown = c.at(1016);
        // A pause of a minute: the moment is still showing in it and right after it.
        let mut now = 1016;
        while now < 61_016 {
            now += 16;
            c.turn(now, true);
            assert!(c.at(now) - shown < SCENE_HOLD_MS && c.at(now + 15) - shown < GAP_MS);
        }
        // Played on without a packet of the scene: over after the usual time.
        for _ in 0..100 {
            now += 16;
            c.turn(now, false);
        }
        assert_eq!(c.at(now) - shown, 1600);
        assert!(c.at(now) - shown >= SCENE_HOLD_MS);
    }

    #[test]
    fn a_hug_scene_is_no_sexual_hint() {
        // Its trigger is on the music channel (8): the same bit is a hint for pictures only.
        let hints = settings::MEDIA_SEX_HINTS | settings::MEDIA_KISSES | settings::MEDIA_SEX_SCENES;
        assert!(!hides(shown(9), hints, 0));
        assert!(hides(shown(9), settings::MEDIA_HUGS, 0));
        assert!(hides(9, hints, 0), "a picture with a hint");
    }
    #[test]
    fn scene_hides_by_category_and_level() {
        let kiss = 2u64;
        assert!(hides(kiss, settings::MEDIA_KISSES, 0));
        assert!(!hides(kiss, settings::MEDIA_HUGS, 0));
        // Women nude (level 7) shows only blur when pictures are filtered and nudity blocked.
        let nude_w = 1u64 << (8 + 7);
        let nudity = settings::LEVELS[0][7];
        assert!(hides(nude_w, settings::MEDIA_SCENES, nudity));
        assert!(!hides(nude_w, settings::MEDIA_SCENES, 0));
        assert!(!hides(nude_w, 0, nudity));
        // Men underwear (level 6).
        let briefs_m = 1u64 << (16 + 6);
        assert!(hides(briefs_m, settings::MEDIA_SCENES, settings::LEVELS[1][6]));
    }

    #[test]
    fn hash_matches_the_table_builder() {
        // FNV-1a 64 of "abc", as the offline tool computes it.
        assert_eq!(fnv(b"abc"), 0xe71f_a219_0541_574b);
    }
}
