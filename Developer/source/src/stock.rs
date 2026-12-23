//! The game's whole wardrobe as a stock to choose from. The game knows a garment while a wardrobe
//! that has it is loaded; it keeps one record for each, with a count of who needs it. Each
//! wardrobe is therefore loaded once, by the game's own request, the garments that may be given
//! get one more need in that count, by the game's own routine, and the wardrobe is given back.
//! From then on the game knows all of them wherever the player is: a replacement is chosen where
//! the game puts the outfit together, among everything there is, and nothing is waited for. The
//! models themselves are never loaded ahead: the game loads those the character ends up with.
//!
//! donors.bin, outfits.bin: Catalog\tools\context\donors.py; fill.bin: fill.py there.
use super::catalog::{self, Garment};
use super::*;
use std::collections::{HashSet, VecDeque};
use std::sync::atomic::{AtomicBool, AtomicU64};
use std::sync::Mutex;
use std::time::Duration;

static DONORS: &[u8] = include_bytes!("donors.bin");
/// The order in which the wardrobes are loaded: first the few that have an allowed garment of every
/// level, setting and sort for whatever is blocked, then whichever has the most new ones.
static ORDER: &[u8] = include_bytes!("fill.bin");
#[cfg(test)]
static OUTFITS: &[u8] = include_bytes!("outfits.bin");

struct Tables {
    wardrobes: usize,
    types: usize,
    items: usize,
    entries: usize,
    count: usize,
}
static T: LazyLock<Tables> = LazyLock::new(|| {
    let n = |i: usize| word(DONORS, i * 4) as usize;
    let types = 16 + n(0) * 20;
    let items = types + n(3) * 4;
    Tables { wardrobes: 16, types, items, entries: items + (n(1) + 1) * 8, count: n(1) }
});

/// A preset of a wardrobe, the most covered one: its request brings all the wardrobe's garments.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub(super) struct Preset {
    pub key: u64,
    pub filing: u32,
    pub id: u32,
    pub set: u32,
}
fn wardrobe(i: u16) -> Preset {
    let at = T.wardrobes + usize::from(i) * 20;
    Preset {
        key: u64::from_le_bytes(DONORS[at..at + 8].try_into().unwrap()),
        filing: word(DONORS, at + 8),
        id: word(DONORS, at + 12),
        set: word(DONORS, at + 16),
    }
}
/// First row whose key is not below `key`, in rows of (key u32, start u32).
fn find(rows: &[u8], n: usize, key: u32) -> Option<(usize, usize)> {
    let (mut lo, mut hi) = (0, n);
    while lo < hi {
        let mid = (lo + hi) / 2;
        if word(rows, mid * 8) < key { lo = mid + 1 } else { hi = mid }
    }
    (lo < n && word(rows, lo * 8) == key).then(|| (word(rows, lo * 8 + 4) as usize, word(rows, lo * 8 + 12) as usize))
}
/// (outfit it belongs to, wardrobe, type) for each wardrobe a garment can come from.
fn sources(item: u32) -> impl Iterator<Item = (u32, u16, u32)> {
    let (a, b) = find(&DONORS[T.items..], T.count, item).unwrap_or((0, 0));
    (a..b).map(|i| {
        let r = &DONORS[T.entries + i * 8..][..8];
        let short = |k: usize| u16::from_le_bytes([r[k], r[k + 1]]);
        (word(r, 0), short(4), word(DONORS, T.types + usize::from(short(6)) * 4))
    })
}
/// The garment as the game's resolver takes it: (item, type, owner outfit).
pub(super) fn piece(item: u32) -> Option<(u32, u32, u32)> {
    sources(item).next().map(|(set, _, ty)| (item, ty, set))
}

/// Everything that can be fetched for a sex.
pub(super) struct Shelf {
    pub garment: Garment,
    pub ty: u32,
    pub owner: u32,
    /// Its place among the items of donors.bin.
    #[cfg_attr(test, allow(dead_code))]
    at: usize,
}
impl Shelf {
    pub fn ready(&self) -> bool {
        #[cfg(test)]
        return ready(self.garment.item);
        #[cfg(not(test))]
        have(self.at)
    }
}
static SHELVES: LazyLock<[Vec<Shelf>; 2]> = LazyLock::new(|| {
    [1u8, 2].map(|sex| {
        (0..T.count)
            .filter_map(|i| {
                let item = word(DONORS, T.items + i * 8);
                let (_, ty, owner) = piece(item)?;
                let garment = catalog::worn(item, ty)?;
                let good = garment.measured_for(sex) && garment.flags & (catalog::SHEER | catalog::PROXY) == 0;
                good.then_some(Shelf { garment, ty, owner, at: i })
            })
            .collect()
    })
});
#[cfg(test)]
pub(super) fn shelf_for_tests(sex: u8) -> &'static [Shelf] {
    &SHELVES[usize::from(sex) - 1]
}
pub(super) fn shelf(sex: u8) -> &'static [Shelf] {
    SHELVES.get(usize::from(sex).wrapping_sub(1)).map_or(&[], |v| v)
}
/// The garments of an outfit. None: not a known one, or a child's.
#[cfg(test)]
pub(super) fn outfit(set: u32) -> Option<Vec<Garment>> {
    let n = word(OUTFITS, 0) as usize;
    let (a, b) = find(&OUTFITS[4..], n, set)?;
    let rows = 4 + (n + 1) * 8;
    Some((a..b).filter_map(|i| catalog::piece(usize::from(u16::from_le_bytes([OUTFITS[rows + i * 2], OUTFITS[rows + i * 2 + 1]])))).collect())
}

#[cfg(test)]
pub(super) fn sets() -> impl Iterator<Item = u32> {
    (0..word(OUTFITS, 0) as usize).map(|i| word(OUTFITS, 4 + i * 8))
}

// ------------------------------------------------------------------ what the game knows
#[cfg(test)]
thread_local! {
    /// Tests: which garments the game knows. None: all of them.
    pub(super) static TEST: std::cell::Cell<Option<fn(u32) -> bool>> = const { std::cell::Cell::new(None) };
}
/// The game's own look-up of a garment record: `fn(library, item) -> record or null`.
const RECORD: usize = 0x0006_5fb0;
/// `fn(library, record)`: one more need for a garment the library has (else a copy goes in).
const KEEP: usize = 0x03e4_a090;
/// `fn(library, n)`: room for n more records.
const ROOM: usize = 0x0026_a9e0;
/// `fn(ticket)`: gives a request back, as the game's own code does wherever it ends one.
const RELEASE: usize = 0x052d_56f0;
/// The game's lock, `fn(lock)`: the thread that has it may take it again.
const LOCK: usize = 0x0000_4b40;
const UNLOCK: usize = 0x04d9_dab0;
/// How they begin: the look-up, which the mod cannot do without, and the rest.
pub(super) const RECORD_CODE: (usize, &[u8]) = (RECORD, &[0x0f, 0xb6, 0xc1, 0x48, 0x8d, 0x0c, 0x40, 0xc1, 0xe1, 0x04]);
pub(super) const CODE: [(usize, &[u8]); 6] = [
    (super::super::REQUEST, &super::super::REQUEST_CODE),
    (KEEP, &[0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x55, 0x53, 0x48, 0x83, 0xec, 0x68]),
    (ROOM, &[0x56, 0x53, 0x48, 0x83, 0xec, 0x28, 0x89, 0xcb, 0x48, 0x8d, 0x0d]),
    (RELEASE, &[0x56, 0x48, 0x83, 0xec, 0x20, 0x0f, 0xb7, 0x01, 0xa9, 0xff, 0x3f, 0x00, 0x00]),
    (LOCK, &[0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x55, 0x53, 0x48, 0x83, 0xec, 0x28, 0x8b, 0x69, 0x1c]),
    (UNLOCK, &[0x48, 0x8b, 0x01, 0xff, 0x49, 0x10, 0x75, 0x2a]),
];
/// The locks of the garment library and of the outfits being put together.
const LIBRARY_LOCK: usize = 0x098d_4618;
const OUTFITS_LOCK: usize = 0x0789_5a98;
/// The libraries: at 8 how many records there is room for, at 12 how many there are.
const LIBRARIES: usize = 0x0ab5_66c0;
/// Not 0 while the loading screen is up.
const LOADING: usize = 0x0745_3ed0;
struct Held(usize);
impl Held {
    fn take(lock: usize) -> Held {
        let at = super::super::at(lock);
        // SAFETY: the game's own lock around its own table; its code was compared at start.
        let f: unsafe extern "C" fn(usize) = unsafe { std::mem::transmute(super::super::at(LOCK)) };
        unsafe { f(at) };
        Held(at)
    }
}
impl Drop for Held {
    fn drop(&mut self) {
        // SAFETY: taken in `take` by this thread.
        let f: unsafe extern "C" fn(usize) = unsafe { std::mem::transmute(super::super::at(UNLOCK)) };
        unsafe { f(self.0) };
    }
}
static ON: AtomicBool = AtomicBool::new(false);
thread_local! {
    static LIBRARY: std::cell::Cell<u32> = const { std::cell::Cell::new(0) };
}
/// The garment library of the outfit being decided on this thread: 0 for a wardrobe's looks.
pub(super) fn library(number: u32) {
    LIBRARY.set(number);
}
fn record(library: u32, item: u32) -> usize {
    // SAFETY: a read-only look-up in the game's table. Called where the game's own resolver makes
    // the same call, or with the library's lock. Its code was compared at start.
    let find: unsafe extern "C" fn(u32, u32) -> usize = unsafe { std::mem::transmute(super::super::at(RECORD)) };
    unsafe { find(library, item) }
}
/// Garments of donors.bin the mod keeps known, a bit each.
static HAVE: LazyLock<Vec<AtomicU64>> = LazyLock::new(|| (0..T.count.div_ceil(64)).map(|_| AtomicU64::new(0)).collect());
#[cfg(not(test))]
fn have(at: usize) -> bool {
    match LIBRARY.get() {
        0 if ON.load(Relaxed) => known(at),
        // Another library, or the stock could not be filled: whatever is there for others.
        n => record(n, item_at(at)) != 0,
    }
}
fn known(at: usize) -> bool {
    HAVE[at / 64].load(Relaxed) >> (at % 64) & 1 != 0
}
/// Whether the game can put this garment on somebody right now. Only where the game itself
/// looks garments up: while it builds an outfit.
pub(super) fn ready(item: u32) -> bool {
    #[cfg(test)]
    return TEST.get().is_none_or(|f| f(item));
    #[cfg(not(test))]
    return record(LIBRARY.get(), item) != 0;
}

// ------------------------------------------------------------------ requests
type Ticket = [u64; 8];
struct Asked {
    what: Preset,
    model: u32,
    look: [u8; 16],
    /// A `Ticket` from `Box::into_raw`: the game writes its request number there.
    ticket: usize,
    at: Instant,
}
static LOADS: AtomicUsize = AtomicUsize::new(0);
static REQUEST_US: AtomicUsize = AtomicUsize::new(0);
/// The model and look of a preset, when the game knows both; `story` presets too for the
/// protagonists, whose own are not offered to the street.
fn look_of(w: &Preset, story: bool) -> Option<(u32, [u8; 16])> {
    let m = lookup(w.key)?;
    if m.number == super::super::NO_MODEL
        || mem::u64(m.record.wrapping_add(0x60)) != Some(w.key)
        || mem::u32(m.record.wrapping_add(RECORD_WARDROBE)) != Some(w.filing)
    {
        return None;
    }
    let rows = entries(mem::u64(super::super::at(0x078a9640))? as usize, w.filing)?;
    rows.chunks_exact(32)
        .any(|r| word(r, 0) == w.id && word(r, 4) == w.set && word(r, 12) == 0 && (story || r[24] == 1))
        .then(|| (m.number, look(w.filing, w.id)))
}
fn look(filing: u32, id: u32) -> [u8; 16] {
    let mut b = [0u8; 16];
    b[..4].copy_from_slice(&id.to_le_bytes());
    b[4..8].copy_from_slice(&filing.to_le_bytes());
    b[8..12].copy_from_slice(&0xff01_0404u32.to_le_bytes());
    b
}
/// Requests an outfit from the game. None: the game chose another outfit instead.
fn ask(what: Preset, model: u32, look: [u8; 16]) -> Option<Asked> {
    let ticket: *mut Ticket = Box::into_raw(Box::new([0; 8]));
    let now = Instant::now();
    // The place it is for, as the game's own requests tell it: nowhere.
    let (flags, mut place) = (0u32, [0u8; 16]);
    // SAFETY: the game's own request routine, with the arguments its own code gives it; it
    // locks its table itself and returns at once. The ticket outlives the request (see
    // `release`). No lock of the game's or ours is held.
    unsafe { super::super::request_files()(ticket.cast(), &model, look.as_ptr(), &flags, 1, 1, 1, place.as_mut_ptr()) };
    LOADS.fetch_add(1, Relaxed);
    REQUEST_US.fetch_max(now.elapsed().as_micros() as usize, Relaxed);
    let asked = Asked { what, model, look, ticket: ticket as usize, at: now };
    if row(asked.ticket).is_some_and(|r| r[4..14] == look[..10]) {
        return Some(asked);
    }
    release(asked);
    None
}
/// Gives a ticket back. When the game has meanwhile dropped or reused the request (another
/// save was loaded), there is nothing to give back.
fn release(h: Asked) {
    let ticket = h.ticket as *mut Ticket;
    if !still_ours(&h) {
        // SAFETY: made by `Box::into_raw` in `ask`; the game no longer has the request.
        drop(unsafe { Box::from_raw(ticket) });
        return;
    }
    // SAFETY: the game's own routine for ending a request, with the ticket it filled, on the
    // thread that made the request; the request is still the one made for it.
    let end: unsafe extern "C" fn(*mut u8) = unsafe { std::mem::transmute(super::super::at(RELEASE)) };
    unsafe {
        end(ticket.cast());
        drop(Box::from_raw(ticket));
    }
}
/// The game's table of requests, by number: 16-wide buckets of a control byte and a 24-byte row
/// (number u16, look 12 bytes at 4, model u32 at 16).
const REQUESTS: usize = 0x0750_ced0;
fn still_ours(h: &Asked) -> bool {
    row(h.ticket).is_some_and(|r| word(&r, 16) & 0x3f_ffff == h.model & 0x3f_ffff && word(&r, 8) == h.what.filing)
}
fn row(ticket: usize) -> Option<[u8; 24]> {
    // SAFETY: a ticket lives until `release`.
    let number = unsafe { (ticket as *const u16).read() } & 0x3fff;
    let table = super::super::at(REQUESTS);
    let buckets = mem::u32(table).filter(|n| number != 0 && n.is_power_of_two() && *n <= 1 << 16)?;
    let mut z = u32::from(number).wrapping_mul(0x85eb_ca6b);
    z = (z ^ z >> 13).wrapping_mul(0xc2b2_ae35);
    let first = (z ^ z >> 16) >> 7;
    for k in 0..buckets.min(64) {
        let mut b = [0u8; 0x190];
        if !mem::bytes(table + 0x10 + ((first.wrapping_add(k) & (buckets - 1)) as usize) * 0x190, &mut b) {
            return None;
        }
        for (i, row) in b[16..].chunks_exact(24).enumerate() {
            if b[i] & 0x80 == 0 && u16::from_le_bytes([row[0], row[1]]) == number {
                return row.try_into().ok();
            }
        }
        if b[..16].contains(&0x80) {
            return None;
        }
    }
    None
}
/// Outfits the redraw after a changed filter asked for (refresh.rs): given back once the
/// character has had time to put them on, which needs them by itself from then on.
static LOOKS: Mutex<Vec<Asked>> = Mutex::new(Vec::new());
const LOOK_TIME: Duration = Duration::from_secs(45);
/// On the game's tick only. False: the game chose another outfit instead.
pub(super) fn request(what: Preset, model: u32, look: [u8; 16]) -> bool {
    let Some(asked) = ask(what, model, look) else { return false };
    if let Ok(mut l) = LOOKS.lock() {
        l.push(asked);
    }
    true
}

// ------------------------------------------------------------------ the stock is filled, once
/// Wardrobes on their way at once: the game takes one a frame in play, its own among them, and
/// all of them at once behind the loading screen.
const AT_ONCE: usize = 4;
const AT_ONCE_LOADING: usize = 32;
/// The first of `ORDER`: with these there is something fitting for everybody.
const BASIC: usize = 73;
/// One that has not come by then never will.
const LOST: Duration = Duration::from_secs(60);
/// Only on the game's tick; the rest reads what is on its way in `COMING`.
#[derive(Default)]
struct Fill {
    since: Option<Instant>,
    /// The next one in `ORDER`; past its end the protagonists' own.
    next: usize,
    coming: Vec<(usize, Asked)>,
    /// Those the game did not know or dropped, for another go when all others are in.
    later: Vec<usize>,
    again: Vec<usize>,
    goes: usize,
    room: bool,
    check: usize,
}
static FILL: LazyLock<Mutex<Fill>> = LazyLock::new(Default::default);
/// (filing, id) of what is on its way. Never held while a routine of the game runs: builds on
/// other threads look here with the game's locks.
static COMING: Mutex<Vec<(u32, u32)>> = Mutex::new(Vec::new());
static KNOWN: AtomicUsize = AtomicUsize::new(0);
static ENOUGH: AtomicBool = AtomicBool::new(false);
static FAILED: AtomicUsize = AtomicUsize::new(0);
static FILLED_MS: AtomicUsize = AtomicUsize::new(0);
/// Whether there is anything to give back.
static BUSY: AtomicBool = AtomicBool::new(false);
/// What each wardrobe has: places among the items of donors.bin.
static BRINGS: LazyLock<Vec<Vec<u16>>> = LazyLock::new(|| {
    let mut out = vec![Vec::new(); wardrobes()];
    for i in 0..T.count {
        for (_, w, _) in sources(item_at(i)) {
            out[usize::from(w)].push(i as u16);
        }
    }
    out
});
fn wardrobes() -> usize {
    word(DONORS, 0) as usize
}
pub(super) fn item_at(i: usize) -> u32 {
    word(DONORS, T.items + i * 8)
}
/// One more need for the garment and for all it is made from. With the library's lock.
fn keep(item: u32) -> bool {
    let mut next = item;
    for k in 0..8 {
        let rec = if next == 0 { 0 } else { record(0, next) };
        if rec == 0 {
            return k > 0;
        }
        next = mem::u32(rec + 4).unwrap_or(0);
        // SAFETY: the game's own routine with its own record, found under the same lock: it
        // only counts one more need.
        let f: unsafe extern "C" fn(u32, usize) = unsafe { std::mem::transmute(super::super::at(KEEP)) };
        unsafe { f(0, rec) };
    }
    true
}
/// Keeps what the game has of these right now. True: nothing is missing.
fn keep_all(items: &[u16]) -> bool {
    let mut all = true;
    let mut lock = None;
    for &i in items {
        let i = usize::from(i);
        if known(i) {
            continue;
        }
        lock.get_or_insert_with(|| Held::take(LIBRARY_LOCK));
        if keep(item_at(i)) {
            HAVE[i / 64].fetch_or(1 << (i % 64), Relaxed);
            KNOWN.fetch_add(1, Relaxed);
        } else {
            all = false;
        }
    }
    all
}
/// Where the outfit of a request stands: 5 its garments are in, 7 it failed.
fn state(look: &[u8; 16]) -> u8 {
    let find: super::super::OutfitRecordOf = unsafe { std::mem::transmute(super::super::at(super::super::OUTFIT_RECORD_OF)) };
    let rec = unsafe { find(look.as_ptr()) } as usize;
    if rec < 0x10000 { 0 } else { mem::u8(rec + 0x3b).unwrap_or(0) }
}
impl Fill {
    /// Room for everything in one step, while little is there: the game itself would grow its
    /// table a little with every wardrobe, copying all of it each time.
    fn make_room(&mut self) {
        let Some(table) = mem::u64(super::super::at(LIBRARIES)).filter(|&p| p >= 0x10000) else { return };
        let (Some(room), Some(used)) = (mem::u32(table as usize + 8), mem::u32(table as usize + 12)) else { return };
        if room == 0 {
            return;
        }
        self.room = true;
        if room < ROOM_FOR {
            let _outfits = Held::take(OUTFITS_LOCK);
            // SAFETY: the game's own routine, called the way and under the lock it calls it
            // itself before a wardrobe's garments go in.
            let f: unsafe extern "C" fn(u32, usize) = unsafe { std::mem::transmute(super::super::at(ROOM)) };
            unsafe { f(0, ROOM_FOR.saturating_sub(used) as usize) };
        }
    }
    fn what(&self, i: usize) -> Option<(Preset, bool)> {
        match ORDER.get(i * 2..i * 2 + 2) {
            Some(w) => Some((wardrobe(u16::from_le_bytes([w[0], w[1]])), false)),
            None => own::own_wardrobe(i - ORDER.len() / 2).map(|p| (p, true)),
        }
    }
    /// What a wardrobe has came: true when nothing of it is missing.
    fn take(&self, i: usize) -> bool {
        match ORDER.get(i * 2..i * 2 + 2) {
            Some(w) => keep_all(&BRINGS[usize::from(u16::from_le_bytes([w[0], w[1]]))]),
            None => false,
        }
    }
    fn step(&mut self) {
        let since = *self.since.get_or_insert_with(Instant::now);
        if !self.room {
            self.make_room();
        }
        // Those that came, a few in one step.
        for _ in 0..4 {
            let Some(k) = self.coming.iter().position(|(_, c)| state(&c.look) >= 5 || c.at.elapsed() > LOST || !still_ours(c)) else { break };
            let (i, c) = self.coming.swap_remove(k);
            if matches!(state(&c.look), 5 | 6) {
                if !self.take(i) {
                    let _lock = Held::take(LIBRARY_LOCK);
                    own::own_items(c.what.filing).for_each(|x| {
                        keep(x);
                    });
                }
            } else {
                FAILED.fetch_add(1, Relaxed);
                self.later.push(i);
            }
            if let Ok(mut l) = COMING.lock() {
                l.retain(|x| *x != (c.what.filing, c.what.id));
            }
            release(c);
        }
        let end = ORDER.len() / 2 + 2;
        let most = if mem::u32(super::super::at(LOADING)).is_some_and(|x| x != 0) { AT_ONCE_LOADING } else { AT_ONCE };
        for _ in 0..32 {
            if self.coming.len() >= most {
                break;
            }
            let i = match self.again.pop() {
                Some(i) => i,
                None if self.next < end => {
                    self.next += 1;
                    self.next - 1
                }
                None if !self.later.is_empty() && self.goes < 3 && self.coming.is_empty() => {
                    self.goes += 1;
                    self.again = std::mem::take(&mut self.later);
                    continue;
                }
                None => break,
            };
            // The street's own clothes brought all of it already.
            if !self.take(i) && !self.start(i) && LOADS.load(Relaxed) == 0 {
                // The game has not read its lists of people yet.
                (self.next, _) = (i, self.later.pop());
                break;
            }
        }
        let basic = |c: &[(usize, Asked)]| !c.iter().any(|c| c.0 < BASIC);
        if !ENOUGH.load(Relaxed) && self.next >= BASIC && basic(&self.coming) {
            ENOUGH.store(true, Relaxed);
        }
        if self.next >= end && self.coming.is_empty() && self.again.is_empty() && FILLED_MS.load(Relaxed) == 0 {
            let ms = since.elapsed().as_millis() as usize;
            FILLED_MS.store(ms.max(1), Relaxed);
            crate::log(&format!("Clothing: {} of {} garments at hand after {:.1} s", KNOWN.load(Relaxed), T.count, ms as f32 / 1000.0));
        }
        self.look_after();
    }
    /// False: the game does not know that wardrobe (yet).
    fn start(&mut self, i: usize) -> bool {
        let Some((what, story)) = self.what(i) else { return true };
        let Some((model, look)) = look_of(&what, story) else {
            self.later.push(i);
            return false;
        };
        if let Ok(mut l) = COMING.lock() {
            l.push((what.filing, what.id));
        }
        match ask(what, model, look) {
            Some(a) => self.coming.push((i, a)),
            None => {
                FAILED.fetch_add(1, Relaxed);
                if let Ok(mut l) = COMING.lock() {
                    l.pop();
                }
            }
        }
        true
    }
    /// A few a frame: a garment the game no longer knows (it cleared its library) is missing
    /// again, and all is gone through once more.
    fn look_after(&mut self) {
        let gone = {
            let _lock = Held::take(LIBRARY_LOCK);
            (0..8).any(|_| {
                let i = self.check % T.count;
                self.check = i + 1;
                known(i) && record(0, item_at(i)) == 0
            })
        };
        if gone {
            HAVE.iter().for_each(|h| h.store(0, Relaxed));
            KNOWN.store(0, Relaxed);
            ENOUGH.store(false, Relaxed);
            FILLED_MS.store(0, Relaxed);
            CLEARED.fetch_add(1, Relaxed);
            (self.next, self.goes, self.room, self.since) = (0, 0, false, None);
            self.later.clear();
        }
    }
}
static CLEARED: AtomicUsize = AtomicUsize::new(0);
/// Records there is room for from the start: what the street needs and the whole stock.
const ROOM_FOR: u32 = 56_000;
/// Whether there is something fitting for everybody: characters already in the world are
/// only dressed again after a changed filter once there is.
pub(super) fn enough() -> bool {
    cfg!(test) || !ON.load(Relaxed) || ENOUGH.load(Relaxed)
}
/// Whether this outfit is one the mod itself asked for, for its wardrobe: nobody may wear it.
pub(super) fn donor(filing: u32, id: u32) -> bool {
    BUSY.load(Relaxed) && COMING.lock().is_ok_and(|l| l.contains(&(filing, id)))
}
/// On the game's update of its outfits.
pub(super) fn tick() {
    crowd::tick();
    crowd::follow();
    if !ON.load(Relaxed) || BUILDS.load(Relaxed) == 0 {
        return;
    }
    BUSY.store(true, Relaxed);
    let old = LOOKS.lock().ok().and_then(|mut l| l.iter().position(|x| x.at.elapsed() > LOOK_TIME).map(|i| l.swap_remove(i)));
    if let Some(l) = old {
        release(l);
    }
    if let Ok(mut f) = FILL.lock() {
        f.step();
    }
}
/// The filter is off: what is on its way is given back, then nothing is done any more. The
/// garments kept stay known until the game ends: somebody may wear one, and the game itself
/// only looks for those an outfit names.
pub(super) fn let_go() {
    if !BUSY.swap(false, Relaxed) {
        return;
    }
    let looks = LOOKS.lock().map(|mut l| std::mem::take(&mut *l)).unwrap_or_default();
    let coming = FILL.lock().map(|mut f| {
        // They are gone through again when the filter is back.
        (f.next, f.goes, f.since) = (0, 0, None);
        f.later.clear();
        f.again.clear();
        std::mem::take(&mut f.coming)
    });
    if let Ok(mut l) = COMING.lock() {
        l.clear();
    }
    looks.into_iter().chain(coming.unwrap_or_default().into_iter().map(|c| c.1)).for_each(release);
}
/// The wardrobe an outfit belongs to.
#[cfg(test)]
#[allow(dead_code)] // for the simulator
pub(super) fn home(set: u32) -> Option<u32> {
    static HOMES: LazyLock<HashMap<u32, u32>> = LazyLock::new(|| include_bytes!("catalog165.bin").chunks_exact(21).map(|r| (word(r, 16), word(r, 8))).collect());
    HOMES.get(&set).copied()
}
/// Every garment a wardrobe brings.
#[cfg(test)]
#[allow(dead_code)] // for the simulator
pub(super) fn brings() -> HashMap<u32, Vec<u32>> {
    let mut out: HashMap<u32, Vec<u32>> = HashMap::new();
    for i in 0..T.count {
        let item = word(DONORS, T.items + i * 8);
        for (_, w, _) in sources(item) {
            out.entry(wardrobe(w).filing).or_default().push(item);
        }
    }
    out
}
pub(super) fn reset() {
    crowd::reset();
}
pub(super) fn start() {
    LazyLock::force(&SHELVES);
    LazyLock::force(&BRINGS);
    LazyLock::force(&HAVE);
    ON.store(true, Relaxed);
}
pub(super) fn details() -> String {
    let (next, coming) = FILL.try_lock().map_or((0, 0), |f| (f.next, f.coming.len()));
    format!(
        "stock={}/{} wardrobes_looked_through={next} coming={coming} loads={} failed={} cleared={} filled_ms={} request_us_max={} crowd={}",
        KNOWN.load(Relaxed),
        T.count,
        LOADS.load(Relaxed),
        FAILED.load(Relaxed),
        CLEARED.load(Relaxed),
        FILLED_MS.load(Relaxed),
        REQUEST_US.load(Relaxed),
        crowd::size(),
    )
}

/// Maps by garment or model, looked at hundreds of times for one choice.
#[derive(Default, Clone, Copy)]
pub(crate) struct Mix(u64);
impl std::hash::Hasher for Mix {
    fn write(&mut self, bytes: &[u8]) {
        bytes.iter().for_each(|&b| self.write_u32(u32::from(b)));
    }
    fn write_u16(&mut self, n: u16) {
        self.write_u32(u32::from(n));
    }
    fn write_u32(&mut self, n: u32) {
        self.0 = (self.0.rotate_left(5) ^ u64::from(n)).wrapping_mul(0x9e37_79b9_7f4a_7c15);
    }
    fn finish(&self) -> u64 {
        self.0 ^ self.0 >> 29
    }
}
pub(crate) type Counts<K> = HashMap<K, u32, std::hash::BuildHasherDefault<Mix>>;
/// What everybody else around wears: how many wear each model, and each garment.
#[derive(Default, Clone)]
pub(crate) struct Others {
    pub models: Counts<u16>,
    pub items: Counts<u32>,
    /// How many of those close by wear each model: the ones seen together with this character.
    /// The same as `models` when it is not known where the character stands.
    pub near: Counts<u16>,
}
/// Where somebody stands, in metres.
pub(crate) type Place = [f32; 3];
/// What the characters in the world wear, so two of them side by side do not get the same
/// replacement.
pub(super) mod crowd {
    use super::*;
    struct Person {
        id: u32,
        items: Vec<u32>,
        /// The models of those.
        models: Vec<u16>,
        at: Instant,
        /// Where the one it was built for appears.
        place: Option<Place>,
    }
    /// Somebody who was dressed in an outfit, and where they are now.
    struct Wearer {
        ped: usize,
        handle: u32,
        /// The outfit: its wardrobe and number.
        look: (u32, u32),
        place: Place,
    }
    static WEARERS: Mutex<Vec<Wearer>> = Mutex::new(Vec::new());
    static NEXT: AtomicUsize = AtomicUsize::new(0);
    const MOST: usize = 512;
    /// As near as the game itself looks when it avoids the same outfit twice (0x615b980).
    const NEAR: f32 = 15.0;
    fn close(a: &Place, b: &Place) -> bool {
        a.iter().zip(b).map(|(a, b)| (a - b) * (a - b)).sum::<f32>() <= NEAR * NEAR
    }
    /// The character's handle and place: the place is kept within squares of 32 m, whose numbers
    /// stand after it. None: this is nobody any more.
    fn stands(ped: usize) -> Option<(u32, Place)> {
        let mut b = [0u8; 0x30];
        if !mem::bytes(ped.checked_add(0x70)?, &mut b) {
            return None;
        }
        let f = |i: usize| f32::from_le_bytes([b[i], b[i + 1], b[i + 2], b[i + 3]]);
        let square = |i: usize| f32::from(i16::from_le_bytes([b[i], b[i + 1]])) * 32.0;
        let place = [f(0) + square(12), f(4) + square(14), f(8)];
        let handle = word(&b, 0x2c);
        (handle & 0x3e_0000 == 0x6_0000 && place.iter().all(|v| v.is_finite())).then_some((handle, place))
    }
    /// Somebody is being dressed in this outfit.
    pub(in crate::wears) fn dressed(ped: usize, look: (u32, u32)) {
        let Some((handle, place)) = stands(ped) else { return };
        let Ok(mut w) = WEARERS.lock() else { return };
        let new = Wearer { ped, handle, look, place };
        if let Some(i) = w.iter().position(|w| w.ped == ped) {
            w[i] = new;
        } else if w.len() < MOST {
            w.push(new);
        }
    }
    /// Every frame, a few of them: where they are now. All of them within about half a second.
    pub(super) fn follow() {
        let Ok(mut w) = WEARERS.try_lock() else { return };
        for _ in 0..w.len().div_ceil(30) {
            if w.is_empty() {
                return;
            }
            let i = NEXT.fetch_add(1, Relaxed) % w.len();
            match stands(w[i].ped) {
                Some((handle, place)) if handle == w[i].handle => w[i].place = place,
                _ => {
                    w.swap_remove(i);
                }
            }
        }
    }
    /// By outfit: everyone in the same outfit shares one set of clothes in the game too.
    static PEOPLE: LazyLock<Mutex<HashMap<(u32, u32), Person>>> = LazyLock::new(Default::default);
    /// How many of them wear each model (of any colour) and garment: kept with `PEOPLE`, under its lock.
    static WEARS: LazyLock<Mutex<Others>> = LazyLock::new(Default::default);
    fn models(items: &[u32]) -> Vec<u16> {
        let mut m: Vec<u16> = items.iter().filter_map(|&i| catalog::garment(i)).map(|g| g.family).filter(|&f| f != 0).collect();
        m.sort_unstable();
        m.dedup();
        m
    }
    fn count<K: Copy + Eq + std::hash::Hash>(wears: &mut Counts<K>, these: &[K], add: bool) {
        for f in these {
            if add {
                *wears.entry(*f).or_insert(0) += 1;
            } else if let Some(n) = wears.get_mut(f) {
                *n -= 1;
                if *n == 0 {
                    wears.remove(f);
                }
            }
        }
    }
    impl Others {
        fn count(&mut self, who: &Person, add: bool) {
            count(&mut self.models, &who.models, add);
            count(&mut self.items, &who.items, add);
        }
    }
    static TURN: Mutex<VecDeque<(u32, u32)>> = Mutex::new(VecDeque::new());
    const MAX: usize = 1024;
    const SOON: Duration = Duration::from_secs(10);
    /// An outfit the game does not file under a wardrobe cannot be looked up later.
    const UNFILED: Duration = Duration::from_secs(180);
    pub(in super::super) fn note(filing: u32, set: u32, id: u32, items: Vec<u32>, place: Option<Place>) {
        let Ok(mut p) = PEOPLE.lock() else { return };
        if p.len() >= MAX && !p.contains_key(&(filing, set)) {
            return;
        }
        let models = models(&items);
        let mut w = WEARS.lock().unwrap_or_else(|e| e.into_inner());
        let who = Person { id, items, models, at: Instant::now(), place };
        w.count(&who, true);
        let old = p.insert((filing, set), who);
        if let Some(o) = &old {
            w.count(o, false);
        }
        drop(w);
        let new = old.is_none();
        drop(p);
        if let Ok(mut t) = TURN.lock().map_err(drop) {
            if new {
                t.push_back((filing, set));
            }
        }
    }
    /// How many others wear each model, and every garment (model and colour) they wear.
    pub(in super::super) fn others(filing: u32, set: u32, place: Option<Place>) -> Others {
        let Ok(p) = PEOPLE.lock() else { return Others::default() };
        let mut all = WEARS.lock().unwrap_or_else(|e| e.into_inner()).clone();
        if let Some(me) = p.get(&(filing, set)) {
            all.count(me, false);
        }
        let Some(here) = place else {
            all.near = all.models.clone();
            return all;
        };
        let around: HashSet<(u32, u32)> = WEARERS
            .lock()
            .map(|w| w.iter().filter(|w| close(&w.place, &here)).map(|w| w.look).collect())
            .unwrap_or_default();
        for (k, who) in p.iter().filter(|(k, _)| **k != (filing, set)) {
            // Just decided, and not dressed yet: where they are to appear.
            let soon = who.at.elapsed() < SOON && who.place.is_some_and(|a| close(&a, &here));
            if soon || around.contains(&(k.0, who.id)) {
                count(&mut all.near, &who.models, true);
            }
        }
        all
    }
    /// Two outfits a tick: is the outfit still in memory, that is, does somebody still wear it.
    pub(super) fn tick() {
        for _ in 0..2 {
            let Some(k) = TURN.lock().ok().and_then(|mut t| t.pop_front()) else { return };
            let filing = k.0;
            let Some((id, at)) = PEOPLE.lock().ok().and_then(|p| p.get(&k).map(|v| (v.id, v.at))) else {
                continue;
            };
            let stays = if filing == 0 {
                at.elapsed() < UNFILED
            } else {
                at.elapsed() < Duration::from_secs(10) || refresh::resident(&look(filing, id))
            };
            if stays {
                if let Ok(mut t) = TURN.lock() {
                    t.push_back(k);
                }
            } else if let Ok(mut p) = PEOPLE.lock() {
                if let Some(o) = p.remove(&k) {
                    WEARS.lock().unwrap_or_else(|e| e.into_inner()).count(&o, false);
                }
            }
        }
    }
    pub(in super::super) fn reset() {
        if let (Ok(mut p), Ok(mut t)) = (PEOPLE.lock(), TURN.lock()) {
            p.clear();
            t.clear();
            WEARERS.lock().unwrap_or_else(|e| e.into_inner()).clear();
            *WEARS.lock().unwrap_or_else(|e| e.into_inner()) = Others::default();
        }
    }
    pub(in super::super) fn size() -> usize {
        PEOPLE.try_lock().map_or(0, |p| p.len())
    }
}

/// Tests that count who wears or was given what: one at a time, the counters are one for all.
#[cfg(test)]
pub(crate) fn alone() -> std::sync::MutexGuard<'static, ()> {
    static ONE: std::sync::Mutex<()> = std::sync::Mutex::new(());
    let one = ONE.lock().unwrap_or_else(|e| e.into_inner());
    // What the tests before this one gave is forgotten: it would steer the choices.
    super::ladder::reset();
    crowd::reset();
    one
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn every_garment_on_the_shelves_has_a_wardrobe() {
        TEST.set(Some(|_| true));
        for sex in [1u8, 2] {
            assert!(shelf(sex).len() > 3000, "{}", shelf(sex).len());
            for s in shelf(sex) {
                let (item, _, set) = piece(s.garment.item).unwrap();
                assert!(item == s.garment.item && set == s.owner && set != 0);
                for (owner, w, _) in sources(item) {
                    let p = wardrobe(w);
                    assert!(p.filing != 0 && p.id != 0 && p.set != 0 && owner != 0);
                    assert!(KINDS.contains_key(&p.key), "{:016x}", p.key);
                    assert!(own::player_of(p.filing, &[]).is_none(), "a protagonist's wardrobe");
                }
            }
        }
        TEST.set(None);
        assert!(piece(1).is_none() && outfit(1).is_none());
    }
    #[test]
    fn known_outfits_list_their_garments() {
        let n = word(OUTFITS, 0) as usize;
        assert!(n > 30000);
        for i in (0..n).step_by(97) {
            let set = word(OUTFITS, 4 + i * 8);
            let g = outfit(set).unwrap();
            assert!(!g.is_empty() && g.iter().any(|g| (1..=17).contains(&g.slot)), "{set:08x}");
            assert!(!g.iter().any(|g| catalog::for_child(g.item)));
        }
    }
    #[test]
    fn a_neighbour_is_somebody_else() {
        let _alone = alone();
        crowd::reset();
        // Two colours of one model count once; the model is somebody else's for anyone but its wearer.
        let item = |i: usize| u32::from_le_bytes(include_bytes!("garments.bin")[i * 32..i * 32 + 4].try_into().unwrap());
        let g = (0..catalog::count()).rev().filter_map(|i| catalog::garment(item(i))).find(|g| g.family != 0).unwrap();
        let twin = (0..catalog::count()).filter_map(|i| catalog::garment(item(i))).find(|x| x.family == g.family && x.item != g.item).unwrap();
        crowd::note(0, 0xfeed, 1, vec![g.item, twin.item], Some([100.0, 0.0, 5.0]));
        assert_eq!(crowd::others(0, 0xbeef, None).models.get(&g.family), Some(&1));
        assert!(crowd::others(0, 0xbeef, None).items.contains_key(&twin.item));
        assert_eq!(crowd::others(0, 0xfeed, None).models.get(&g.family), None);
        // Who stands near is counted apart; of an unknown place, everybody counts.
        assert_eq!(crowd::others(0, 0xbeef, Some([110.0, 0.0, 5.0])).near.get(&g.family), Some(&1));
        assert_eq!(crowd::others(0, 0xbeef, Some([120.0, 0.0, 5.0])).near.get(&g.family), None);
        assert_eq!(crowd::others(0, 0xbeef, None).near.get(&g.family), Some(&1));
        crowd::note(0, 0xbeef, 2, vec![g.item], None);
        assert_eq!(crowd::others(0, 0xfeed, None).models.get(&g.family), Some(&1));
        assert_eq!(crowd::others(0, 0xd00d, None).models.get(&g.family), Some(&2));
    }
}
