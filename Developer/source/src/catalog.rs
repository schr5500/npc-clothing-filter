//! The garment catalog: what every garment covers, measured offline from its 3D model
//! (catalog-v1.csv, built by gen173.py). Read-only tables; no game memory.
//!
//! garments.bin: 32-byte rows sorted by item hash.
//!   item u32 | sex u8 (1 women, 2 men, 0 unknown) | slot u8 | flags u8 | context u8
//!   | mask u16 (0xffff: not measured) | pad u16 | bits u32 (exposed filter bits of its own half)
//!   | exposure u8[11] (percent per region, REGIONS order) | kind u8 (what it is)
//!   | contexts u16 (every setting it suits, a bit per CONTEXTS)
//!   | family u16 (its model without the colour, 0 unknown)
//! masks.bin: count u32 | stride u32 | count * (sex u8, pad[3], packed body points)
//! regions.bin: count u32 | stride u32 | women then men: count * (threshold %, bit, pad[2], points)
use std::sync::LazyLock;

/// Bytes of packed body points per mask (the larger body has 3,820 points).
pub(crate) const COVER: usize = 484;
pub(crate) type Cover = [u8; COVER];

pub(crate) const KNOWN: u8 = 1;
pub(crate) const SHEER: u8 = 2;
/// Worn open at the front: whatever is beneath shows, a bra for instance.
pub(crate) const OPEN: u8 = 4;
pub(crate) const UNDERWEAR: u8 = 8;
/// No 3D model of its own: classified by measured look-alikes, conservatively (Catalog\
/// proxies-v1.csv). Judged when worn, never offered as a replacement.
pub(crate) const PROXY: u8 = 32;
/// Under it the game hides the nude lower body, as under nearly all trousers and briefs; under
/// skirts it is there (Catalog\tools\ways\hides.py).
pub(crate) const HIDES: u8 = 128;

/// Region order of the exposure bytes and of regions.bin.
pub(crate) const REGIONS: [&str; 11] = [
    "nipples",
    "elbows",
    "shoulders",
    "chest_line",
    "breasts",
    "stomach",
    "back",
    "buttocks",
    "intimate",
    "thighs",
    "knees",
];
/// Regions of the upper half and of the lower half, by index in REGIONS.
pub(crate) const UPPER_REGIONS: [usize; 7] = [0, 1, 2, 3, 4, 5, 6];
pub(crate) const LOWER_REGIONS: [usize; 4] = [7, 8, 9, 10];

/// What a garment is worn for: its main setting (`context`) and all it suits (`contexts`), from
/// its model, the game's own tags and the outfits it is worn in (Catalog\tools\context).
pub(crate) const CONTEXTS: [&str; 10] = [
    "", "beach", "street", "party", "evening", "work", "sport", "sleep", "underwear", "costume",
];

static GARMENTS: &[u8] = include_bytes!("garments.bin");
static MASKS: &[u8] = include_bytes!("masks.bin");
static REGION_DATA: &[u8] = include_bytes!("regions.bin");
const ROW: usize = 32;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) struct Garment {
    pub item: u32,
    pub sex: u8,
    pub slot: u8,
    pub flags: u8,
    pub context: u8,
    pub mask: u16,
    pub bits: u32,
    pub exposure: [u8; 11],
    pub kind: u8,
    pub contexts: u16,
    pub family: u16,
}

fn word(b: &[u8], at: usize) -> u32 {
    u32::from_le_bytes([b[at], b[at + 1], b[at + 2], b[at + 3]])
}

impl Garment {
    pub(crate) fn at(i: usize) -> Self {
        let r = &GARMENTS[i * ROW..i * ROW + ROW];
        let mut exposure = [0u8; 11];
        exposure.copy_from_slice(&r[16..27]);
        Garment {
            item: word(r, 0),
            sex: r[4],
            slot: r[5],
            flags: r[6],
            context: r[7],
            mask: u16::from_le_bytes([r[8], r[9]]),
            bits: word(r, 12),
            exposure,
            kind: r[27],
            contexts: u16::from_le_bytes([r[28], r[29]]),
            family: u16::from_le_bytes([r[30], r[31]]),
        }
    }
    /// Measured from a model of this body.
    pub(crate) fn measured_for(&self, sex: u8) -> bool {
        self.flags & KNOWN != 0 && self.mask != 0xffff && mask_sex(self.mask) == Some(sex)
    }
    pub(crate) fn context_name(&self) -> &'static str {
        CONTEXTS.get(self.context as usize).copied().unwrap_or("")
    }
}

pub(crate) fn count() -> usize {
    GARMENTS.len() / ROW
}

/// The catalog row of a garment, by its item hash.
pub(crate) fn garment(item: u32) -> Option<Garment> {
    let (mut lo, mut hi) = (0, count());
    while lo < hi {
        let mid = (lo + hi) / 2;
        match word(GARMENTS, mid * ROW).cmp(&item) {
            std::cmp::Ordering::Equal => return Some(Garment::at(mid)),
            std::cmp::Ordering::Less => lo = mid + 1,
            std::cmp::Ordering::Greater => hi = mid,
        }
    }
    None
}

/// What a garment covers depends on how it is worn: a shirt left open, a jacket tied round the
/// waist, sleeves rolled up. ways.bin: count u32 | rows sorted by garment and way, only those that
/// cover something else than the garment's own row: item u32 | way u32 | mask u16 | flags u8 | pad
/// | bits u32 | exposure u8[11] | pad (Catalog\tools\sheer\build_ways.py).
static WAYS: &[u8] = include_bytes!("ways.bin");
/// The ways the game itself puts a garment in because of another one (a shirt under a high
/// waistband), with their own models: as ways.bin (Catalog\tools\ways\build_worn.py).
static WORN: &[u8] = include_bytes!("worn.bin");
const WAY: usize = 28;
fn in_way(mut g: Garment, table: &[u8], i: usize) -> Garment {
    let r = &table[4 + i * WAY..][..WAY];
    g.mask = u16::from_le_bytes([r[8], r[9]]);
    g.flags = r[10];
    g.bits = word(r, 12);
    g.exposure.copy_from_slice(&r[16..27]);
    g
}
/// The garment as worn in an outfit: `way` is the second number of the outfit's piece.
pub(crate) fn worn(item: u32, way: u32) -> Option<Garment> {
    let g = garment(item)?;
    for table in [WAYS, WORN] {
        let (mut lo, mut hi) = (0, word(table, 0) as usize);
        while lo < hi {
            let mid = (lo + hi) / 2;
            let at = 4 + mid * WAY;
            match (word(table, at), word(table, at + 4)).cmp(&(item, way)) {
                std::cmp::Ordering::Equal => return Some(in_way(g, table, mid)),
                std::cmp::Ordering::Less => lo = mid + 1,
                std::cmp::Ordering::Greater => hi = mid,
            }
        }
    }
    Some(g)
}
/// A row of outfits.bin: a garment, or (after the last of them) a garment and its way.
#[cfg(test)]
pub(crate) fn piece(i: usize) -> Option<Garment> {
    match i.checked_sub(count()) {
        None => Some(Garment::at(i)),
        Some(w) => garment(word(WAYS, 4 + w * WAY)).map(|g| in_way(g, WAYS, w)),
    }
}

fn stride() -> usize {
    word(MASKS, 4) as usize
}
fn mask_count() -> usize {
    word(MASKS, 0) as usize
}
fn mask_sex(i: u16) -> Option<u8> {
    let i = i as usize;
    (i < mask_count()).then(|| MASKS[8 + i * stride()])
}
fn mask_points(i: u16) -> Option<&'static [u8]> {
    let i = i as usize;
    if i >= mask_count() {
        return None;
    }
    let at = 8 + i * stride() + 4;
    Some(&MASKS[at..at + COVER])
}

/// Made for a child's or an infant's body (sorted item hashes): whoever wears one is a child.
pub(crate) fn for_child(item: u32) -> bool {
    let list = include_bytes!("child.bin").as_chunks::<4>().0;
    list.binary_search_by_key(&item, |b| u32::from_le_bytes(*b)).is_ok()
}

/// Characters made as one model, clothes and body together (a few story and street people and
/// a demon costume). No garment shows in their outfit, which is not the same as wearing none.
pub(crate) const WHOLE_CHARACTERS: [u32; 21] = [
    0x1a7ae6cb, 0x1f563958, 0x2eb4ca65, 0x356158ca, 0x3ddf9446, 0x409eed4b,
    0x4159cacb, 0x5a8595d4, 0x6a6ec0d0, 0x6bc9e542, 0x76151e8c, 0x8a993cdd,
    0x9014fec3, 0x92a736a5, 0x99e7d31f, 0xac166e6b, 0xbea8e1ae, 0xcb2c6456,
    0xd1b30b93, 0xe62e722a, 0xf84cd3b3,
];
pub(crate) fn whole_character(item: u32) -> bool {
    WHOLE_CHARACTERS.binary_search(&item).is_ok()
}

/// Adds what a garment covers on that body to `cover`. False if it has no measurement for it.
pub(crate) fn wear(cover: &mut Cover, g: &Garment, sex: u8) -> bool {
    if !g.measured_for(sex) {
        return false;
    }
    let Some(points) = mask_points(g.mask) else {
        return false;
    };
    for (c, p) in cover.iter_mut().zip(points) {
        *c |= p;
    }
    true
}

struct Region {
    threshold: u32,
    bit: u8,
    points: &'static [u8],
    total: u32,
}
static BODY: LazyLock<[Vec<Region>; 2]> = LazyLock::new(|| {
    let n = word(REGION_DATA, 0) as usize;
    let stride = word(REGION_DATA, 4) as usize;
    let mut out: [Vec<Region>; 2] = Default::default();
    for (s, list) in out.iter_mut().enumerate() {
        for k in 0..n {
            let at = 8 + (s * n + k) * stride;
            let points = &REGION_DATA[at + 4..at + 4 + COVER];
            list.push(Region {
                threshold: REGION_DATA[at] as u32,
                bit: REGION_DATA[at + 1],
                points,
                total: points.iter().map(|b| b.count_ones()).sum(),
            });
        }
    }
    out
});

/// The garment-level bits that region thresholds cannot tell apart: a woman's chest covered by
/// nothing but underwear or swimwear (a bra or bikini top level), and the intimate area covered
/// by nothing but underwear or swimwear (the underwear level). Bits after the 20 region bits.
pub(crate) const BRA_W: u32 = 1 << 20;
pub(crate) const BRIEFS_W: u32 = 1 << 21;
pub(crate) const BRIEFS_M: u32 = 1 << 22;
/// More than this share of a region uncovered by the outer layers: only underwear covers it.
const OUTER_GAP: u8 = 50;
/// More than this share of the chest between the sides of an open jacket or shirt.
const AJAR: u8 = 15;

/// An outfit's coverage: all its layers, and only the outer ones (underwear and swimwear out).
#[derive(Clone, Copy)]
pub(crate) struct Layers {
    pub all: Cover,
    pub outer: Cover,
    /// The outer layers that are closed at the front.
    closed: Cover,
}
impl Layers {
    pub(crate) fn new() -> Self {
        Layers {
            all: [0; COVER],
            outer: [0; COVER],
            closed: [0; COVER],
        }
    }
    /// Adds a garment; false when it has no measurement for this body.
    pub(crate) fn wear(&mut self, g: &Garment, sex: u8) -> bool {
        let ok = wear(&mut self.all, g, sex);
        if ok && g.flags & UNDERWEAR == 0 {
            wear(&mut self.outer, g, sex);
            if g.flags & OPEN == 0 {
                wear(&mut self.closed, g, sex);
            }
        } else if ok && g.slot == SWIMSUIT {
            // A one-piece swimsuit covers the chest and the stomach like a top does; below it
            // is swimwear, as a bikini bottom.
            let mut top = [0u8; COVER];
            wear(&mut top, g, sex);
            if let Some(r) = BODY.get((sex as usize).wrapping_sub(1)).and_then(|b| b.get(INTIMATE)) {
                for ((o, t), low) in self.outer.iter_mut().zip(&top).zip(r.points) {
                    *o |= t & !low;
                }
                for ((o, t), low) in self.closed.iter_mut().zip(&top).zip(r.points) {
                    *o |= t & !low;
                }
            }
        }
        ok
    }
    /// The filter bits the outfit shows: regions, and the underwear levels.
    pub(crate) fn bits(&self, sex: u8) -> u32 {
        let u = uncovered(sex, &self.outer);
        let mut b = exposure(sex, &self.all);
        // A bra under an open jacket is seen, though the jacket covers most of the chest.
        let ajar = u[4] > AJAR && uncovered(sex, &self.closed)[4] > OUTER_GAP;
        if sex == 1 && (u[4] > OUTER_GAP || ajar) {
            b |= BRA_W;
        }
        if u[8] > OUTER_GAP {
            b |= if sex == 1 { BRIEFS_W } else { BRIEFS_M };
        }
        b
    }
}

/// Share of each region left uncovered, in percent, on body `sex` (1 women, 2 men).
pub(crate) fn uncovered(sex: u8, cover: &Cover) -> [u8; 11] {
    let mut out = [0u8; 11];
    let Some(list) = BODY.get((sex as usize).wrapping_sub(1)) else {
        return out;
    };
    for (k, r) in list.iter().enumerate().take(11) {
        if r.total == 0 {
            continue;
        }
        let covered: u32 = r
            .points
            .iter()
            .zip(cover.iter())
            .map(|(a, b)| (a & b).count_ones())
            .sum();
        out[k] = ((r.total - covered) * 100 / r.total) as u8;
    }
    out
}

/// The filter bits an outfit shows: a region counts as shown when the share left uncovered by
/// every opaque layer together is above its threshold.
pub(crate) fn exposure(sex: u8, cover: &Cover) -> u32 {
    let Some(list) = BODY.get((sex as usize).wrapping_sub(1)) else {
        return 0;
    };
    let shown: Vec<bool> = list
        .iter()
        .map(|r| {
            let covered: u32 = r
                .points
                .iter()
                .zip(cover.iter())
                .map(|(a, b)| (a & b).count_ones())
                .sum();
            r.total != 0 && (r.total - covered) * 100 > r.threshold * r.total
        })
        .collect();
    // The intimate area cannot show through clothes that cover both the thighs and the
    // buttocks: what is left there is a seam between two measured layers (a flight suit over
    // trousers, a jacket over a dress), not skin.
    let seam = |i: usize| i == INTIMATE && !shown[THIGHS] && !shown[BUTTOCKS];
    let mut bits = 0;
    for (i, r) in list.iter().enumerate() {
        if r.bit < 32 && shown[i] && !seam(i) {
            bits |= 1 << r.bit;
        }
    }
    bits
}
/// The garment slot of one-piece swimsuits (parts.bin).
const SWIMSUIT: u8 = 12;
const BUTTOCKS: usize = 7;
const INTIMATE: usize = 8;
const THIGHS: usize = 9;

/// The bit a region sets for that body, if any.
pub(crate) fn region_bit(sex: u8, region: usize) -> Option<u8> {
    BODY.get((sex as usize).wrapping_sub(1))?
        .get(region)
        .map(|r| r.bit)
        .filter(|b| *b < 32)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn tables_are_consistent() {
        assert!(count() > 16000);
        let mut last = 0;
        for i in 0..count() {
            let g = Garment::at(i);
            assert!(i == 0 || g.item > last, "sorted and unique");
            last = g.item;
            if g.flags & KNOWN != 0 {
                assert!(mask_sex(g.mask).is_some());
            }
        }
        assert_eq!(BODY[0].len(), 11);
        assert_eq!(BODY[1].len(), 11);
        assert!(stride() >= COVER + 4);
    }
    #[test]
    fn a_measured_garment_alone_shows_its_stored_bits() {
        // Bits stored per garment are for its own half; recomputing them from the mask must
        // agree on those halves.
        let mut checked = 0;
        for i in (0..count()).step_by(7) {
            let g = Garment::at(i);
            if g.flags & KNOWN == 0 || g.sex == 0 {
                continue;
            }
            let mut c = [0u8; COVER];
            assert!(wear(&mut c, &g, g.sex));
            let all = exposure(g.sex, &c);
            assert_eq!(all & g.bits, g.bits, "{:08x}", g.item);
            checked += 1;
        }
        assert!(checked > 1500);
    }
    #[test]
    fn a_seam_at_the_intimate_area_is_not_skin() {
        for sex in [1u8, 2] {
            let body = &BODY[sex as usize - 1];
            let uncover = |c: &mut [u8; COVER], region: usize| {
                for (x, p) in c.iter_mut().zip(body[region].points.iter()) {
                    *x &= !p;
                }
            };
            let mut c = [0xffu8; COVER];
            uncover(&mut c, INTIMATE);
            assert_eq!(exposure(sex, &c), 0, "a gap under covered thighs");
            uncover(&mut c, THIGHS);
            let bit = |r: usize| 1u32 << body[r].bit;
            assert_ne!(exposure(sex, &c) & bit(INTIMATE), 0, "with the thighs bare it shows");
        }
    }
    #[test]
    fn nothing_worn_shows_everything_and_layers_add_up() {
        let empty = [0u8; COVER];
        let women = exposure(1, &empty);
        let men = exposure(2, &empty);
        assert_eq!(women & 0x60ff, women);
        assert_eq!(men & 0xf9f00, men);
        assert_eq!(women.count_ones(), 10);
        assert_eq!(men.count_ones(), 10);
        // A crop top over a full t-shirt: the stomach is covered by the layer under it.
        let pick = |sex: u8, want: &dyn Fn(&Garment) -> bool| {
            (0..count())
                .map(Garment::at)
                .find(|g| g.sex == sex && g.flags & KNOWN != 0 && want(g))
        };
        let crop = pick(1, &|g| g.slot == 1 && g.bits & 2 != 0).unwrap();
        let tee = pick(1, &|g| matches!(g.slot, 1 | 3) && g.bits & 2 == 0 && g.bits & 1 == 0).unwrap();
        let mut c = [0u8; COVER];
        wear(&mut c, &crop, 1);
        assert_ne!(exposure(1, &c) & 2, 0);
        wear(&mut c, &tee, 1);
        assert_eq!(exposure(1, &c) & 2, 0);
    }
    #[test]
    fn a_strip_between_a_short_top_and_the_waistband_counts() {
        // Seen in the game: a cropped hoodie with high jeans, and a corset with cargo trousers.
        let shows = |items: &[u32]| {
            let mut c = [0u8; COVER];
            for i in items {
                assert!(wear(&mut c, &garment(*i).unwrap(), 1));
            }
            exposure(1, &c) & 2 != 0
        };
        assert!(shows(&[0xf053d9fc, 0x6884923e]));
        assert!(shows(&[0x0f941aa9, 0x1ec13330]));
        // Together with any full t-shirt it is closed.
        let tee = (0..count())
            .map(Garment::at)
            .find(|g| g.sex == 1 && g.slot == 1 && g.flags & KNOWN != 0 && g.bits & 3 == 0)
            .unwrap();
        assert!(!shows(&[0xf053d9fc, 0x6884923e, tee.item]));
    }
}
