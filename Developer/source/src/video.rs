//! Videos (TV in the world, full-screen videos, phone and social clips): a moment that the filters
//! hide is covered in the video's own frame (one plain dark grey, nothing shows through), right
//! after the game decoded it and before the frame goes to the screen. A TV in the world shows a
//! plain grey screen; a full-screen video is covered as a whole. Nothing is stored per video: a moment is known by the video's name and
//! its time, from the offline table `videos.bin`.
//!
//! The table: "VIDS", version 2, n videos, m spans; n × (u32 key, u32 first span, u32 spans),
//! sorted by key; m × (u32 first frame, u32 last frame, u32 info): frames of the video counted
//! from 0, both ends included, cut where the picture changes (shot cuts found offline on every
//! frame). The key is
//! `joaat("movies/" + lowercase(name) + ".bk2")`, the name as the game opens it
//! (`Category/NAME`). Info as the scene table's (`speech::hides`).
//!
//! Words written in a video (captions, the news strip, a chat) are covered one by one, where they
//! stand in that frame, by the switches for words on screen. The table `vwords.bin`: "VWRD",
//! version 1, n videos, m rows; n × (u32 key, u32 first row, u32 rows), sorted by key; m × (u32
//! first frame, u8 frames, u8 kinds as the word list's, u16 0, 4 × u16 left, top, right, bottom in
//! 1/65535 of the picture), a video's rows sorted by first frame.
//!
//! The player (`rsi` in the decode function): the HBINK at +0x50, Bink's buffer list from +0x58
//! (see `reel.rs`, which does the covering), the state at +0x1C4 (9 while playing), fps (f32) at
//! +0x204.
use std::sync::atomic::{AtomicU64, AtomicUsize, Ordering::Relaxed};

use crate::hook::{self, Patch, Regs};
use crate::{mem, parts, settings};

static TABLE: &[u8] = include_bytes!("videos.bin");
static WORDS: &[u8] = include_bytes!("vwords.bin");

/// In the decode function, right after the decoded frame number was read from the HBINK:
/// `mov [rsi+0x1D0], eax` (eax = the frame).
const FRAME_READ: usize = 0x2e_f32d;
const FRAME_BYTES: [u8; 6] = [0x89, 0x86, 0xd0, 0x01, 0x00, 0x00];

static FRAMES_SEEN: AtomicU64 = AtomicU64::new(0);
static FRAMES_HIDDEN: AtomicU64 = AtomicU64::new(0);
static WORDS_COVERED: AtomicU64 = AtomicU64::new(0);
static LAYOUT_ODD: AtomicU64 = AtomicU64::new(0);

/// The videos open now: (player, key, when it was last opened or decoded), a few slots. The game
/// frees a player without a word, so the slot unused for the longest time makes room.
static OPEN: [(AtomicUsize, AtomicUsize, AtomicU64); 16] =
    [const { (AtomicUsize::new(0), AtomicUsize::new(0), AtomicU64::new(0)) }; 16];
static USES: AtomicU64 = AtomicU64::new(0);

pub(crate) fn joaat(s: &[u8]) -> u32 {
    let mut h: u32 = 0;
    for &b in s {
        h = h.wrapping_add(u32::from(b.to_ascii_lowercase()));
        h = h.wrapping_add(h << 10);
        h ^= h >> 6;
    }
    h = h.wrapping_add(h << 3);
    h ^= h >> 11;
    h.wrapping_add(h << 15)
}

/// The key of a video as the game names it: a full path (`common:/movies/TV/NAME.bk2`, as the
/// game opens it) or `Category/NAME`. The key is joaat of `movies/category/name.bk2`.
pub(crate) fn key_of(name: &str) -> u32 {
    let mut path = name.replace('\\', "/").to_ascii_lowercase();
    if let Some(at) = path.find(":/") {
        path = path[at + 2..].to_string();
    }
    let path = path.trim_start_matches('/');
    let mut s = String::from("movies/");
    s.push_str(path.strip_prefix("movies/").unwrap_or(path));
    if !s.ends_with(".bk2") {
        s.push_str(".bk2");
    }
    joaat(s.as_bytes())
}

fn u32_at(i: usize) -> u32 {
    TABLE.get(i..i + 4).map_or(0, |b| u32::from_le_bytes(b.try_into().unwrap()))
}
const SPAN: usize = 12;

pub(crate) fn videos() -> usize {
    if TABLE.len() < 16 || &TABLE[..4] != b"VIDS" || u32_at(4) != 2 {
        return 0;
    }
    let (n, m) = (u32_at(8) as usize, u32_at(12) as usize);
    if TABLE.len() < 16 + n * 12 + m * SPAN {
        return 0;
    }
    n
}

/// The spans of a video: (first, count).
fn spans_of(key: u32) -> Option<(usize, usize)> {
    row_of(TABLE, videos(), key)
}

/// The row of `key` in a table's list of `n` videos: (first, count).
fn row_of(table: &[u8], n: usize, key: u32) -> Option<(usize, usize)> {
    let u32_at = |i: usize| table.get(i..i + 4).map_or(0, |b| u32::from_le_bytes(b.try_into().unwrap()));
    let (mut lo, mut hi) = (0, n);
    while lo < hi {
        let mid = (lo + hi) / 2;
        let k = u32_at(16 + mid * 12);
        match k.cmp(&key) {
            std::cmp::Ordering::Less => lo = mid + 1,
            std::cmp::Ordering::Greater => hi = mid,
            std::cmp::Ordering::Equal => {
                return Some((u32_at(20 + mid * 12) as usize, u32_at(24 + mid * 12) as usize))
            }
        }
    }
    None
}

/// The info of frame `frame` (from 0) of a video, if a span covers it.
pub(crate) fn info_at(key: u32, frame: u32) -> Option<u32> {
    let (first, count) = spans_of(key)?;
    let base = 16 + videos() * 12;
    let mut info = 0;
    for s in first..first + count {
        let at = base + s * SPAN;
        if (u32_at(at)..=u32_at(at + 4)).contains(&frame) {
            info |= u32_at(at + 8);
        }
    }
    (info != 0).then_some(info)
}

const WORD: usize = 16;
fn word_videos() -> usize {
    let at = |i: usize| WORDS.get(i..i + 4).map_or(0, |b| u32::from_le_bytes(b.try_into().unwrap()) as usize);
    let (n, m) = (at(8), at(12));
    if WORDS.get(..4) != Some(b"VWRD") || at(4) != 1 || WORDS.len() != 16 + n * 12 + m * WORD { 0 } else { n }
}

/// Calls `each` with the place (left, top, right, bottom in 1/65535) of every word of the `wanted`
/// kinds that stands in frame `frame` (from 0) of a video.
pub(crate) fn words_at(key: u32, frame: u32, wanted: u8, mut each: impl FnMut([u16; 4])) {
    let n = word_videos();
    let Some((first, count)) = row_of(WORDS, n, key).filter(|_| wanted != 0) else { return };
    let rows = &WORDS[16 + n * 12 + first * WORD..][..count * WORD];
    let start = |i: usize| u32::from_le_bytes(rows[i * WORD..i * WORD + 4].try_into().unwrap());
    // A row covers at most 255 frames, so only rows that start in the last 254 can matter.
    let (mut lo, mut hi) = (0, count);
    while lo < hi {
        let mid = (lo + hi) / 2;
        if start(mid) + 254 < frame { lo = mid + 1 } else { hi = mid }
    }
    for i in lo..count {
        let from = start(i);
        if from > frame {
            break;
        }
        let row = &rows[i * WORD..][..WORD];
        if frame - from < u32::from(row[4]) && row[5] & wanted != 0 {
            each(std::array::from_fn(|k| u16::from_le_bytes([row[8 + k * 2], row[9 + k * 2]])));
        }
    }
}

/// The game opened a video for `player`.
pub(crate) fn opened(player: usize, name: &str) -> bool {
    let key = key_of(name) as usize;
    let known = spans_of(key as u32).is_some() || row_of(WORDS, word_videos(), key as u32).is_some();
    let slot = OPEN
        .iter()
        .find(|s| s.0.load(Relaxed) == player)
        .or_else(|| OPEN.iter().min_by_key(|s| s.2.load(Relaxed)))
        .unwrap_or(&OPEN[0]);
    slot.2.store(USES.fetch_add(1, Relaxed) + 1, Relaxed);
    slot.1.store(if known { key } else { 0 }, Relaxed);
    slot.0.store(player, Relaxed);
    known
}

fn key_for(player: usize) -> Option<u32> {
    OPEN.iter()
        .find(|s| s.0.load(Relaxed) == player)
        .map(|s| {
            s.2.store(USES.fetch_add(1, Relaxed) + 1, Relaxed);
            s.1.load(Relaxed) as u32
        })
        .filter(|&k| k != 0)
}

unsafe extern "C" fn frame_read(regs: *mut Regs, _rdi: usize, _rbx: usize, rsi: usize) {
    let _spent = crate::spent::on(crate::spent::VIDEO);
    let player = rsi;
    let Some(key) = key_for(player) else { return };
    FRAMES_SEEN.fetch_add(1, Relaxed);
    // Bink counts frames from 1; the table from 0.
    let frame = unsafe { (*regs).rax } as u32;
    if frame == 0 || frame == u32::MAX {
        return;
    }
    let media = settings::media();
    let whole = info_at(key, frame - 1)
        .is_some_and(|info| crate::speech::hides(u64::from(info), media, settings::rules()));
    let mut places = [crate::reel::WHOLE; 32];
    let mut count = usize::from(whole);
    if !whole {
        words_at(key, frame - 1, crate::media::text_bits(media), |place| {
            if let Some(p) = places.get_mut(count) {
                *p = place;
                count += 1;
            }
        });
    }
    let _spent = (count != 0).then(|| crate::spent::on(crate::spent::VEIL));
    if mem::u8(player + 0x1c4) != Some(9) || !crate::reel::cover(mem::u64(player + 0x50).unwrap_or(0) as usize, &places[..count]) {
        LAYOUT_ODD.fetch_add(1, Relaxed);
    } else if count != 0 {
        if whole { &FRAMES_HIDDEN } else { &WORDS_COVERED }.fetch_add(1, Relaxed);
    }
}

pub(crate) const PLACES: [(usize, &[u8]); 1] = [(FRAME_READ, &FRAME_BYTES)];
/// `open`: the hook that tells which video a player shows. One is of no use without the other.
pub(crate) fn install(base: usize, open: Result<Patch, String>) -> parts::Started {
    if videos() == 0 {
        return (parts::State::Off(parts::NO_TABLE), "videos: no table".into());
    }
    let kept = crate::reel::install(base);
    let started = parts::place(vec![open, hook::hook_count(base + FRAME_READ, &FRAME_BYTES, frame_read, "video frames")], true);
    match (kept, started) {
        // The covers still work; beside them the picture may smear.
        (Err(e), (parts::State::On, placed)) => (parts::State::Partly(parts::MAY_SMEAR), format!("{placed}. {e}")),
        (Ok(()), (state, placed)) => (state, format!("{placed}. Frames kept clean")),
        (_, started) => started,
    }
}

pub(crate) fn details() -> String {
    format!(
        "video_frames_seen={} video_frames_hidden={} video_frames_with_words_covered={} video_layout_odd={}",
        FRAMES_SEEN.load(Relaxed),
        FRAMES_HIDDEN.load(Relaxed),
        WORDS_COVERED.load(Relaxed),
        LAYOUT_ODD.load(Relaxed)
    )
}

/// The info of every span, for the tests.
#[cfg(test)]
pub(crate) fn all_infos() -> Vec<u64> {
    let (n, m) = (videos(), u32_at(12) as usize);
    let base = 16 + n * 12;
    (0..m).map(|s| u64::from(u32_at(base + s * SPAN + 8))).collect()
}
#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn key_of_takes_the_games_full_path() {
        // As logged in game: the device prefix and folder come with the name.
        assert_eq!(key_of("common:/movies/TV/AD_PHIL.bk2"), 0x9b52_4dfa);
        assert_eq!(key_of("story000:/movies/tv/news_nar_wzl_mtl_wake_int.bk2"), 0x7bdd_77b8);
        assert_eq!(key_of("TV/AD_PHIL"), 0x9b52_4dfa);
        assert!(spans_of(key_of("common:/movies/TV/BRND_WZL_PROMO_DCTR.bk2")).is_some());
    }

    #[test]
    fn joaat_matches_the_archive_names() {
        // joaat of a known archive path (videos.csv: movies/arcadegames/bfyb_idle_screen_bink.bk2).
        assert_eq!(key_of("ArcadeGames/BFYB_IDLE_SCREEN_BINK"), joaat(b"movies/arcadegames/bfyb_idle_screen_bink.bk2"));
    }

    #[test]
    fn table_is_sorted_and_spans_found() {
        let n = videos();
        assert!(n > 0);
        assert!((1..n).all(|i| u32_at(16 + (i - 1) * 12) < u32_at(16 + i * 12)));
        let key = u32_at(16);
        let (first, count) = spans_of(key).unwrap();
        let at = 16 + n * 12 + first * SPAN;
        assert!(info_at(key, u32_at(at)).is_some());
        // Spans of a video are in order and never end before they start.
        let base = 16 + n * 12;
        assert!((0..u32_at(12) as usize).all(|s| u32_at(base + s * SPAN) <= u32_at(base + s * SPAN + 4)));
        assert!(count > 0);
    }

    #[test]
    fn written_words_are_covered_where_they_stand() {
        let n = word_videos();
        let at = |i: usize| u32::from_le_bytes(WORDS[i..i + 4].try_into().unwrap());
        assert!(n > 60 && (1..n).all(|i| at(16 + (i - 1) * 12) < at(16 + i * 12)));
        let base = 16 + n * 12;
        let mut most = 0;
        for v in 0..n {
            let (key, first, count) = (at(16 + v * 12), at(20 + v * 12) as usize, at(24 + v * 12) as usize);
            for i in first..first + count {
                let r = &WORDS[base + i * WORD..][..WORD];
                let edge = |k: usize| u16::from_le_bytes([r[8 + k * 2], r[9 + k * 2]]);
                assert!(r[4] > 0 && r[5] != 0 && r[5] < 16 && edge(0) < edge(2) && edge(1) < edge(3));
                assert!(i == first || at(base + (i - 1) * WORD) <= at(base + i * WORD));
                // Found on its first and last frame by the look-up, and only for its own kind.
                for f in [at(base + i * WORD), at(base + i * WORD) + u32::from(r[4]) - 1] {
                    let (mut seen, mut other, mut all) = (false, false, 0);
                    let own = [edge(0), edge(1), edge(2), edge(3)];
                    words_at(key, f, r[5], |p| seen |= p == own);
                    words_at(key, f, 0, |_| other = true);
                    words_at(key, f, 15, |_| all += 1);
                    assert!(seen && !other);
                    most = most.max(all);
                }
            }
        }
        assert!(most <= 32, "{most} words in one frame: more than `frame_read` covers");
    }

    #[test]
    fn a_playing_video_is_never_forgotten() {
        let key = key_of("TV/AD_PHIL");
        assert!(opened(0x10_0000, "common:/movies/TV/AD_PHIL.bk2"));
        for i in 1..500 {
            opened(0x10_0000 + i * 0x250, "common:/movies/none.bk2");
            assert_eq!(key_for(0x10_0000), Some(key), "after {i} other players");
        }
        OPEN.iter().for_each(|s| s.0.store(0, Relaxed));
    }
}
