//! Which outfits are swimwear, and which half of one a policy concerns.
use super::*;
const TABLE: &[u8] = include_bytes!("water168.bin");
fn row(set: u32, kind: u8) -> Option<&'static [u8]> {
    let (mut lo, mut hi) = (0, TABLE.len() / 8);
    while lo < hi {
        let mid = (lo + hi) / 2;
        let r = &TABLE[mid * 8..mid * 8 + 8];
        match word(r, 0).cmp(&set) {
            std::cmp::Ordering::Equal => return (r[4] == kind & 3).then_some(r),
            std::cmp::Ordering::Less => lo = mid + 1,
            _ => hi = mid,
        }
    }
    None
}
pub(super) fn relevant(set: u32, kind: u8) -> bool {
    row(set, kind).is_some_and(|r| r[5] == 1)
}
pub(super) fn layers(kind: u8, bits: usize, mask: usize) -> (bool, bool) {
    if bits & mask & sex_mask(kind) == 0 {
        return (false, false);
    }
    (bits & mask & UPPER != 0, bits & mask & LOWER != 0)
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn split_respects_the_exposed_side() {
        for (mask, expect) in [
            (8, (false, true)),
            (2, (true, false)),
            (10, (true, true)),
            (64, (false, false)),
        ] {
            assert_eq!(layers(1, 10, mask), expect);
        }
        assert_eq!(layers(2, 40, 8), (false, false));
        assert_eq!(layers(1, 128, 8), (false, false));
    }
    #[test]
    fn all_resolved_wardrobes() {
        let (mut n, mut active, mut split) = (0, 0, 0);
        let index = INDEX.read().unwrap();
        for row in include_bytes!("catalog165.bin").chunks_exact(21) {
            let kind = KINDS[&u64::from_le_bytes(row[..8].try_into().unwrap())];
            let set = word(row, 16);
            let Some(src) = index.sources.get(&(set, word(row, 12))) else {
                continue;
            };
            n += 1;
            if !relevant(set, kind) {
                continue;
            }
            active += 1;
            for bit in [1, 2, 4, 8, 16, 32, 64, 128] {
                let (u, l) = layers(kind, src.bits, bit);
                assert_eq!(u || l, src.bits & bit != 0);
                split += usize::from(u != l);
            }
        }
        assert!(n >= 32380 && active >= 5617 && split > 100, "{n} {active} {split}");
    }
}
