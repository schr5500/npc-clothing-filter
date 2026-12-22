//! The game chooses who wears which of a model's ready outfits (0x3b59010): it gives each a score
//! and takes the first of the sorted list that passes its own checks. Here, one instruction before
//! it sorts, an outfit that shows nothing blocked is put ahead when the game's first choice shows
//! something blocked, as long as nobody wears it and it suits the same occasion. So the person
//! wears a whole outfit made for them, and nothing is replaced. In every other case nothing is
//! written: the choice stays the game's, and tailor.rs replaces the one garment.
//!
//! Only scores on the caller's own stack change. Nothing is remembered, no outfit is taken out of
//! any list, and with the filter off the next choice is untouched.
use super::*;
use crate::hook::{self, Patch};

const SORT_CALL: usize = 0x03b5_a43e;
const SORT: usize = 0x03b5_ae30;

/// shown.bin: what every outfit shows once the game has finished it, by the garment judge
/// (Catalog\tools\allsets). Rows sorted by outfit: set u32 | filter bits u32, with in the high
/// byte the occasion (low 4 bits), 0x40 a child's or a whole body's (never touched), 0x80 not sure.
static SHOWN: &[u8] = include_bytes!("shown.bin");
const BITS: u32 = 0xff_ffff;
const SKIP: u32 = 0x4000_0000;
const UNSURE: u32 = 0x8000_0000;
/// What the outfit shows, its occasion and marks; None: an outfit the mod does not know.
fn shown(set: u32) -> Option<u32> {
    let (mut lo, mut hi) = (0, SHOWN.len() / 8);
    while lo < hi {
        let mid = (lo + hi) / 2;
        match word(SHOWN, mid * 8).cmp(&set) {
            std::cmp::Ordering::Equal => return Some(word(SHOWN, mid * 8 + 4)),
            std::cmp::Ordering::Less => lo = mid + 1,
            std::cmp::Ordering::Greater => hi = mid,
        }
    }
    None
}
/// By wardrobe and the outfit's number in it. Where the tables name two outfits, neither is known.
static OUTFITS: LazyLock<HashMap<(u32, u32), u32>> = LazyLock::new(|| {
    let mut out: HashMap<(u32, u32), u32> = HashMap::new();
    for r in include_bytes!("initial.bin").chunks_exact(21).chain(include_bytes!("catalog165.bin").chunks_exact(21)) {
        let (filing, id) = (word(r, 8), word(r, 12));
        let Some(s) = shown(word(r, 16)).filter(|_| filing != 0 && id != 0) else { continue };
        out.entry((filing, id)).and_modify(|old| *old = if *old == s { s } else { UNSURE }).or_insert(s);
    }
    out
});

static CALLS: AtomicUsize = AtomicUsize::new(0);
/// The game's own first choice shows nothing blocked, or the mod does not know it.
static FINE: AtomicUsize = AtomicUsize::new(0);
static LIFTED: AtomicUsize = AtomicUsize::new(0);
/// Nothing allowed among the outfits; allowed ones, but worn, or of another occasion.
static NONE: AtomicUsize = AtomicUsize::new(0);
static BUSY: AtomicUsize = AtomicUsize::new(0);
static OTHER: AtomicUsize = AtomicUsize::new(0);
pub(super) fn details() -> String {
    let n = |c: &AtomicUsize| c.load(Relaxed);
    format!(
        "choices={} fine={} put_ahead={} no_allowed_outfit={} allowed_but_worn={} allowed_for_another_occasion={}",
        n(&CALLS), n(&FINE), n(&LIFTED), n(&NONE), n(&BUSY), n(&OTHER)
    )
}

/// One of the outfits to choose from.
#[derive(Clone, Copy, Debug, PartialEq)]
struct Row {
    score: f32,
    /// What it shows and its occasion; None: not known.
    shown: Option<u32>,
    /// Nobody wears it, nobody is about to, and the game itself has nothing against it.
    free: bool,
    /// How many of the tags the caller wishes for it has.
    tags: u8,
}
#[derive(Clone, Copy, Debug, PartialEq)]
enum Verdict {
    Fine,
    None,
    Busy,
    Other,
    /// Added to the score of every row it names.
    Lift(f32),
}
/// Whether something is put ahead, and by how much; `up`: which.
fn decide(rows: &[Row], blocked: u32, up: &mut [bool]) -> Verdict {
    let Some(first) = rows.iter().copied().reduce(|a, b| if b.score > a.score { b } else { a }) else { return Verdict::Fine };
    let Some(top) = first.shown.filter(|s| s & (UNSURE | SKIP) == 0 && s & blocked != 0) else { return Verdict::Fine };
    let allowed = |r: &Row| r.shown.is_some_and(|s| s & (UNSURE | SKIP) == 0 && s & blocked == 0);
    let suits = |r: &Row| r.tags >= first.tags && r.shown.is_some_and(|s| (s ^ top) >> 24 & 15 == 0);
    if !rows.iter().any(allowed) {
        return Verdict::None;
    }
    if !rows.iter().any(|r| allowed(r) && r.free) {
        return Verdict::Busy;
    }
    let mut low = f32::MAX;
    for (r, up) in rows.iter().zip(up.iter_mut()) {
        *up = allowed(r) && r.free && suits(r);
        if *up {
            low = low.min(r.score);
        }
    }
    if low == f32::MAX {
        return Verdict::Other;
    }
    // All of them by the same amount: among themselves the order stays the game's.
    Verdict::Lift(first.score - low + 0.01)
}

const MOST: usize = 256;
/// The rows: 16 bytes each, id +0, score +8. The table of what the game counted for each stands
/// right after them: blocks of 16 at +0x10, 0x150 bytes, 16 marks and then nodes of 20 bytes
/// (id +0, people wearing it +0xa, tags +0x10, asked for already +0x11, to be avoided +0x13).
const BLOCK: usize = 0x150;
const NODE: usize = 0x14;

unsafe extern "C" fn sorting(r: *mut Regs) {
    // SAFETY: the thunk's own copy of the registers.
    let (first, end, n) = unsafe { ((*r).rcx as usize, (*r).rdx as usize, (*r).r8 as usize) };
    let mask = settings::rules();
    if mask == 0 || settings::restore() || !(2..=MOST).contains(&n) || end.wrapping_sub(first) != n * 16 {
        return;
    }
    // SAFETY: the caller's own frame (0x3b59010): the rows, the table after them, and three of its
    // variables, in place whenever this call is made.
    let (blocks, record, key) = unsafe {
        ((end as *const u32).read_unaligned() as usize, ((end + 0x1560) as *const usize).read_unaligned(), ((end + 0x1590) as *const u64).read_unaligned())
    };
    let Some(&kind) = KINDS.get(&key) else { return };
    if blocks == 0 || !blocks.is_power_of_two() || blocks * 16 > 4 * MOST || !enabled(kind) || record % 8 != 0 {
        return;
    }
    if record.checked_add(0x60).and_then(mem::u64) != Some(key) {
        return;
    }
    let Some(filing) = record.checked_add(RECORD_WARDROBE).and_then(mem::u32) else { return };
    CALLS.fetch_add(1, Relaxed);
    let mut rows = [Row { score: 0.0, shown: None, free: false, tags: 0 }; MOST];
    let mut ids = [0u32; MOST];
    for (i, (row, id)) in rows[..n].iter_mut().zip(&mut ids).enumerate() {
        // SAFETY: within the rows, whose number and length agree.
        let (at, score) = unsafe { (((first + i * 16) as *const u32).read_unaligned(), ((first + i * 16 + 8) as *const f32).read_unaligned()) };
        *id = at;
        row.score = score;
        row.shown = OUTFITS.get(&(filing, at)).copied();
    }
    for b in 0..blocks {
        let block = end + 0x10 + b * BLOCK;
        // SAFETY: the table's blocks, as many as it says.
        let marks = unsafe { (block as *const [u8; 16]).read_unaligned() };
        for (k, _) in marks.iter().enumerate().filter(|m| *m.1 < 0x80) {
            let x = unsafe { ((block + 16 + k * NODE) as *const [u8; NODE]).read_unaligned() };
            if let Some(i) = ids[..n].iter().position(|&i| i == word(&x, 0)) {
                rows[i].tags = x[0x10];
                rows[i].free = x[0xa] == 0 && x[0xb] == 0 && x[0x11] == 0 && x[0x13] == 0;
            }
        }
    }
    let mut up = [false; MOST];
    let blocked = (mask & sex_mask(kind)) as u32 & BITS;
    let verdict = decide(&rows[..n], blocked, &mut up[..n]);
    match verdict {
        Verdict::Fine => &FINE,
        Verdict::None => &NONE,
        Verdict::Busy => &BUSY,
        Verdict::Other => &OTHER,
        Verdict::Lift(_) => &LIFTED,
    }
    .fetch_add(1, Relaxed);
    if verdict != Verdict::Fine {
        let top = (0..n).max_by(|&a, &b| rows[a].score.total_cmp(&rows[b].score)).unwrap_or(0);
        ladder::event(filing, ids[top], 0xffff_0003 ^ blocked, || {
            let lifted: Vec<String> = (0..n).filter(|&i| up[i]).take(12).map(|i| format!("{:08x}", ids[i])).collect();
            format!("CHOICE wardrobe={filing:08x} of {n}: first {:08x} shows {:x}, {verdict:?} [{}]", ids[top], rows[top].shown.unwrap_or(0) & blocked, lifted.join(" "))
        });
    }
    if let Verdict::Lift(by) = verdict {
        for i in (0..n).filter(|&i| up[i]) {
            // SAFETY: that row's own score.
            unsafe { ((first + i * 16 + 8) as *mut f32).write_unaligned(rows[i].score + by) };
        }
    }
}

/// None, with a line in the log, when another mod holds the place: then only replacing is left.
pub(super) fn install(base: usize) -> Option<Patch> {
    LazyLock::force(&OUTFITS);
    hook::redirect_call(base + SORT_CALL, base + SORT, sorting, false, "choice of outfits")
        .map_err(|e| crate::log(&format!("Clothing: the game's own allowed outfits are not put ahead, garments are still replaced. {e}")))
        .ok()
}

#[cfg(test)]
mod tests {
    use super::*;
    fn row(score: f32, shown: Option<u32>, free: bool, tags: u8) -> Row {
        Row { score, shown, free, tags }
    }
    const STREET: u32 = 2 << 24;
    const PARTY: u32 = 3 << 24;
    #[test]
    fn only_a_blocked_first_choice_makes_way() {
        let bad = Some(STREET | 2);
        let good = Some(STREET);
        let go = |rows: &[Row]| {
            let mut up = vec![false; rows.len()];
            (decide(rows, 2, &mut up), up)
        };
        // The game's first choice is allowed, unknown or a child: nothing is touched.
        assert_eq!(go(&[row(2.0, good, true, 0), row(1.9, bad, true, 0)]).0, Verdict::Fine);
        assert_eq!(go(&[row(2.0, None, true, 0), row(1.9, good, true, 0)]).0, Verdict::Fine);
        assert_eq!(go(&[row(2.0, Some(SKIP | 2), true, 0), row(1.9, good, true, 0)]).0, Verdict::Fine);
        assert_eq!(go(&[]).0, Verdict::Fine);
        // Nothing allowed, all of it worn, or for another occasion: nothing is touched either.
        assert_eq!(go(&[row(2.0, bad, true, 0), row(1.0, None, true, 0)]).0, Verdict::None);
        assert_eq!(go(&[row(2.0, bad, true, 0), row(1.0, good, false, 0)]).0, Verdict::Busy);
        assert_eq!(go(&[row(2.0, bad, true, 0), row(1.0, Some(PARTY), true, 0)]), (Verdict::Other, vec![false, false]));
        assert_eq!(go(&[row(2.0, bad, true, 2), row(1.0, good, true, 1)]).0, Verdict::Other);
        // Two free ones for the same occasion come first, in the game's own order.
        let rows = [row(1.2, good, true, 0), row(2.0, bad, true, 0), row(1.5, good, true, 0), row(1.9, good, false, 0)];
        let (v, up) = go(&rows);
        let Verdict::Lift(by) = v else { panic!("{v:?}") };
        assert_eq!(up, [true, false, true, false]);
        assert!(1.2 + by > 2.0 && 1.5 + by > 1.2 + by);
    }
    #[test]
    fn the_table_is_sorted_and_covers_the_wardrobes() {
        assert!(SHOWN.len() % 8 == 0 && (1..SHOWN.len() / 8).all(|i| word(SHOWN, i * 8 - 8) < word(SHOWN, i * 8)));
        let all = include_bytes!("catalog165.bin").len() / 21;
        assert!(OUTFITS.len() * 10 > all * 6, "{} of {all}", OUTFITS.len());
        assert!(OUTFITS.values().filter(|v| **v & UNSURE != 0).count() * 50 < OUTFITS.len());
    }
    /// The callback on a frame laid out as the game's, from its rows to its scores.
    #[test]
    fn the_scores_on_the_stack_change_and_nothing_else() {
        let (&(filing, id), _) = OUTFITS.iter().find(|(k, v)| {
            **v & (SKIP | UNSURE) == 0 && **v & 2 != 0 && OUTFITS.iter().any(|(q, w)| q.0 == k.0 && *w & (SKIP | UNSURE) == 0 && *w & 2 == 0 && (*w ^ **v) >> 24 & 15 == 0)
        }).unwrap();
        let top = OUTFITS[&(filing, id)];
        let good = *OUTFITS.iter().find(|(q, w)| q.0 == filing && **w & (SKIP | UNSURE | 2) == 0 && (**w ^ top) >> 24 & 15 == 0).unwrap().0;
        let key = *KINDS.iter().find(|(_, k)| **k & 3 == 1 && **k & AMBIENT != 0).unwrap().0;
        let mut record = [0u64; 0x60];
        record[0x60 / 8] = key;
        record[RECORD_WARDROBE / 8] = u64::from(filing) << (RECORD_WARDROBE % 8 * 8);
        let mut frame = vec![0u8; 0x1800];
        let rows = [(id, 2.0f32), (good.1, 1.0)];
        for (i, (x, s)) in rows.iter().enumerate() {
            frame[i * 16..i * 16 + 4].copy_from_slice(&x.to_le_bytes());
            frame[i * 16 + 8..i * 16 + 12].copy_from_slice(&s.to_le_bytes());
            let node = 32 + 0x10 + 16 + i * NODE;
            frame[node..node + 4].copy_from_slice(&x.to_le_bytes());
        }
        frame[32] = 1;
        frame[32 + 0x10..32 + 0x20].fill(0x80);
        frame[32 + 0x10..32 + 0x12].fill(5);
        frame[32 + 0x1560..32 + 0x1568].copy_from_slice(&(record.as_ptr() as u64).to_le_bytes());
        frame[32 + 0x1590..32 + 0x1598].copy_from_slice(&key.to_le_bytes());
        let before = frame.clone();
        let at = frame.as_mut_ptr() as u64;
        let mut regs = Regs { r11: 0, r10: 0, r9: 0, r8: 2, rdx: at + 32, rcx: at, rax: 0, flags: 0, ret: 0 };
        settings::test_rules(Some(0));
        unsafe { sorting(&mut regs) };
        assert_eq!(frame, before, "with the filter off nothing is written");
        settings::test_rules(Some(2));
        unsafe { sorting(&mut regs) };
        settings::test_rules(None);
        let score = f32::from_le_bytes(frame[24..28].try_into().unwrap());
        assert!(score > 2.0, "{score}");
        let mut only = before.clone();
        only[24..28].copy_from_slice(&score.to_le_bytes());
        assert_eq!(frame, only);
    }
    #[test]
    #[ignore = "local game"]
    fn hook_sites() {
        let b = std::fs::read("../../../../game/game_scarlett_master.exe").unwrap();
        assert_eq!(b[SORT_CALL - 0xc00..][..5], [0xe8, 0xed, 0x09, 0, 0]);
    }
}
