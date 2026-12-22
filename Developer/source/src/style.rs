//! What a garment is worn for and what it is, so a replacement tells the same story: beach
//! clothes for a swimmer, trousers of the same sort for jeans, an evening dress for another.
//! Compared after the filters and the exposure level, before variety.
use super::catalog::{self, Garment};
use super::ladder::Side;

pub(crate) const STREET: u8 = 2;
pub(crate) const UNDERWEAR: u8 = 8;
/// Settings (`catalog::CONTEXTS`) with clothes of their own, that nobody else is dressed in:
/// work (uniforms, scrubs), sleep, underwear, costume.
const APART: u16 = 1 << 5 | 1 << 7 | 1 << 8 | 1 << 9;

/// What the game asked for on a side of the body.
#[derive(Clone, Copy, Debug)]
pub(crate) struct Want {
    /// What shows, in percent per region.
    pub exposure: [u8; 11],
    /// The filter bits that show: its exposure level.
    pub bits: u32,
    /// The setting it belongs to (0 unknown), and all those it suits.
    pub context: u8,
    pub contexts: u16,
    /// What it is (0 nothing worn there).
    pub kind: u8,
}
impl Want {
    #[cfg(test)]
    pub(crate) fn like(g: &Garment) -> Want {
        Want { exposure: g.exposure, bits: g.bits, context: g.context, contexts: g.contexts, kind: g.kind }
    }
}

/// The pieces closest to each kind on a side, nearest first; anything else is the furthest.
fn alike(side: Side, kind: u8) -> [&'static [u8]; 3] {
    match (side, kind) {
        // Bras, bikini tops, swimsuits and nothing at all; then the tops, up to coats.
        (Side::Upper, 0 | 20 | 46 | 47) => [&[22, 23], &[25, 24, 30, 33], &[28, 26]],
        (Side::Upper, 21) => [&[24, 22], &[26, 23], &[25]],
        (Side::Upper, 22 | 33) => [&[22, 33, 23], &[30, 25], &[28, 24]],
        (Side::Upper, 23) => [&[23], &[22, 25], &[24, 28, 30]],
        (Side::Upper, 24) => [&[24, 26], &[23, 25], &[22, 27]],
        (Side::Upper, 25) => [&[25], &[27, 23, 28], &[26, 30, 31]],
        (Side::Upper, 26 | 49) => [&[26, 24], &[25, 31], &[23, 27]],
        (Side::Upper, 27) => [&[27], &[25, 28], &[29, 26]],
        (Side::Upper, 28) => [&[28], &[30, 27, 29], &[25, 31]],
        (Side::Upper, 29) => [&[29], &[28, 30], &[27]],
        (Side::Upper, 30) => [&[30], &[28, 29, 22], &[25, 23]],
        (Side::Upper, 31) => [&[31], &[28, 25], &[27, 26]],
        (Side::Upper, 32 | 48) => [&[32], &[27, 28], &[29, 25]],
        (Side::Upper, 34 | 44) => [&[34], &[25], &[28]],
        (Side::Upper, 40..=43) => [&[30, 33, 22], &[23, 28], &[25, 29]],
        // Briefs, swimwear and nothing at all: shorts and loose skirts, then light trousers.
        (Side::Lower, 0 | 1 | 46 | 47 | 50) => [&[2, 3, 4, 7], &[9, 5], &[8, 12, 11]],
        (Side::Lower, 2) => [&[2, 4], &[3, 9], &[8, 11]],
        (Side::Lower, 3) => [&[3], &[2, 11, 12], &[4, 9]],
        (Side::Lower, 4) => [&[4], &[8, 9, 2], &[3, 7, 12]],
        (Side::Lower, 5) => [&[5, 7], &[6], &[4, 9, 12]],
        (Side::Lower, 6) => [&[6], &[5, 7], &[10, 9]],
        (Side::Lower, 7) => [&[7], &[5, 6, 9], &[8, 4]],
        (Side::Lower, 8) => [&[8], &[9], &[10, 12, 11]],
        (Side::Lower, 9) => [&[9], &[8, 10], &[11, 4]],
        (Side::Lower, 10) => [&[10], &[9, 6], &[8]],
        (Side::Lower, 11 | 49) => [&[11, 12], &[9, 3], &[8]],
        (Side::Lower, 12) => [&[12], &[11, 8], &[9]],
        (Side::Lower, 13 | 48) => [&[13], &[9], &[8, 10]],
        (Side::Lower, 14 | 44) => [&[14], &[11], &[9]],
        (Side::Lower, 40..=43) => [&[7, 5, 6], &[10], &[9]],
        (Side::Full, 40) => [&[40], &[41, 42], &[43]],
        (Side::Full, 41) => [&[41], &[40], &[43, 42]],
        (Side::Full, 42) => [&[42], &[40, 43], &[41]],
        (Side::Full, 43) => [&[43], &[42, 40], &[41]],
        _ => [&[], &[], &[]],
    }
}
/// 0 the same sort of garment, 3 another.
pub(crate) fn kind_gap(side: Side, wanted: u8, g: u8) -> u32 {
    if g == wanted && g != 0 {
        return 0;
    }
    alike(side, wanted).iter().position(|l| l.contains(&g)).unwrap_or(3) as u32
}

/// How far apart two exposure levels are on a side, in steps of the filters (short sleeves, tank
/// tops, crop tops, bra; knees, thighs, underwear). More revealing than asked counts twice.
pub(crate) fn level_gap(side: Side, sex: u8, wanted: u32, g: u32) -> u32 {
    let Some(levels) = super::super::super::settings::LEVELS.get((sex as usize).wrapping_sub(1)) else {
        return 0;
    };
    let level = |bits: u32, chain: std::ops::Range<usize>| {
        let first = chain.start;
        chain.rev().find(|&k| levels[k] as u32 & bits != 0).map_or(0, |k| (k - first + 1) as i32)
    };
    let gap = |chain: std::ops::Range<usize>| {
        let (a, b) = (level(wanted, chain.clone()), level(g, chain));
        ((a - b).max(0) + 2 * (b - a).max(0)) as u32
    };
    match side {
        Side::Upper => gap(0..4),
        Side::Lower => gap(4..7),
        Side::Full => gap(0..4) + gap(4..7),
    }
}

/// How well a garment suits the setting: 0 made for it, 1 suits it, 2 shares another setting
/// with what was asked, 3 none.
fn context_gap(want: &Want, g: &Garment) -> u32 {
    if want.context == 0 || g.contexts >> want.context & 1 != 0 {
        u32::from(want.context != 0 && g.context != want.context)
    } else if g.contexts & want.contexts & !APART != 0 {
        2
    } else {
        3
    }
}
/// Clothes of a setting of its own (a uniform, a nightdress) on someone not of that setting.
fn apart(want: &Want, g: &Garment) -> bool {
    let own = 1u16 << g.context;
    if own & APART == 0 {
        return false;
    }
    // Nightwear and costumes stay among their own even where the catalogue says they also suit
    // a night out (live 2026-12-22: a nightdress for a party minidress, in the street).
    if own & OWN_ONLY != 0 {
        return !(1u16 << want.context & APART != 0 && g.contexts >> want.context & 1 != 0);
    }
    g.contexts >> want.context & 1 == 0
}
/// Sleep and costume: never for people of an ordinary setting, only in an emergency.
const OWN_ONLY: u16 = 1 << 7 | 1 << 9;

/// The order of preference between allowed garments, smaller first; `order & !3` without the
/// kind of garment. Nothing in common with the setting costs as much as one exposure level, so
/// beach clothes a level more covered win over clothes unfit for a beach.
pub(crate) fn order(side: Side, sex: u8, want: &Want, g: &Garment) -> u32 {
    let context = context_gap(want, g);
    let level = level_gap(side, sex, want.bits, g.bits) + u32::from(context == 3);
    u32::from(apart(want, g)) << APART_AT | level << 4 | context.min(2).saturating_sub(1) << 2 | kind_gap(side, want.kind, g.kind)
}
const APART_AT: u32 = 12;
pub(crate) fn unfit(order: u32) -> bool {
    order >> APART_AT != 0
}

/// What an outfit asks for on a side. `piece`: the garment that comes off there (or the one
/// that stays, when nothing does); `rest`: the other clothes that show. A plain street piece
/// or underwear takes the setting of the rest when it suits it: a T-shirt with swim shorts is
/// beachwear, a bra with jeans is a street outfit.
pub(crate) fn want(piece: Option<&Garment>, rest: &[Garment], exposure: [u8; 11], bits: u32) -> Want {
    let mut w = Want { exposure, bits, context: 0, contexts: 0, kind: 0 };
    if let Some(g) = piece {
        (w.context, w.contexts, w.kind) = (g.context, g.contexts, g.kind);
    }
    let own = w.context;
    if !matches!(own, 0 | STREET | UNDERWEAR) {
        return w;
    }
    let mut votes = [0u8; catalog::CONTEXTS.len()];
    for g in rest {
        // A specific setting says more than street clothes do.
        votes[g.context as usize % votes.len()] += if g.context == STREET { 1 } else { 4 };
    }
    votes[0] = 0;
    let suits = |c: usize| own != STREET || w.contexts >> c & 1 != 0;
    let best = (1..votes.len()).filter(|&c| votes[c] != 0 && suits(c) && c != UNDERWEAR as usize).max_by_key(|&c| (votes[c], std::cmp::Reverse(c)));
    if let Some(c) = best {
        w.context = c as u8;
        w.contexts |= 1 << c;
    }
    w
}

#[cfg(test)]
mod tests {
    use super::*;
    fn made(kind: u8, context: u8, contexts: &[u8], bits: u32) -> Garment {
        let mut g = catalog::Garment::at(0);
        (g.kind, g.context, g.bits, g.sex) = (kind, context, bits, 1);
        g.contexts = contexts.iter().fold(0, |a, c| a | 1 << c);
        g
    }
    #[test]
    fn level_then_setting_then_sort() {
        let bikini = made(1, 1, &[1, 8], 0x20_00ec);
        let w = Want::like(&bikini);
        let o = |g: &Garment| order(Side::Lower, 1, &w, g);
        let (shorts, boho) = (made(4, 2, &[2, 1], 1 << 2), made(7, 2, &[2, 1], 0));
        let (linen, pencil) = (made(9, 2, &[2, 1], 0), made(6, 2, &[2, 4], 0));
        let (uniform, night) = (made(13, 5, &[5], 0), made(14, 7, &[7], 0));
        let list = [&shorts, &boho, &linen, &pencil].map(o);
        assert!(list.is_sorted_by(|a, b| a < b), "{list:?}");
        assert!([&uniform, &night].iter().all(|g| unfit(o(g))) && !list.iter().any(|x| unfit(*x)));
        // A nightdress the catalogue also lets go out to a party stays a nightdress.
        let party = Want { context: 3, contexts: 1 << 2 | 1 << 3, ..w };
        let mut slip = night;
        slip.contexts |= 1 << 3;
        assert!(unfit(order(Side::Full, 1, &party, &slip)));
        // The other way round a uniform is what a policeman gets.
        let duty = Want::like(&made(13, 5, &[5], 0));
        assert!(!unfit(order(Side::Lower, 1, &duty, &uniform)));
    }
    #[test]
    fn plain_clothes_take_the_setting_of_the_outfit() {
        let tee = made(23, 2, &[2, 1, 3], 0);
        let swim = made(2, 1, &[1, 2], 0);
        let jeans = made(8, 2, &[2, 3], 0);
        let w = |p: &Garment, rest: &[Garment]| want(Some(p), rest, [0; 11], 0).context;
        assert_eq!(w(&tee, &[swim]), 1);
        assert_eq!(w(&tee, &[jeans]), 2);
        assert_eq!(w(&made(20, 8, &[8, 1], 0), &[jeans]), 2, "a bra with jeans");
        assert_eq!(w(&made(20, 1, &[1], 0), &[jeans]), 1, "a bikini top stays beachwear");
        assert_eq!(want(None, &[swim], [0; 11], 0).context, 1);
    }
    #[test]
    fn every_garment_has_a_setting_and_a_sort() {
        for i in 0..catalog::count() {
            let g = Garment::at(i);
            assert!((g.context as usize) < catalog::CONTEXTS.len());
            assert_eq!(g.context != 0, (1..=17).contains(&g.slot) || g.slot == 18, "{:08x}", g.item);
            assert!(g.context == 0 || g.kind != 0 && g.contexts >> g.context & 1 != 0, "{:08x}", g.item);
        }
    }
}
