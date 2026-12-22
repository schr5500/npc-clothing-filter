//! What a video's decoder reads is never what the filter paints.
//!
//! Bink decodes a frame into one of its buffers and builds it from the one before, and the game
//! shows those same buffers. Paint left in them would be carried on by the next frames: smeared
//! over the picture beside the cover and left there after it. So before a cover is painted, the
//! clean planes are kept, and while the next frame is decoded Bink's buffer list points at them.
//! The buffer about to be written (not shown any more) gets its own clean bytes back. Checked
//! offline against the untouched decode: no byte differs (`Tools/stage2`, `clean.py`).
//!
//! The HBINK: picture width +0, height +4, the registered buffer list at +0xB0. The list: sets
//! +0, luma width +4, height +8, chroma width +0xC, height +0x10, the set decoded last +0x14,
//! sets from +0x18: 80 bytes each, planes of 16: pointer, Allocate, pitch.
use std::collections::HashMap;
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering::Relaxed};
use std::sync::{Mutex, MutexGuard};

use windows_sys::Win32::System::Memory::{VirtualProtect, PAGE_READWRITE};

use crate::mem;

const LIST: usize = 0xb0;
const SETS: usize = 3;

#[derive(Clone, Copy, PartialEq, Eq, Debug, Default)]
struct Plane {
    at: usize,
    pitch: usize,
    width: usize,
    height: usize,
    /// The part of the buffer that is picture; the rest is the decoder's padding.
    shown: (usize, usize),
}

/// The buffer list of a video, read and checked.
#[derive(Clone, Copy)]
struct Buffers {
    list: usize,
    sets: usize,
    last: usize,
    planes: [[Plane; 3]; SETS],
}

fn buffers(bink: usize) -> Option<Buffers> {
    let word = |a: usize| mem::u32(a).map(|v| v as usize);
    let list = mem::u64(bink + LIST)? as usize;
    let (width, height) = (word(bink)?, word(bink + 4)?);
    let (sets, last) = (word(list)?, word(list + 0x14)?);
    let (yw, yh, cw, ch) = (word(list + 4)?, word(list + 8)?, word(list + 0xc)?, word(list + 0x10)?);
    let sane = |n: usize| (16..=8192).contains(&n);
    if !(1..=SETS).contains(&sets) || last >= sets || ![yw, yh, cw, ch, width, height].into_iter().all(sane) {
        return None;
    }
    let mut planes = [[Plane::default(); 3]; SETS];
    for (s, set) in planes.iter_mut().enumerate().take(sets) {
        for (k, p) in set.iter_mut().enumerate() {
            let at = list + 0x18 + 80 * s + 16 * k;
            let (w, h) = if k == 0 { (yw, yh) } else { (cw, ch) };
            let half = |n: usize| if k == 0 { n } else { n.div_ceil(2) };
            *p = Plane {
                at: mem::u64(at)? as usize,
                pitch: word(at + 12)?,
                width: w,
                height: h,
                shown: (half(width).min(w), half(height).min(h)),
            };
            if p.at == 0 || word(at + 8)? == 0 || p.pitch < w || p.pitch > 16384 {
                return None;
            }
        }
    }
    Some(Buffers { list, sets, last, planes })
}

type Place = [u16; 4];
/// The covers painted on one set, and its planes as they were before.
#[derive(Default)]
struct Set {
    painted: Vec<Place>,
    planes: [Plane; 3],
    clean: [Vec<u8>; 3],
}

impl Set {
    fn keep(&mut self, planes: [Plane; 3]) {
        self.planes = planes;
        for (keep, p) in self.clean.iter_mut().zip(planes) {
            // SAFETY: a plane of the decoder's list, `pitch` × `height` bytes, on the thread that decodes it.
            let bytes = unsafe { std::slice::from_raw_parts(p.at as *const u8, p.pitch * p.height) };
            keep.clear();
            keep.extend_from_slice(bytes);
        }
    }
    fn give_back(&mut self) {
        for (keep, p) in self.clean.iter().zip(self.planes) {
            // SAFETY: as `keep`; the planes were compared with the list just before.
            unsafe { std::ptr::copy_nonoverlapping(keep.as_ptr(), p.at as *mut u8, keep.len()) };
        }
        self.painted.clear();
    }
}

#[derive(Default)]
struct Reel {
    sets: [Set; SETS],
    /// The list's pointers while Bink reads the clean planes: (where in the list, the game's own).
    lent: Vec<(usize, usize)>,
}

static REELS: Mutex<Option<HashMap<usize, Box<Reel>>>> = Mutex::new(None);
/// How many videos have covers now: nothing at all is done for the others.
static HELD: AtomicUsize = AtomicUsize::new(0);

fn reels() -> MutexGuard<'static, Option<HashMap<usize, Box<Reel>>>> {
    REELS.lock().unwrap_or_else(|e| e.into_inner())
}
/// The reel of a video, out of the table while it is worked on: a video is decoded, painted and
/// closed by one thread at a time, and other videos do not wait for the copying.
fn take(bink: usize) -> Option<Box<Reel>> {
    if HELD.load(Relaxed) == 0 {
        return None;
    }
    let mut all = reels();
    let r = all.as_mut()?.remove(&bink);
    HELD.store(all.as_ref().map_or(0, HashMap::len), Relaxed);
    r
}
fn put(bink: usize, reel: Box<Reel>) {
    let mut all = reels();
    let map = all.get_or_insert_with(HashMap::new);
    map.insert(bink, reel);
    HELD.store(map.len(), Relaxed);
}

/// Before Bink decodes a frame.
fn before(bink: usize) {
    let Some(mut reel) = take(bink) else { return };
    let Some(b) = buffers(bink) else { return };
    let next = (b.last + 1) % b.sets;
    for (s, set) in reel.sets.iter_mut().enumerate() {
        if set.painted.is_empty() {
            continue;
        }
        if s >= b.sets || set.planes != b.planes[s] {
            set.painted.clear(); // other buffers than those painted: nothing of ours is in them
        } else if s == next {
            set.give_back();
        } else {
            for (k, clean) in set.clean.iter().enumerate() {
                let at = b.list + 0x18 + 80 * s + 16 * k;
                reel.lent.push((at, b.planes[s][k].at));
                // SAFETY: the pointer field just read; put back in `after`, on this same thread.
                unsafe { std::ptr::write_volatile(at as *mut usize, clean.as_ptr() as usize) };
            }
        }
    }
    put(bink, reel);
}

/// After it: the list is the game's own again.
fn after(bink: usize) {
    let Some(mut reel) = take(bink) else { return };
    for (at, own) in reel.lent.drain(..) {
        // SAFETY: the fields changed in `before`; the video is still open.
        unsafe { std::ptr::write_volatile(at as *mut usize, own) };
    }
    put(bink, reel);
}

/// The video jumps: Bink builds the frame it jumps to from what is in the buffers now, and may write
/// any of them, so all get their clean bytes back first.
fn jumped(bink: usize) {
    let Some(mut reel) = take(bink) else { return };
    let Some(b) = buffers(bink) else { return };
    for (set, planes) in reel.sets.iter_mut().zip(b.planes).filter(|(set, _)| !set.painted.is_empty()) {
        if set.planes == planes && stands(&planes, &set.painted) {
            set.give_back();
        }
        set.painted.clear();
    }
    put(bink, reel);
}

/// A place of the tables in a plane whose picture is `w` × `h`: (left, top, columns, rows).
fn part_of(p: &Place, w: usize, h: usize) -> (usize, usize, usize, usize) {
    let low = |v: u16, n: usize| usize::from(v) * n / 65535;
    let high = |v: u16, n: usize| (usize::from(v) * n).div_ceil(65535).min(n);
    let (x, y) = (low(p[0], w), low(p[1], h));
    (x, y, high(p[2], w).saturating_sub(x), high(p[3], h).saturating_sub(y))
}

pub(crate) const WHOLE: Place = [0, 0, u16::MAX, u16::MAX];
/// Dark grey: luma 48, no colour.
const VEIL: [u8; 3] = [48, 128, 128];

/// The rows of a place in a plane: (first byte, columns).
fn rows_of(p: &Plane, place: &Place) -> impl DoubleEndedIterator<Item = (usize, usize)> {
    let (x, y, cols, rows) = part_of(place, p.shown.0, p.shown.1);
    // The padding goes with a whole cover: a filtered edge may reach into it.
    let (cols, rows) = if *place == WHOLE { (p.width, p.height) } else { (cols, rows) };
    let (at, pitch) = (p.at + x, p.pitch);
    // Inside the plane: x + cols ≤ width ≤ pitch, row < height.
    (y..y + rows).map(move |row| (at + row * pitch, cols))
}
fn paint(planes: &[Plane; 3], places: &[Place]) {
    for (p, value) in planes.iter().zip(VEIL) {
        for (at, cols) in places.iter().flat_map(|place| rows_of(p, place)) {
            // SAFETY: a row of the plane, see `rows_of`.
            unsafe { std::ptr::write_bytes(at as *mut u8, value, cols) };
        }
    }
}
/// The paint is still there: a decode that went past this file would have written over it.
fn stands(planes: &[Plane; 3], places: &[Place]) -> bool {
    planes.iter().zip(VEIL).all(|(p, value)| {
        places.iter().all(|place| {
            let mut rows = rows_of(p, place);
            let (first, last) = (rows.next(), rows.next_back());
            let middle = rows.nth((p.height / 2).min(rows.size_hint().0 / 2));
            [first, middle, last].into_iter().flatten().all(|(at, cols)| {
                // SAFETY: a row of the plane, see `rows_of`.
                unsafe { std::slice::from_raw_parts(at as *const u8, cols) }.iter().all(|&v| v == value)
            })
        })
    })
}

/// Set when Bink's calls go through this file. Without it nothing can be kept or given back, and
/// a cover is painted each time anew.
static WATCHED: AtomicBool = AtomicBool::new(cfg!(test));

/// Covers `places` (1/65535 of the picture) on the frame decoded last, or nothing when there are
/// none. A frame that stays on screen is not painted twice. False: the buffers are not as known.
pub(crate) fn cover(bink: usize, places: &[Place]) -> bool {
    if places.is_empty() && HELD.load(Relaxed) == 0 {
        return true;
    }
    if !WATCHED.load(Relaxed) {
        let Some(b) = buffers(bink) else { return false };
        paint(&b.planes[b.last], places);
        return true;
    }
    let mut reel = match take(bink) {
        Some(r) => r,
        None if places.is_empty() => return true,
        None => Box::default(),
    };
    let Some(b) = buffers(bink) else { return false };
    let (set, planes) = (&mut reel.sets[b.last], b.planes[b.last]);
    let ours = !set.painted.is_empty() && set.planes == planes && stands(&planes, &set.painted);
    if !(ours && set.painted == places) {
        if ours {
            set.give_back(); // the settings changed while this frame stands
        }
        set.painted.clear();
        if !places.is_empty() {
            set.keep(planes);
            paint(&planes, places);
            set.painted.extend_from_slice(places);
        }
    }
    put(bink, reel);
    true
}

static REAL: [AtomicUsize; 5] = [const { AtomicUsize::new(0) }; 5];
type Call = unsafe extern "system" fn(usize, usize, usize, usize) -> usize;
unsafe fn real(k: usize, a: usize, b: usize, c: usize, d: usize) -> usize {
    let f: Call = unsafe { std::mem::transmute(REAL[k].load(Relaxed)) };
    unsafe { f(a, b, c, d) }
}
unsafe extern "system" fn decode(bink: usize, b: usize, c: usize, d: usize) -> usize {
    before(bink);
    let r = unsafe { real(0, bink, b, c, d) };
    after(bink);
    r
}
unsafe extern "system" fn decode_start(bink: usize, b: usize, c: usize, d: usize) -> usize {
    before(bink);
    unsafe { real(1, bink, b, c, d) }
}
unsafe extern "system" fn decode_wait(bink: usize, b: usize, c: usize, d: usize) -> usize {
    let r = unsafe { real(2, bink, b, c, d) };
    after(bink);
    r
}
unsafe extern "system" fn jump(bink: usize, b: usize, c: usize, d: usize) -> usize {
    jumped(bink);
    unsafe { real(3, bink, b, c, d) }
}
unsafe extern "system" fn close(bink: usize, b: usize, c: usize, d: usize) -> usize {
    let r = unsafe { real(4, bink, b, c, d) };
    drop(take(bink)); // after: the decoder's threads have stopped
    r
}

/// Stands between the game (its module at `base`) and Bink, in the game's import table.
pub(crate) fn install(base: usize) -> Result<(), String> {
    let calls: [(&str, Call); 5] = [
        ("BinkDoFrame", decode),
        ("BinkDoFrameAsyncMulti", decode_start),
        ("BinkDoFrameAsyncWait", decode_wait),
        ("BinkGoto", jump),
        ("BinkClose", close),
    ];
    let mut slots = [0; 5];
    for (slot, (name, _)) in slots.iter_mut().zip(&calls) {
        *slot = crate::iat::import_slot_any(base, name).ok_or_else(|| format!("video library: no {name}"))?;
    }
    // Waiting and closing first: they do nothing while no video has a cover.
    for k in [4, 2, 3, 0, 1] {
        let (slot, ours) = (slots[k], calls[k].1 as usize);
        let mut old = 0;
        // SAFETY: an entry of the loaded module's import table; eight aligned bytes.
        unsafe {
            REAL[k].store(std::ptr::read_volatile(slot as *const usize), Relaxed);
            if VirtualProtect(slot as _, 8, PAGE_READWRITE, &mut old) == 0 {
                return Err(format!("video library: {} cannot be changed", calls[k].0));
            }
            std::ptr::write_volatile(slot as *mut usize, ours);
            VirtualProtect(slot as _, 8, old, &mut old);
        }
    }
    WATCHED.store(true, Relaxed);
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A decoder as Bink is, on 720 × 1080 in buffers of 736 × 1088: a new frame is the one before,
    /// moved down a row, with its number in the first.
    struct Fake {
        bink: Vec<u64>,
        list: Vec<u64>,
        planes: Vec<Vec<u8>>,
        frame: u8,
    }
    const P: usize = 768;
    impl Fake {
        fn new(sets: usize) -> Self {
            let mut f = Fake { bink: vec![0; 64], list: vec![0; 64], planes: Vec::new(), frame: 60 };
            let put = |v: &mut Vec<u64>, at: usize, x: u32| unsafe { *(v.as_mut_ptr() as *mut u8).add(at).cast::<u32>() = x };
            put(&mut f.bink, 0, 720);
            put(&mut f.bink, 4, 1080);
            f.bink[LIST / 8] = f.list.as_ptr() as u64;
            for (at, x) in [(0, sets as u32), (4, 736), (8, 1088), (12, 368), (16, 544), (0x14, 0)] {
                put(&mut f.list, at, x);
            }
            for s in 0..sets {
                for k in 0..3 {
                    f.planes.push(vec![7; P * 1088]);
                    let at = 0x18 + 80 * s + 16 * k;
                    f.list[at / 8] = f.planes.last().unwrap().as_ptr() as u64;
                    put(&mut f.list, at + 8, 1);
                    put(&mut f.list, at + 12, P as u32);
                }
            }
            f
        }
        fn at(&self) -> usize {
            self.bink.as_ptr() as usize
        }
        fn decode(&mut self) {
            let (sets, last) = (self.list[0] as u32 as usize, (self.list[2] >> 32) as usize);
            let next = (last + 1) % sets;
            self.frame += 1;
            for k in 0..3 {
                let h = if k == 0 { 1088 } else { 544 };
                let from = self.list[(0x18 + 80 * last + 16 * k) / 8] as *const u8;
                let to = self.list[(0x18 + 80 * next + 16 * k) / 8] as *mut u8;
                unsafe {
                    std::ptr::copy(from, to.add(P), P * (h - 1));
                    std::ptr::write_bytes(to, self.frame, P);
                }
            }
            self.list[2] = (self.list[2] & 0xffff_ffff) | ((next as u64) << 32);
        }
        fn shown(&self, k: usize) -> &[u8] {
            &self.planes[(self.list[2] >> 32) as usize * 3 + k]
        }
    }

    #[test]
    fn covers_never_reach_the_decoder() {
        let word: Place = [6554, 6554, 13107, 13107];
        for sets in [2, 3] {
            let (mut own, mut ours) = (Fake::new(sets), Fake::new(sets));
            let pointers = ours.list.clone();
            for i in 0..60 {
                own.decode();
                before(ours.at());
                ours.decode();
                after(ours.at());
                assert_eq!(ours.list[3..], pointers[3..], "the list is the game's own again");
                assert!((0..3).all(|k| own.shown(k) == ours.shown(k)), "frame {i} of {sets} sets");
                let places: &[Place] = match i % 20 {
                    0..=6 => &[word],
                    7..=9 => &[word, [0, 60000, 65535, 65535]],
                    10..=12 => &[WHOLE],
                    _ => &[],
                };
                assert!(cover(ours.at(), places) && cover(ours.at(), places));
                let y = ours.shown(0);
                let grey = |x: usize, r: usize| y[r * P + x] == 48;
                match i % 20 {
                    0..=9 => {
                        // Of the picture (720 × 1080), not of the padded buffer.
                        assert!(grey(72, 108) && grey(143, 215) && !grey(71, 108) && !grey(72, 107));
                        assert!(!grey(146, 150) && !grey(100, 218));
                    }
                    10..=12 => assert!((0..1088).all(|r| y[r * P..r * P + 736].iter().all(|&v| v == 48))),
                    _ => assert_eq!(y, own.shown(0)),
                }
                if i == 5 {
                    // Settings changed on a standing frame: the picture is back at once.
                    assert!(cover(ours.at(), &[]) && ours.shown(0) == own.shown(0) && cover(ours.at(), &[word]));
                }
            }
            // A frame decoded past us: the paint is gone, and is put again on what is there now.
            assert!(cover(ours.at(), &[word]));
            own.decode();
            ours.decode();
            own.decode();
            ours.decode();
            let bare = ours.shown(0).to_vec();
            assert!(cover(ours.at(), &[word]) && ours.shown(0)[108 * P + 72] == 48);
            assert!(cover(ours.at(), &[]) && ours.shown(0) == bare);
            assert!(cover(ours.at(), &[WHOLE]) && ours.shown(0) != bare);
            jumped(ours.at());
            assert!(ours.shown(0) == bare, "a jump starts from the clean frame");
            drop(take(ours.at()));
            assert!(take(ours.at()).is_none());
        }
    }

    #[test]
    fn a_place_is_a_part_of_the_picture() {
        assert_eq!(part_of(&WHOLE, 960, 540), (0, 0, 960, 540));
        assert_eq!(part_of(&[32768, 0, 65535, 6554], 100, 100), (50, 0, 50, 11));
    }
}
