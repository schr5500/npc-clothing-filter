//! Who a character is, by what the game dresses that kind of person in: their own wardrobe and
//! the wardrobes of the people most like them (the same crowd, place, age, means), so that a
//! replacement belongs to the person: a retiree gets a retiree's shorts and a raver a raver's.
//!
//! people.bin: sets u32 | persons u32 | rows (outfit u32, person u16) sorted
//!   | (persons + 1) starts u32 | families u16, bit 15: worn only by people further away
//!   (Catalog\tools\ways\build_people.py).
static PEOPLE: &[u8] = include_bytes!("people.bin");
const ROW: usize = 6;
const FURTHER: u16 = 0x8000;

fn word(at: usize) -> usize {
    u32::from_le_bytes(PEOPLE[at..at + 4].try_into().unwrap()) as usize
}
fn short(at: usize) -> u16 {
    u16::from_le_bytes([PEOPLE[at], PEOPLE[at + 1]])
}

/// The people like the wearer of an outfit; `default`: nobody known.
#[derive(Clone, Copy, Default, Debug)]
pub(crate) struct Folk {
    list: &'static [u8],
}
impl Folk {
    pub(crate) fn of(set: u32) -> Folk {
        let (sets, persons) = (word(0), word(4));
        let (mut lo, mut hi) = (0, sets);
        while lo < hi {
            let mid = (lo + hi) / 2;
            if word(8 + mid * ROW) < set as usize { lo = mid + 1 } else { hi = mid }
        }
        if lo == sets || word(8 + lo * ROW) != set as usize {
            return Folk::default();
        }
        let starts = 8 + sets * ROW;
        let person = starts + usize::from(short(8 + lo * ROW + 4)) * 4;
        let first = starts + (persons + 1) * 4;
        Folk { list: &PEOPLE[first + word(person) * 2..first + word(person + 4) * 2] }
    }
    /// 0: they or the people most like them wear this model, 1: people further away do, 2: neither.
    pub(crate) fn gap(&self, family: u16) -> u8 {
        let has = |f: u16| self.list.as_chunks::<2>().0.binary_search_by_key(&f, |b| u16::from_le_bytes(*b)).is_ok();
        match family {
            0 => 2,
            f if has(f) => 0,
            f if has(f | FURTHER) => 1,
            _ => 2,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use super::super::stock;
    #[test]
    fn everybody_is_like_themselves() {
        let mut known = 0;
        for set in stock::sets() {
            let folk = Folk::of(set);
            if folk.list.is_empty() {
                continue;
            }
            known += 1;
            assert!(folk.list.as_chunks::<2>().0.is_sorted_by_key(|b| u16::from_le_bytes(*b)));
        }
        assert!(known > 30_000, "{known}");
        assert_eq!(Folk::of(1).gap(5), 2);
        assert_eq!(Folk::default().gap(5), 2);
    }
}
