//! Ready-made substitutes: for every outfit the filters can block, and every setting of them,
//! what else that very person could wear there, best first. Put together ahead of time from what
//! the outfit stands for (who wears it, where, for what, how rich, in what state) and judged by
//! the game's own rules for what stays on. ready.bin: Catalog\tools\ready\mk_ready.py.
use super::{settings, stock, word};

static READY: &[u8] = include_bytes!("ready.bin");
const HEAD: usize = 16;

/// What comes off for a substitute.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub(super) enum Off {
    Halves { upper: bool, lower: bool },
    /// Only the layer of this slot.
    Layer(u8),
}
pub(super) struct List {
    rows: &'static [u8],
    /// Somebody in uniform: colleagues look alike, and nothing else would do.
    pub uniform: bool,
    /// Somebody with nothing: never dressed from anywhere else while anything here can be worn.
    pub poor: bool,
}
impl List {
    /// (what comes off, the garments given), best first.
    pub fn plans(&self) -> impl Iterator<Item = (Off, [Option<u32>; 2])> {
        self.rows.chunks_exact(4).map(|r| {
            let (a, b) = (u16::from_le_bytes([r[0], r[1]]), u16::from_le_bytes([r[2], r[3]]));
            let first = Some(stock::item_at(usize::from(a & 0x3fff)));
            match b {
                0xffff => (Off::Halves { upper: a & 0x8000 != 0, lower: a & 0x4000 != 0 }, [first, None]),
                0xff00..=0xfffe => (Off::Layer(b as u8), [first, None]),
                _ => (Off::Halves { upper: true, lower: true }, [first, Some(stock::item_at(usize::from(b)))]),
            }
        })
    }
}
/// The setting of the filters for a body: how many levels of each half are allowed.
fn cell(sex: u8, blocked: u32) -> Option<u32> {
    let levels = settings::LEVELS.get(usize::from(sex).wrapping_sub(1))?;
    let allowed = |chain: std::ops::Range<usize>| {
        let (from, n) = (chain.start, chain.len());
        chain.clone().find(|&k| levels[k] as u32 & blocked != 0).map_or(n, |k| k - from) as u32
    };
    Some(allowed(0..4) * 4 + allowed(4..7))
}
/// The substitutes for an outfit under these filters.
pub(super) fn of(set: u32, sex: u8, blocked: u32) -> Option<List> {
    let n = |i: usize| word(READY, i * 4) as usize;
    let (outfits, cells, lists) = (n(0), n(1), n(2));
    let row = |i: usize| word(READY, HEAD + i * 8);
    let (mut lo, mut hi) = (0, outfits);
    while lo < hi {
        let mid = (lo + hi) / 2;
        if row(mid) < set { lo = mid + 1 } else { hi = mid }
    }
    if lo >= outfits || row(lo) != set {
        return None;
    }
    let (at, end) = (word(READY, HEAD + lo * 8 + 4), word(READY, HEAD + lo * 8 + 12));
    let table = HEAD + (outfits + 1) * 8;
    let want = cell(sex, blocked)?;
    let c = ((at & 0xff_ffff)..(end & 0xff_ffff)).map(|i| word(READY, table + i as usize * 4)).find(|c| c >> 27 == want)?;
    let starts = table + cells * 4;
    let start = |i: usize| word(READY, starts + i * 4) as usize;
    let k = (c & 0x7ff_ffff) as usize;
    let rows = starts + (lists + 1) * 4;
    let rows = READY.get(rows + start(k) * 4..rows + start(k + 1) * 4)?;
    Some(List { rows, uniform: at >> 24 & 1 != 0, poor: at >> 24 & 2 != 0 })
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn every_list_is_whole() {
        let n = word(READY, 0) as usize;
        let (mut lists, mut plans, mut last) = (0, 0, 0);
        for i in 0..n {
            let set = word(READY, HEAD + i * 8);
            assert!(i == 0 || set > last);
            last = set;
        }
        for i in (0..n).step_by(7) {
            let set = word(READY, HEAD + i * 8);
            for sex in [1, 2] {
                for blocked in [0x7f_ffffu32, 0x30_10ea, 0x30_70ef] {
                    let Some(l) = of(set, sex, blocked & super::super::sex_mask(sex) as u32) else { continue };
                    lists += 1;
                    for (off, items) in l.plans() {
                        plans += 1;
                        assert!(off != Off::Halves { upper: false, lower: false });
                        assert!(items.iter().flatten().all(|&i| stock::piece(i).is_some()));
                    }
                }
            }
        }
        assert!(lists > 5000 && plans > 50_000, "{lists} {plans}");
        assert!(of(1, 1, 0x7f_ffff).is_none());
        // Everything allowed but nudity; everything blocked.
        assert_eq!(cell(1, 0xc0), Some(4 * 4 + 3));
        assert_eq!(cell(2, 0x7f_ffff), Some(0));
    }
}
