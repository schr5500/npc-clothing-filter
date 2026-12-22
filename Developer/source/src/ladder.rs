//! Replacement choice. When a garment is blocked, the replacement is the garment closest to it
//! that is allowed: the closest exposure level (bikini, shorts, knee length, long; bikini top,
//! crop top, tank, t-shirt, long sleeves), then the same setting and sort of garment (style.rs).
//! The garments offered are the game's whole stock (stock.rs).
use super::catalog::{self, Garment};
use super::folk::Folk;
use super::stock;
use super::style::{self, Want};
use std::collections::{HashMap, HashSet, VecDeque};
use std::io::Write;
use std::sync::{
    atomic::{AtomicUsize, Ordering::Relaxed},
    LazyLock, Mutex,
};

/// Which part of the body a garment slot dresses.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub(crate) enum Side {
    Upper,
    Lower,
    Full,
}
pub(crate) fn side_of(slot: u8) -> Option<Side> {
    match slot {
        1..=3 => Some(Side::Upper),
        4..=6 | 11 => Some(Side::Lower),
        7 => Some(Side::Full),
        _ => None,
    }
}

/// As `side_of` for bras and briefs: they are given only to a character shown naked
/// (`rank_in` with `bare`), never in place of clothes.
pub(crate) fn bare_side(slot: u8) -> Option<Side> {
    match slot {
        8 => Some(Side::Upper),
        9 => Some(Side::Lower),
        _ => None,
    }
}

/// What a naked half of the body gets: one step back from nudity, by what is allowed there.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub(crate) enum Step {
    /// A bra or briefs.
    Underwear,
    /// Clothes that show one of these bits: shorts, then knee length; crop tops, then tank tops,
    /// then short sleeves.
    Level(u32),
}
/// The most revealing level allowed on a half (`settings::LEVELS`): None when only the most
/// covered clothes are left.
pub(crate) fn step_back(side: Side, sex: u8, blocked: u32) -> Option<Step> {
    let levels = super::super::super::settings::LEVELS.get((sex as usize).wrapping_sub(1))?;
    let chain = if side == Side::Upper { 0..4 } else { 4..7 };
    let k = chain.rev().find(|&k| levels[k] as u32 & blocked == 0)?;
    Some(if k == 6 || (k == 3 && sex == 1) { Step::Underwear } else { Step::Level(levels[k] as u32) })
}
/// Added to a garment of another level for a naked half: one exposure level, so the right level wins whenever one is loaded.
const OFF_LEVEL: u32 = 1 << 4;

pub(crate) fn reset() {
    if let Ok(mut used) = USED.lock() {
        used.clear();
    }
}
/// Garments given this session, by model (by the garment itself when its model is unknown):
/// one that was given is less recommended from then on, so the choices go round all that fits
/// instead of coming back to the same few.
static USED: LazyLock<Mutex<stock::Counts<u32>>> = LazyLock::new(Default::default);
fn used_key(g: &Garment) -> u32 {
    if g.family != 0 { 1 << 31 | u32::from(g.family) } else { g.item }
}
/// How often the garment's model was given this session. Game thread: never waits.
pub(crate) fn used(g: &Garment) -> u32 {
    USED.lock().map_or(0, |u| u.get(&used_key(g)).copied().unwrap_or(0))
}
/// A garment given to somebody. Game thread: never waits.
pub(crate) fn given(g: &Garment) {
    // Waits: a count lost while several builds run at once is a repeat later.
    if let Ok(mut u) = USED.lock() {
        if u.len() >= 1 << 16 {
            u.clear();
        }
        *u.entry(used_key(g)).or_insert(0) += 1;
    }
}
#[derive(Clone, Copy, Debug)]
pub(crate) struct Choice {
    pub item: u32,
    pub ty: u32,
    pub owner: u32,
    pub garment: Garment,
    /// Its place in the order of preference, smaller first.
    pub score: u32,
    /// Only for want of anything else: a uniform or nightwear on someone of another setting.
    pub unfit: bool,
}

/// Regions that decide closeness for a side.
fn scope(side: Side) -> &'static [usize] {
    match side {
        Side::Upper => &catalog::UPPER_REGIONS,
        Side::Lower => &catalog::LOWER_REGIONS,
        Side::Full => &[0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
    }
}

/// How far a garment is from what the game asked for: the difference in exposure of every
/// region of that side, counted twice where it shows more.
pub(crate) fn distance(side: Side, wanted: &[u8; 11], g: &Garment) -> u32 {
    let mut d = 0u32;
    for &r in scope(side) {
        let (a, b) = (wanted[r] as i32, g.exposure[r].min(100) as i32);
        d += (a - b).unsigned_abs() + (b - a).max(0) as u32;
    }
    d
}
/// A query on the clothes there are, narrowed like a shop's: what the filters allow is always
/// on, then the side, the exposure level, the setting, the sort, and last what nobody near wears.
#[derive(Clone, Copy)]
pub(crate) struct Ask<'a> {
    pub side: Side,
    pub sex: u8,
    /// The policy for that body: a candidate shows none of it by itself.
    pub blocked: u32,
    pub want: &'a Want,
    /// What the character has on.
    pub worn_now: &'a [u32],
    pub seed: u64,
    /// Given ahead of the rest: (item, type, owner set).
    pub extra: &'a [(u32, u32, u32)],
    pub limit: usize,
    /// False: only the given garments (a protagonist's own).
    pub everyone: bool,
    /// The half is naked and gets the most revealing level allowed there.
    pub step: Option<Step>,
    /// Only this slot: one layer among others. `blocked` is then what those leave bare.
    pub layer: Option<u8>,
    /// Only what hides the nude lower body, for a lower half where nothing else does.
    pub hides: bool,
    /// What others in the world wear.
    pub worn: &'a stock::Others,
    /// The kind of person it is for.
    pub folk: Folk,
}

pub(crate) fn rank(ask: &Ask) -> Vec<Choice> {
    let Ask { side, sex, blocked, want, step, layer, .. } = *ask;
    let part = |slot: u8| match (layer, step) {
        (Some(only), _) => slot == only,
        (None, Some(Step::Underwear)) => bare_side(slot) == Some(side),
        _ => side_of(slot) == Some(side),
    };
    // (order, exposure difference, garment, how far from this kind of person) of all allowed.
    let mut out: Vec<(u32, u32, Choice, u8)> = Vec::new();
    let mut consider = |g: &Garment, ty: u32, owner: u32| {
        if ask.worn_now.contains(&g.item) || (ask.hides && g.flags & catalog::HIDES == 0) {
            return;
        }
        let mut order = style::order(side, sex, want, g);
        // One layer among others is only changed for its own sort.
        if layer.is_some() && (order & 3 > 1 || style::unfit(order)) {
            return;
        }
        if matches!(step, Some(Step::Level(bits)) if g.bits & bits == 0) {
            order += OFF_LEVEL;
        }
        let choice = Choice { item: g.item, ty, owner, garment: *g, score: 0, unfit: style::unfit(order) };
        out.push((order, distance(side, &want.exposure, g), choice, ask.folk.gap(g.family)));
    };
    let mut given: Vec<u32> = Vec::new();
    for &(item, ty, owner) in ask.extra {
        let good = |g: &Garment| part(g.slot) && g.bits & blocked == 0 && g.measured_for(sex) && g.flags & (catalog::SHEER | catalog::PROXY) == 0;
        if let Some(g) = catalog::worn(item, ty).filter(|g| good(g) && !given.contains(&item) && stock::ready(item)) {
            given.push(item);
            consider(&g, ty, owner);
        }
    }
    if ask.everyone {
        // The shelf holds each garment once, all of them measured for this body.
        for s in stock::shelf(sex).iter().filter(|s| part(s.garment.slot) && s.garment.bits & blocked == 0 && !given.contains(&s.garment.item) && s.ready()) {
            consider(&s.garment, s.ty, s.owner);
        }
    }
    out.sort_unstable_by_key(|c| (c.0, c.1, c.2.item));
    // The user's order: the exposure level allowed, never otherwise (all of `out` is); then
    // variety, a model nobody around wears yet; then the setting and the rest of what is alike.
    // So the closest sorts, levels and settings join one after another until enough models
    // among them are worn by nobody around (`VARIETY`): shorts blocked at the beach, beach
    // skirts and dresses before long trousers, and clothes of a near setting before the same
    // few on everybody. Clothes of a setting of their own (uniforms, nightwear) only when there is
    // nothing else at all.
    let wearers = |c: &Choice| ask.worn.models.get(&c.garment.family).copied().unwrap_or(0);
    let mut unworn: HashSet<u16, std::hash::BuildHasherDefault<stock::Mix>> = HashSet::default();
    let mut near = 0;
    while near < out.len() {
        let order = out[near].0;
        if near > 0 && (style::unfit(order) || unworn.len() >= VARIETY) {
            break;
        }
        let from = near;
        near += out[near..].iter().take_while(|c| c.0 == order).count();
        unworn.extend(out[from..near].iter().filter(|c| wearers(&c.2) == 0).map(|c| c.2.garment.family));
    }
    // Clothes of their own kind of person come first among those, so that they fit who that is
    // and where; the fewer models of those nobody around wears, the more of those people take
    // the next, or they would all look the same.
    let mut models: [HashSet<u16>; 2] = Default::default();
    for c in &out[..near] {
        if wearers(&c.2) == 0 && c.3 < 2 {
            models[1].insert(c.2.garment.family);
            if c.3 == 0 {
                models[0].insert(c.2.garment.family);
            }
        }
    }
    let lead = (0..2).find(|&t| draw(ask.seed ^ (t as u64 + 1) << 40, FEW) < models[t].len() as u64).unwrap_or(2) as u8;
    // A model first, then its colour: so many colours of one model do not crowd out the others.
    // The same sort as asked counts double: it wins as long as there is variety.
    let model = |c: &Choice, order: u32| {
        let f = u32::from(c.garment.family) | 1 << 20;
        let n = 1 + u64::from(order & 3 == 0);
        (0..n).map(|k| wide(ask.seed ^ k << 40, f)).min().unwrap_or(0)
    };
    // Then never the very garment (model and colour) somebody around wears while any other is there;
    // then the fewest wearers of the model; then the model given least this session; then the
    // closest level and setting; then their own kind of person; then each one's own draw.
    let given = USED.lock().ok();
    let used = |c: &Choice| given.as_ref().map_or(0, |u| u.get(&used_key(&c.garment)).copied().unwrap_or(0));
    // The exposure level first: what shows nothing the garment asked for covered (a covered chest
    // stays covered). A naked half is given its level by `step` instead.
    let more = |c: &Choice| if step.is_some() { 0 } else { (c.garment.bits & !want.bits).count_ones() };
    out[..near].sort_by_cached_key(|c| {
        (more(&c.2), ask.worn.items.contains_key(&c.2.item), wearers(&c.2), used(&c.2), c.0 >> 2, c.3.max(lead), model(&c.2, c.0), wide(ask.seed, c.2.item))
    });
    drop(given);
    let list = out.into_iter().take(ask.limit).enumerate();
    list.map(|(i, (order, _, c, _))| Choice { score: if i < near { i as u32 } else { (order + 1) * 64 + i as u32 }, ..c }).collect()
}
/// So many models of one's own kind of person are enough for all of them.
const FEW: u64 = 3;
/// Models nobody around wears that the closest clothes must hold before no further ones join.
const VARIETY: usize = 8;
/// A character's own steady draw, below `n`.
pub(crate) fn draw(seed: u64, n: u64) -> u64 {
    wide(seed, 0x9e37_79b9) % n
}
fn wide(seed: u64, item: u32) -> u64 {
    let mut z = seed.rotate_left(17) ^ (item as u64).wrapping_mul(0xd6e8_feb8_6659_fd93);
    z = (z ^ (z >> 32)).wrapping_mul(0xd6e8_feb8_6659_fd93);
    z ^ (z >> 29)
}

// ---------------------------------------------------------------- logs, written off-thread
static UNKNOWN: LazyLock<Mutex<HashMap<u32, (u8, u8, u32, u32)>>> = LazyLock::new(Default::default);
static UNKNOWN_DIRTY: AtomicUsize = AtomicUsize::new(0);
/// A garment worn in game that the catalog has no measurement for: it is treated as covering
/// nothing (so its half is replaced when that is blocked) and listed for the next catalog.
pub(crate) fn unknown(item: u32, slot: u8, sex: u8, set: u32) {
    if let Ok(mut m) = UNKNOWN.try_lock() {
        if m.len() >= 4096 && !m.contains_key(&item) {
            return;
        }
        let e = m.entry(item).or_insert((slot, sex, set, 0));
        e.3 = e.3.saturating_add(1);
        UNKNOWN_DIRTY.fetch_add(1, Relaxed);
    }
}
pub(crate) fn unknown_count() -> usize {
    UNKNOWN.try_lock().map(|m| m.len()).unwrap_or(0)
}

static EVENTS: Mutex<VecDeque<String>> = Mutex::new(VecDeque::new());
static LOGGED: LazyLock<Mutex<HashSet<(u32, u32, u32)>>> = LazyLock::new(Default::default);
/// One line per preset and policy (the first time), built only when it will be kept.
pub(crate) fn event(set: u32, id: u32, mask: u32, line: impl FnOnce() -> String) {
    if !crate::FULL_LOG {
        return;
    }
    let Ok(mut seen) = LOGGED.try_lock() else {
        return;
    };
    if seen.len() >= 20000 || !seen.insert((set, id, mask)) {
        return;
    }
    drop(seen);
    if let Ok(mut q) = EVENTS.try_lock() {
        if q.len() < 512 {
            q.push_back(format!("{} {}", &crate::now_text()[11..], line()));
        }
    }
}

/// Names of the filter bits shown, for the log.
pub(crate) fn bit_names(sex: u8, bits: u32) -> String {
    let mut names = Vec::new();
    for r in 0..11 {
        if let Some(b) = catalog::region_bit(sex, r) {
            if bits >> b & 1 != 0 {
                names.push(catalog::REGIONS[r]);
            }
        }
    }
    for (b, n) in [
        (catalog::BRA_W, "bra_level"),
        (catalog::BRIEFS_W, "underwear_level"),
        (catalog::BRIEFS_M, "underwear_level"),
    ] {
        if bits & b != 0 {
            names.push(n);
        }
    }
    names.join(",")
}

/// Once a second off the game's thread: the event lines and the unknown-garment list.
pub(crate) fn flush() {
    let Some(dll) = crate::SELF_PATH.get() else {
        return;
    };
    let lines: Vec<String> = EVENTS
        .lock()
        .map(|mut q| q.drain(..).collect())
        .unwrap_or_default();
    if !lines.is_empty() {
        let file = dll.with_file_name("clothing-events.log");
        if std::fs::metadata(&file).is_ok_and(|m| m.len() > 2 * 1024 * 1024) {
            let _ = std::fs::rename(&file, file.with_extension("log.old"));
        }
        if let Ok(mut f) = std::fs::OpenOptions::new()
            .create(true)
            .append(true)
            .open(&file)
        {
            static HEADED: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);
            if !HEADED.swap(true, Relaxed) {
                let _ = writeln!(
                    f,
                    "--- session {} (pid {}), Content Filter {}",
                    crate::now_text(),
                    std::process::id(),
                    crate::VERSION
                );
            }
            for l in lines {
                let _ = writeln!(f, "{l}");
            }
        }
    }
    if UNKNOWN_DIRTY.swap(0, Relaxed) != 0 {
        let rows: Vec<(u32, (u8, u8, u32, u32))> = UNKNOWN
            .lock()
            .map(|m| m.iter().map(|(k, v)| (*k, *v)).collect())
            .unwrap_or_default();
        let mut text = String::from("item,slot,sex,first_set,seen\r\n");
        let mut rows = rows;
        rows.sort_by_key(|r| std::cmp::Reverse(r.1 .3));
        for (item, (slot, sex, set, n)) in rows {
            text.push_str(&format!(
                "{item:08x},{slot},{},{set:08x},{n}\r\n",
                match sex {
                    1 => "F",
                    2 => "M",
                    _ => "?",
                }
            ));
        }
        let _ = std::fs::write(dll.with_file_name("unknown-garments.csv"), text);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    static NOBODY: LazyLock<stock::Others> = LazyLock::new(stock::Others::default);
    #[allow(clippy::too_many_arguments)]
    fn ask<'a>(side: Side, blocked: u32, want: &'a Want, worn_now: &'a [u32], seed: u64, extra: &'a [(u32, u32, u32)], limit: usize) -> Ask<'a> {
        Ask { side, sex: 1, blocked, want, worn_now, seed, extra, limit, everyone: true, step: None, layer: None, hides: false, worn: &NOBODY, folk: Folk::default() }
    }
    #[test]
    fn a_model_somebody_wears_comes_last() {
        let g = find(1, |g| g.slot == 3 && g.bits == 0x10);
        let want = Want::like(&g);
        stock::TEST.set(Some(|_| true));
        let list = |worn: &stock::Others| rank(&Ask { worn, ..ask(Side::Upper, !0x10 & 0x7f_ffff, &want, &[], 7, &[], 1) })[0].garment;
        // Forty people in a row, each one a model none of the others wears (not only another colour).
        let mut worn = stock::Others::default();
        for _ in 0..40 {
            let g = list(&worn);
            assert!(worn.models.insert(g.family, 1).is_none(), "the same model twice");
        }
        // While the stock is being filled: only what the game knows.
        stock::TEST.set(Some(|i| i % 97 == 0));
        let now = rank(&ask(Side::Upper, !0x10 & 0x7f_ffff, &want, &[], 7, &[], 50));
        assert!(!now.is_empty() && now.iter().all(|c| stock::ready(c.item)));
        stock::TEST.set(None);
    }
    #[test]
    fn a_model_given_before_is_less_recommended() {
        let _alone = stock::alone();
        let g = find(1, |g| g.slot == 3 && g.bits == 0x10);
        let want = Want::like(&g);
        stock::TEST.set(Some(|_| true));
        let first = || rank(&ask(Side::Upper, !0x10 & 0x7f_ffff, &want, &[], 11, &[], 1))[0].garment;
        let a = first();
        // Given far more often than other tests running alongside give anything.
        (0..1000).for_each(|_| given(&a));
        let b = first();
        assert_ne!(used_key(&a), used_key(&b), "{:08x} came back", a.item);
        assert_eq!(b.bits & !want.bits, 0, "the level still comes first");
        stock::TEST.set(None);
    }
    fn find(sex: u8, f: impl Fn(&Garment) -> bool) -> Garment {
        (0..catalog::count())
            .filter_map(|i| {
                // Rows are read through the public lookup to stay on the same path.
                let item = u32::from_le_bytes(
                    include_bytes!("garments.bin")[i * 32..i * 32 + 4].try_into().unwrap(),
                );
                catalog::garment(item)
            })
            .find(|g| g.sex == sex && g.flags & catalog::KNOWN != 0 && f(g))
            .expect("garment")
    }
    #[test]
    fn near_candidates_are_drawn_per_character() {
        // Many equally close garments: different seeds pick different first choices.
        let g = find(1, |g| g.slot == 3 && g.bits == 0x10);
        let extra: Vec<(u32, u32, u32)> = (0..catalog::count())
            .filter_map(|i| {
                let item = u32::from_le_bytes(include_bytes!("garments.bin")[i * 32..i * 32 + 4].try_into().unwrap());
                catalog::garment(item).filter(|x| x.sex == 1 && x.slot == 3 && x.bits == 0x10 && x.flags & catalog::KNOWN != 0).map(|_| (item, 1, 1))
            })
            .collect();
        assert!(extra.len() > 10);
        let firsts: HashSet<u32> = (0..40u64)
            .map(|seed| rank(&ask(Side::Upper, !0x10 & 0x7f_ffff, &Want::like(&g), &[], seed * 7919, &extra, 1))[0].item)
            .collect();
        assert!(firsts.len() >= 5, "only {} different first choices", firsts.len());
    }

    #[test]
    fn the_ladder_goes_one_level_down() {
        // Women, thighs blocked (bits 3 and 5), knees allowed: from denim hot pants the
        // nearest allowed is knee length, not long trousers.
        let blocked = (1 << 3) | (1 << 5);
        let hot = find(1, |g| g.slot == 5 && g.exposure[9] > 80);
        let knee = find(1, |g| side_of(g.slot) == Some(Side::Lower) && g.bits & blocked == 0 && g.exposure[10] > 60 && g.exposure[9] < 5);
        let long = find(1, |g| g.slot == 4 && g.bits == 0 && g.exposure[10] < 5);
        let wanted = hot.exposure;
        let d_knee = distance(Side::Lower, &wanted, &knee);
        let d_long = distance(Side::Lower, &wanted, &long);
        assert!(d_knee < d_long, "knee {d_knee} long {d_long}");
        let gap = |g: &Garment| style::level_gap(Side::Lower, 1, hot.bits, g.bits);
        assert!(gap(&hot) < gap(&knee) && gap(&knee) < gap(&long));
    }
    #[test]
    fn ranking_keeps_side_sex_and_policy() {
        let blocked = 1 << 1; // women's stomach
        let crop = find(1, |g| g.slot == 1 && g.bits & 2 != 0);
        let got = rank(&ask(Side::Upper, blocked, &Want::like(&crop), &[crop.item], 1, &[], 500));
        assert!(got.len() == 500);
        assert!(got.iter().all(|c| c.item != crop.item && side_of(c.garment.slot) == Some(Side::Upper) && c.garment.measured_for(1) && c.garment.bits & blocked == 0));
    }
}
