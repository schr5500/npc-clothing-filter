//! How long the game waits for the mod, by place. Only in the full-log build.
use std::sync::atomic::{AtomicU64, Ordering::Relaxed};
use std::sync::OnceLock;
use std::time::Instant;

const NAMES: [&str; 16] = [
    "dress", "build", "tick", "frame", "dressed", "list", "decide", "stock", "text", "bound", "pictures", "speech", "read", "video",
    "veil", "cover",
];
pub(crate) const DRESS: usize = 0;
pub(crate) const BUILD: usize = 1;
pub(crate) const TICK: usize = 2;
pub(crate) const FRAME: usize = 3;
pub(crate) const DRESSED: usize = 4;
pub(crate) const LIST: usize = 5;
pub(crate) const DECIDE: usize = 6;
pub(crate) const STOCK: usize = 7;
pub(crate) const TEXT: usize = 8;
pub(crate) const BOUND: usize = 9;
pub(crate) const PICTURES: usize = 10;
pub(crate) const SPEECH: usize = 11;
pub(crate) const READ: usize = 12;
/// A decoded frame of any video, and the greying of one that is hidden.
pub(crate) const VIDEO: usize = 13;
pub(crate) const VEIL: usize = 14;
/// The scene cover's window put in its place.
pub(crate) const COVER: usize = 15;

/// Calls, microseconds together, the longest one, since the last line.
static SPENT: [[AtomicU64; 3]; NAMES.len()] = [const { [const { AtomicU64::new(0) }; 3] }; NAMES.len()];
pub(crate) struct Span(usize, Instant);
/// Counts the time until the result is dropped.
#[inline]
pub(crate) fn on(place: usize) -> Option<Span> {
    crate::FULL_LOG.then(|| Span(place, Instant::now()))
}
impl Drop for Span {
    fn drop(&mut self) {
        let us = self.1.elapsed().as_nanos() as u64 / 1000;
        let [n, all, most] = &SPENT[self.0];
        n.fetch_add(1, Relaxed);
        all.fetch_add(us, Relaxed);
        most.fetch_max(us, Relaxed);
    }
}
/// Microseconds since the first call, never 0.
fn now_us() -> u64 {
    static START: OnceLock<Instant> = OnceLock::new();
    START.get_or_init(Instant::now).elapsed().as_micros() as u64 + 1
}

/// The steps of the game's outfit task beside the game's own count of its frames: as many of
/// one as of the other, and the time between two steps is the time of a frame.
struct Steps {
    /// When the last one was, 0 in a loading screen; the game's two counts then.
    at: AtomicU64,
    counts: AtomicU64,
    steps: AtomicU64,
    frames: AtomicU64,
    timed: AtomicU64,
    longest: AtomicU64,
    over_33: AtomicU64,
    over_50: AtomicU64,
}
static STEPS: Steps = Steps::new();
impl Steps {
    const fn new() -> Self {
        const NONE: AtomicU64 = AtomicU64::new(0);
        Steps { at: NONE, counts: NONE, steps: NONE, frames: NONE, timed: NONE, longest: NONE, over_33: NONE, over_50: NONE }
    }
    /// `all` and `play`: the frames of the game so far, with and without those in a pause.
    fn step(&self, us: u64, all: u32, play: u32, loading: bool) {
        let counts = self.counts.swap(u64::from(all) << 32 | u64::from(play), Relaxed);
        let at = self.at.swap(if loading { 0 } else { us }, Relaxed);
        self.steps.fetch_add(1, Relaxed);
        if counts == 0 {
            return;
        }
        let (all, play) = (all.wrapping_sub((counts >> 32) as u32), play.wrapping_sub(counts as u32));
        self.frames.fetch_add(u64::from(all), Relaxed);
        // A pause or a loading screen in between: not the time of a frame.
        if at == 0 || loading || all != play {
            return;
        }
        let us = us - at;
        self.timed.fetch_add(1, Relaxed);
        self.longest.fetch_max(us, Relaxed);
        self.over_33.fetch_add(u64::from(us > 33_000), Relaxed);
        self.over_50.fetch_add(u64::from(us > 50_000), Relaxed);
    }
    fn line(&self) -> String {
        let [steps, frames, timed, longest, over_33, over_50] =
            [&self.steps, &self.frames, &self.timed, &self.longest, &self.over_33, &self.over_50].map(|x| x.swap(0, Relaxed));
        format!(" | outfit steps={steps} game frames={frames} timed={timed} longest={longest}us over33ms={over_33} over50ms={over_50}")
    }
}
pub(crate) fn step(all: u32, play: u32, loading: bool) {
    STEPS.step(now_us(), all, play, loading);
}

/// How often and how long the cover hid a scene.
struct Cover {
    /// The last turn it was seen to show, 0 when it does not.
    at: AtomicU64,
    times: AtomicU64,
    us: AtomicU64,
}
static SCENE: Cover = Cover { at: AtomicU64::new(0), times: AtomicU64::new(0), us: AtomicU64::new(0) };
impl Cover {
    fn turn(&self, us: u64, shown: bool) {
        let at = self.at.swap(if shown { us } else { 0 }, Relaxed);
        if at != 0 {
            self.us.fetch_add(us - at, Relaxed);
        } else if shown {
            self.times.fetch_add(1, Relaxed);
        }
    }
    fn line(&self) -> String {
        format!(" | scene covered={} for {}ms", self.times.swap(0, Relaxed), self.us.swap(0, Relaxed) / 1000)
    }
}
/// Every turn of the menu's thread.
pub(crate) fn cover(shown: bool) {
    if crate::FULL_LOG {
        SCENE.turn(now_us(), shown);
    }
}
/// Called once a second; a line every ten: place=calls/total us/longest us.
pub(crate) fn log() {
    static TURN: AtomicU64 = AtomicU64::new(0);
    if !crate::FULL_LOG || TURN.fetch_add(1, Relaxed) % 10 != 9 {
        return;
    }
    let mut line = String::from("Time in 10 s:");
    for (name, [n, all, most]) in NAMES.iter().zip(&SPENT) {
        let v = [n, all, most].map(|x| x.swap(0, Relaxed));
        if v[0] > 0 {
            line.push_str(&format!(" {name}={}/{}/{}", v[0], v[1], v[2]));
        }
    }
    line.push_str(&STEPS.line());
    line.push_str(&SCENE.line());
    crate::log(&line);
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn frame_times_leave_out_pauses_and_loading() {
        let s = Steps::new();
        // (milliseconds since the last step, frames, frames outside a pause, loading)
        let steps = [
            (0, 1, 1, false),
            (16, 1, 1, false),
            (33, 1, 1, false),
            (34, 1, 1, false),
            (51, 1, 1, false),
            (900, 1, 0, false), // paused
            (700, 5, 1, false), // a pause ended in between
            (20, 1, 1, false),
            (400, 1, 1, true), // a loading screen comes, stays, goes
            (3000, 9, 9, true),
            (800, 1, 1, false),
            (40, 2, 2, false),
        ];
        let (mut us, mut all, mut play) = (1000, u32::MAX - 3, 7u32);
        for (ms, a, p, loading) in steps {
            us += ms * 1000;
            all = all.wrapping_add(a);
            play += p;
            s.step(us, all, play, loading);
        }
        assert_eq!(s.line(), " | outfit steps=12 game frames=24 timed=6 longest=51000us over33ms=3 over50ms=1");
        // Counted from the start again.
        s.step(us + 10_000, all.wrapping_add(1), play + 1, false);
        assert_eq!(s.line(), " | outfit steps=1 game frames=1 timed=1 longest=10000us over33ms=0 over50ms=0");
    }

    #[test]
    fn the_covers_time_is_counted_while_it_shows() {
        let c = Cover { at: AtomicU64::new(0), times: AtomicU64::new(0), us: AtomicU64::new(0) };
        for (ms, shown) in [(1, false), (16, true), (32, true), (48, false), (500, false), (516, true), (532, true)] {
            c.turn(ms * 1000, shown);
        }
        assert_eq!(c.line(), " | scene covered=2 for 48ms");
        // Still there in the next line, not counted as another time.
        c.turn(632_000, false);
        assert_eq!(c.line(), " | scene covered=0 for 100ms");
    }

    /// What the numbers cost a frame (run with --ignored --nocapture).
    #[test]
    #[ignore]
    fn counting_time() {
        let n = 1_000_000u32;
        let t = Instant::now();
        for i in 0..n {
            step(i, i, false);
        }
        println!("a step: {:.1} ns", t.elapsed().as_nanos() as f64 / f64::from(n));
        let t = Instant::now();
        for i in 0..n {
            SCENE.turn(now_us(), i % 5 != 0);
        }
        println!("a turn: {:.1} ns", t.elapsed().as_nanos() as f64 / f64::from(n));
    }
}
