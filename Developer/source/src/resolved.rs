// Temporary builder layout for 1.0.2.1. Records and the associated tree are
// local to the current resolution. No edits to the source asset or actor.
//
// 1.7.3: the decision is taken on the garments the game actually resolved (nested groups
// included), with the measured catalog: all opaque layers together decide what shows. Only
// the half that shows something blocked is replaced, by the closest allowed garment one level
// down (ladder.rs). A garment without a measurement counts as covering nothing.
use super::catalog;
use super::rules;
use super::folk::Folk;
use super::ladder::{self, Choice, Side};
use super::style::{self, Want};
#[cfg(test)]
thread_local! {
    /// The garments given by the last decision of this thread.
    static LAST_GIVEN: std::cell::RefCell<Vec<u32>> = const { std::cell::RefCell::new(Vec::new()) };
}
static NATIVE_FAIL: AtomicUsize = AtomicUsize::new(0);
static CHECK_FAIL: AtomicUsize = AtomicUsize::new(0);
/// Given pieces worn plainly because this outfit does not allow their way of wearing.
static PLAIN: AtomicUsize = AtomicUsize::new(0);
/// Finished lists put aside because the game's check would have taken something off that matters.
static WOULD_FALL: AtomicUsize = AtomicUsize::new(0);
static CLEAN: AtomicUsize = AtomicUsize::new(0);
static FILTERED: AtomicUsize = AtomicUsize::new(0);
static NO_OPTION: AtomicUsize = AtomicUsize::new(0);
pub(super) fn details() -> String {
    #[cfg(feature = "full-log")]
    let proof = proof::details();
    #[cfg(not(feature = "full-log"))]
    let proof = "";
    format!(
        "clean={} violating={} no_allowed_option={} component_refusals={} validation_failures={} would_fall={} given_plain={} unknown_garments={} {} {proof}",
        CLEAN.load(Relaxed),
        FILTERED.load(Relaxed),
        NO_OPTION.load(Relaxed),
        NATIVE_FAIL.load(Relaxed),
        CHECK_FAIL.load(Relaxed),
        WOULD_FALL.load(Relaxed),
        PLAIN.load(Relaxed),
        ladder::unknown_count(),
        super::stock::details(),
    )
}
const RESOLVE: usize = 0x27765c0;
const PROLOGUE: [u8; 8] = [0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41];
type Item = [u8; 24];
type Node = [u8; 8];
#[repr(C)]
#[derive(Clone, Copy, Default)]
struct List {
    cap: u32,
    len: u32,
    ptr: usize,
}
#[repr(C)]
#[derive(Clone, Copy, Default)]
struct Context {
    items: List,
    groups: List,
    tree: List,
    id: u32,
    set: u32,
    root: u32,
    variant: u32,
}
#[derive(Clone, Copy)]
struct Pending {
    sp: usize,
    ctx: usize,
    id: u32,
    set: u32,
    /// The wardrobe owner's kind when the preset is indexed (sex in the low bits), else 0.
    kind: u8,
    filing: u32,
    /// The preset's exposure in the wardrobe tables (refresh bookkeeping only).
    bits: usize,
    mask: usize,
    /// Where the one the outfit is built for stands.
    place: Option<super::stock::Place>,
}
/// What a merge replaces.
#[derive(Clone, Copy)]
struct Swap {
    set: u32,
    upper: bool,
    lower: bool,
    /// Only this layer, not the whole half.
    layer: Option<u32>,
}
impl Swap {
    fn takes(&self, item: u32, slot: u8) -> bool {
        self.layer.map_or_else(|| replace(slot, self.upper, self.lower), |l| l == item)
    }
}
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
enum Outcome {
    /// Nothing that shows is blocked: the game's own build stays.
    Clean,
    Changed,
    /// Something blocked shows and no allowed replacement resolved yet.
    Unresolved,
}
thread_local! {static ACTIVE:Cell<Option<Pending>>=const{Cell::new(None)};}
unsafe extern "C" fn enter(r: *mut Regs, ctx: usize, _: usize) {
    let _spent = crate::spent::on(crate::spent::LIST);
    if ACTIVE.with(Cell::get).is_some() {
        return;
    }
    let saved = unsafe { std::ptr::addr_of!((*r).ret) };
    let count = unsafe { saved.read() } as usize;
    if !(2..=MAX).contains(&count) {
        return;
    }
    let mut info = [0; 40];
    if !mem::bytes(ctx.wrapping_add(0x14), &mut info) || word(&info, 0) != 1 {
        return;
    }
    let id = word(&info, 28);
    let set = word(&info, 32);
    if id == 0 || set == 0 {
        return;
    }
    // The game caches by wardrobe and preset. Invalidate the last observation
    // even when a stock outfit is being resolved with the filter switched off.
    super::refresh::invalidate(set, id);
    let mask = settings::rules();
    if mask == 0 || settings::restore() {
        return;
    }
    SEEN.fetch_add(1, Relaxed);
    let (kind, filing, bits) = super::INDEX
        .read()
        .ok()
        .and_then(|i| i.sources.get(&(set, id)).map(|s| (s.kind, s.filing, s.bits)))
        .unwrap_or((0, 0, 0));
    if kind & 3 != 0 && !super::enabled(kind) {
        KEPT.fetch_add(1, Relaxed);
        return;
    }
    if kind & 3 == 0 {
        // Not in the wardrobe index (story and composed looks among them): judged by
        // its garments, as story outfits.
        UNKNOWN.fetch_add(1, Relaxed);
        if !settings::story() {
            return;
        }
    }
    ACTIVE.with(|a| {
        a.set(Some(Pending {
            sp: saved as usize + 16,
            ctx,
            id,
            set,
            kind,
            filing,
            bits,
            mask,
            place: None,
        }))
    });
}
// A one-piece or a dress cannot be removed one half at a time. Preserve
// independent layers, and add any coverage that removal would take away.
fn complete_layers(present: u32, sides: (bool, bool)) -> (bool, bool) {
    let has = |i: u32| present & (1u32 << i) != 0;
    if sides == (false, false) {
        return sides;
    }
    if has(7) {
        return (true, true);
    }
    if !(has(12) || has(13) || has(16) || has(17)) {
        return sides;
    }
    let top = has(1) || has(2) || has(3);
    let bottom = has(4) || has(5) || has(6) || has(11);
    (sides.0 || !top, sides.1 || !bottom)
}
type Resolve = unsafe extern "C" fn(*mut Context, u32, u32, u32, u32, u8, u64) -> u8;

#[derive(Default)]
struct Approved {
    items: [Item; 2],
    nodes: [Node; 2],
    n: usize,
    variant: u32,
}
// Run the native resolver on isolated, fixed-size output lists. Each call appends at most
// one record. The garment keeps its own record type and owning group.
fn resolve_items(
    c: &Context,
    plan: &[Option<Choice>; 2],
    lib: u32,
    flag: u8,
    resolve: Resolve,
) -> Result<Approved, u32> {
    let mut out = Approved::default();
    let mut local = Context {
        root: c.root,
        variant: c.variant,
        items: List {
            cap: 2,
            len: 0,
            ptr: out.items.as_mut_ptr() as usize,
        },
        tree: List {
            cap: 2,
            len: 0,
            ptr: out.nodes.as_mut_ptr() as usize,
        },
        ..Default::default()
    };
    for ch in plan.iter().flatten() {
        let i = out.n;
        // The outfit itself owns what it is given. A piece still owned by the outfit it was
        // seen in is another outfit laid over this one: the game then takes off whatever it
        // overlaps (the bra under a given top, the top over given high-waisted trousers).
        // A way of wearing this outfit does not allow is worn plainly when that shows no more.
        let plain = (ch.ty != COMMON)
            .then(|| catalog::worn(ch.item, COMMON))
            .flatten()
            .filter(|g| g.bits & !ch.garment.bits == 0 && g.exposure.iter().zip(&ch.garment.exposure).all(|(a, b)| a <= b))
            .map(|_| COMMON);
        let Some(ty) = [Some(ch.ty), plain]
            .into_iter()
            .flatten()
            .find(|&ty| unsafe { resolve(&mut local, lib, ch.item, ty, c.set, flag, 0) } != 0)
        else {
            NATIVE_FAIL.fetch_add(1, Relaxed);
            return Err(ch.item);
        };
        if ty != ch.ty {
            PLAIN.fetch_add(1, Relaxed);
        }
        let row = &out.items[i];
        let node = &out.nodes[i];
        if local.items.len as usize != i + 1
            || local.tree.len as usize != i + 1
            || word(row, 0) != ch.item
            || word(row, 4) != ty
            || word(row, 16) != c.set
            // Locked to the outfit, when that is made to be worn whole (`rules::leaves`).
            || row[21] > 1
            || node[0] != 4
            || node[3] as usize != i
            || word(node, 4) != ch.item
        {
            CHECK_FAIL.fetch_add(1, Relaxed);
            return Err(ch.item);
        }
        out.n += 1;
    }
    out.variant = local.variant;
    if out.n != 0 { Ok(out) } else { Err(0) }
}
/// Takes the pieces off that the swap takes, wherever in the outfit's tree they are, and puts the
/// approved ones at its end, as members of the outfit itself: there they stay on over everything
/// else, whatever group the old ones were in. New numbers of rows, nodes and members of the outfit.
fn merge(
    items: &mut [Item],
    nodes: &mut [Node],
    n: usize,
    m: usize,
    count: usize,
    p: &Swap,
    approved: &Approved,
) -> Option<(usize, usize, u8)> {
    if n > items.len().min(256) || m > nodes.len() || m < 2 || word(&nodes[1], 4) != p.set || approved.n > 2 {
        return None;
    }
    let leaves = rules::leaves(&nodes[..m], n, count)?;
    if leaves.iter().zip(items.iter()).any(|(l, row)| word(&nodes[l.node], 4) != word(row, 0)) {
        return None;
    }
    let mut children = count;
    let mut gone = [false; 256];
    for (i, leaf) in leaves.iter().enumerate() {
        if !p.takes(word(&items[i], 0), slot_of(&items[i])) {
            continue;
        }
        gone[i] = true;
        if leaf.parent == rules::OUTFIT {
            children -= 1;
        } else {
            let group = &mut nodes[leaf.parent];
            group[1] -= 1;
            if group[1] == 0 {
                // As the game leaves a group when its last piece is taken off.
                group[2] |= 1;
            }
        }
    }
    let kept = n - gone[..n].iter().filter(|g| **g).count();
    let nodes_kept = m - (n - kept);
    children += approved.n;
    if kept + approved.n > items.len().min(256) || nodes_kept + approved.n > nodes.len() || children > 255 {
        return None;
    }
    let (mut row, mut j) = (0, 0);
    for i in 0..m {
        let mut x = nodes[i];
        if x[0] == 4 {
            let k = x[3] as usize;
            if gone[k] {
                continue;
            }
            items[row] = items[k];
            x[3] = row as u8;
            row += 1;
        }
        nodes[j] = x;
        j += 1;
    }
    for k in 0..approved.n {
        items[row] = approved.items[k];
        nodes[j] = approved.nodes[k];
        nodes[j][3] = row as u8;
        row += 1;
        j += 1;
    }
    Some((row, j, children as u8))
}
/// A resolved row's garment slot: by its record (item, type), else by the catalog.
fn slot_of(row: &Item) -> u8 {
    let (item, ty) = (word(row, 0), word(row, 4));
    match part((item, ty)) {
        0 => catalog::garment(item).map_or(0, |g| g.slot),
        s => s,
    }
}

/// Where the one stands whom the outfit is being built for: the game notes it in the outfit's
/// record (+0x3ec), for the order of loading. None: built for nobody in particular (looks put
/// together, clothes loaded ahead). `sp`: the stack where the list is resolved; the build's own
/// frame above it holds the record.
fn place(sp: usize) -> Option<super::stock::Place> {
    let record = mem::u64(sp + 0x49f0)?;
    if mem::u64(sp + 0x4a18)? != super::super::at(0x279_5d41) as u64 || mem::u64(sp + 0x49d8)? != record + 0x78 {
        return None;
    }
    let mut b = [0u8; 12];
    if !mem::bytes(record as usize + 0x3ec, &mut b) {
        return None;
    }
    let p = [0, 4, 8].map(|i| f32::from_bits(word(&b, i)));
    (p.iter().all(|v| v.abs() < 1e6) && p != [0.0; 3]).then_some(p)
}

fn apply(p: &Pending, lib: u32, count: usize, saved: *mut u64) -> Option<Outcome> {
    if mem::u64(p.sp + 0x88)? != super::super::at(0x2775803) as u64 || p.ctx != p.sp + 0x170 {
        return None;
    }
    let flag = mem::u8(p.sp + 0xb0)?;
    let resolve: Resolve = unsafe { std::mem::transmute(super::super::at(RESOLVE)) };
    let p = &Pending { place: place(p.sp), ..*p };
    commit(p, lib, count, saved, flag, resolve)
}

#[derive(Clone, Copy)]
struct Worn {
    item: u32,
    slot: u8,
    garment: Option<catalog::Garment>,
    /// As the game's check of what stays on takes it: of two that do not go together, the later
    /// one stays (rules.rs).
    piece: rules::Piece,
}
impl Worn {
    /// A garment of the catalog, worn the usual way.
    #[cfg(test)]
    fn plain((at, g): (usize, catalog::Garment)) -> Worn {
        Worn { item: g.item, slot: g.slot, garment: Some(g), piece: rules::Piece { kind: rules::kind(g.item, COMMON), at, group: None } }
    }
}

/// The body the outfit is for: the wardrobe owner's when indexed, else most of its garments'.
fn body(kind: u8, worn: &[Worn], items: &[Item]) -> u8 {
    match kind & 3 {
        1 => 1,
        2 => 2,
        _ => {
            let (mut f, mut m) = (0, 0);
            for w in worn {
                match w.garment.map(|g| g.sex) {
                    Some(1) => f += 1,
                    Some(2) => m += 1,
                    _ => {}
                }
            }
            match f.cmp(&m) {
                std::cmp::Ordering::Greater => 1,
                std::cmp::Ordering::Less => 2,
                std::cmp::Ordering::Equal => by_anatomy(items),
            }
        }
    }
}
/// The sex of an outfit whose clothes do not tell it (none at all, most often): by the body
/// parts in it that only one sex has. 0 when there are too few of them for a whole body, as in
/// a list with only hair or a hat.
fn by_anatomy(items: &[Item]) -> u8 {
    static PARTS: std::sync::LazyLock<std::collections::HashMap<u32, u8>> = std::sync::LazyLock::new(|| {
        let mut sex = 1;
        let mut out = std::collections::HashMap::new();
        for i in include_bytes!("anatomy.bin").chunks_exact(4).map(|b| word(b, 0)) {
            if i == 0 { sex = 2 } else { out.insert(i, sex); }
        }
        out
    });
    let (mut f, mut m) = (0, 0);
    for row in items {
        match PARTS.get(&word(row, 0)) {
            Some(1) => f += 1,
            Some(_) => m += 1,
            None => {}
        }
    }
    match (f, m) {
        _ if f + m < 7 => 0,
        _ if f > m => 1,
        _ if m > f => 2,
        _ => 0,
    }
}

/// Options the outfit's own structure turned down before the rest are skipped: that does not
/// depend on the garment.
const MOST_UNFIT: usize = 8;
/// Different dresses that make a crowd varied enough.
const DRESSES: u64 = 6;
/// Replacements asked of the game for one outfit, at most.
const MOST_TRIES: usize = 200;
/// What the game asked for on a side: the setting, the sort and the exposure of the garment
/// that comes off there (the clothes over the underwear, the most revealing of them), else of
/// what stays; the rest of the outfit completes the setting.
fn wanted(side: Side, worn: &[Worn], removed: &[u32], exposure: [u8; 11], bits: u32) -> Want {
    let on_side = |w: &&Worn| match side {
        Side::Upper => matches!(w.slot, 1..=3 | 7 | 8 | 12..=14 | 16),
        Side::Lower => matches!(w.slot, 4..=7 | 9 | 11..=13 | 15..=17),
        Side::Full => matches!(w.slot, 1..=9 | 11..=17),
    };
    let under = |g: &catalog::Garment| matches!(g.slot, 8 | 9 | 14 | 15);
    let reveal = |g: &catalog::Garment| g.exposure.iter().map(|&e| e.min(100) as u32).sum::<u32>();
    let pick = |want_removed: bool| {
        worn.iter()
            .filter(on_side)
            .filter(|w| removed.contains(&w.item) == want_removed)
            .filter_map(|w| w.garment)
            .filter(|g| g.context != 0)
            .max_by_key(|g| (!under(g), reveal(g)))
    };
    let piece = pick(true).or_else(|| pick(false));
    // The other clothes that show: underwear only where nothing is worn over it.
    let half = |slot: u8| match slot {
        1..=3 | 8 | 14 => 1u8,
        4..=6 | 9 | 11 | 15 => 2,
        7 | 12 | 13 | 16 | 17 => 3,
        _ => 0,
    };
    let clothed = worn.iter().filter_map(|w| w.garment).filter(|g| !under(g)).fold(0, |a, g| a | half(g.slot));
    let rest: Vec<catalog::Garment> = worn
        .iter()
        .filter_map(|w| w.garment)
        .filter(|g| g.context != 0 && Some(g.item) != piece.map(|p| p.item) && !(under(g) && half(g.slot) & !clothed == 0))
        .collect();
    style::want(piece.as_ref(), &rest, exposure, bits)
}

type Plan = [Option<Choice>; 2];
fn items_of(plan: &Plan) -> [u32; 2] {
    plan.map(|c| c.map_or(0, |c| c.item))
}
/// What to take off, and what stays.
struct Round {
    upper: bool,
    lower: bool,
    /// Only this layer, not the whole half.
    layer: Option<Worn>,
    off: Vec<u32>,
    kept: catalog::Layers,
    /// The pieces that stay, each judged again against what is given.
    stays: Vec<Worn>,
    /// Everything that stays, in the outfit's order; which garment each is, if one.
    list: Vec<rules::Piece>,
    garments: Vec<Option<usize>>,
}
/// What a plan leaves on the character once the game has checked the outfit.
struct After {
    /// Everything that shows.
    bits: u32,
    /// Bits bare only because the game takes kept pieces off for the plan.
    revealed: u32,
    /// Kept pieces the game takes off: garments but bras and briefs, and whatever else is worn
    /// (a bag, a belt).
    lost: usize,
}
/// An outfit that shows something blocked, with all that decides its replacement.
struct Case {
    /// The game's own lists of what does not stay on together.
    lists: std::sync::Arc<rules::Lists>,
    /// The other pieces of the outfit (hair, shoes, bags...).
    rest: Vec<rules::Piece>,
    set: u32,
    sex: u8,
    blocked: u32,
    worn: Vec<Worn>,
    present: u32,
    cover: catalog::Layers,
    /// The halves that show something blocked.
    first: (bool, bool),
    player: Option<usize>,
    own: Vec<(u32, u32, u32)>,
    own_bare: Vec<(u32, u32, u32)>,
    bare: bool,
    steps: [Option<ladder::Step>; 2],
    seed: u64,
    /// What others in the world wear.
    others: super::stock::Others,
    /// The kind of person who wears it.
    folk: Folk,
    /// The nude lower body is hidden (or there is none), and must stay so.
    hidden: bool,
    /// By none of the garments: by something the mod never takes off.
    rest_hides: bool,
}
/// What each outfit got, by its seed and the filters: the same character keeps its clothes
/// when the game builds the outfit again. (round, garments)
static GIVEN: LazyLock<std::sync::Mutex<HashMap<(u64, u32), (usize, [u32; 2])>>> = LazyLock::new(Default::default);
pub(super) fn reset() {
    if let Ok(mut g) = GIVEN.lock() {
        g.clear();
    }
}

/// Everything worn, all layers together: which blocked bits show, and which garments are there.
fn judge(worn: &[Worn], sex: u8, blocked: u32, mut unknown: impl FnMut(&Worn)) -> (catalog::Layers, u32, u32) {
    let mut cover = catalog::Layers::new();
    let mut present = 0u32;
    for w in worn {
        if w.slot < 32 {
            present |= 1 << w.slot;
        }
        let measured = w.garment.is_some_and(|g| cover.wear(&g, sex));
        if !measured && (1..=17).contains(&w.slot) && w.slot != 10 {
            unknown(w);
        }
    }
    let bad = cover.bits(sex) & blocked;
    (cover, present, bad)
}

impl Case {
    fn new(p: &Pending, sex: u8, worn: Vec<Worn>, rest: Vec<rules::Piece>, (cover, present, bad): (catalog::Layers, u32, u32)) -> Case {
        let blocked = (p.mask & super::sex_mask(sex)) as u32;
        let first = complete_layers(
            present,
            (
                bad as usize & super::UPPER != 0,
                bad as usize & super::LOWER != 0,
            ),
        );
        let items: Vec<u32> = worn.iter().map(|w| w.item).collect();
        // Lucia and Jason: pieces of their own wardrobe come first (see own.rs).
        let player = super::own::player_of(p.filing, &items);
        let own = player.map(super::own::own_pieces).unwrap_or_default();
        // A protagonist's composed outfit gets a new number on every rebuild: the same clothes
        // then draw the same replacement.
        let seed = match player {
            Some(i) => items.iter().fold(i as u64 + 1, |s, &w| s ^ u64::from(w).wrapping_mul(0x9e37_79b9_7f4a_7c15)),
            None => (u64::from(p.set) << 32) | u64::from(p.id),
        };
        // A naked half goes one step back, for everyone and by the levels of that half alone:
        // underwear when allowed, else the most revealing clothes that are.
        let naked = |side: Side| {
            let (shows, slots, under) = match side {
                Side::Upper => (first.0, 1u32 << 1 | 1 << 2 | 1 << 3 | 1 << 14, 1u32 << 8),
                _ => (first.1, 1 << 4 | 1 << 5 | 1 << 6 | 1 << 11 | 1 << 15, 1 << 9),
            };
            let whole = 1 << 7 | 1 << 12 | 1 << 13 | 1 << 16 | 1 << 17;
            (shows && present & (slots | whole | under) == 0).then(|| ladder::step_back(side, sex, blocked)).flatten()
        };
        let steps = [naked(Side::Upper), naked(Side::Lower)];
        let bare = steps.contains(&Some(ladder::Step::Underwear));
        Case {
            lists: rules::lists(),
            rest,
            set: p.set,
            sex,
            blocked,
            worn,
            present,
            cover,
            first,
            player,
            own,
            own_bare: player.filter(|_| bare).map(super::own::own_underwear).unwrap_or_default(),
            bare,
            steps,
            seed,
            others: super::stock::crowd::others(p.filing, p.set, p.place),
            folk: if player.is_some() { Folk::default() } else { Folk::of(p.set) },
            hidden: false,
            rest_hides: false,
        }
    }
    fn round(&self, upper: bool, lower: bool, layer: Option<Worn>) -> Round {
        let swap = Swap { set: self.set, upper, lower, layer: layer.map(|w| w.item) };
        let mut kept = catalog::Layers::new();
        let mut off = Vec::new();
        let mut stays = Vec::new();
        for w in &self.worn {
            if swap.takes(w.item, w.slot) {
                off.push(w.item);
            } else {
                if let Some(g) = w.garment {
                    kept.wear(&g, self.sex);
                }
                stays.push(*w);
            }
        }
        let mut all: Vec<(rules::Piece, Option<usize>)> = self.rest.iter().map(|r| (*r, None)).collect();
        all.extend(stays.iter().enumerate().map(|(i, w)| (w.piece, Some(i))));
        all.sort_by_key(|x| x.0.at);
        let (list, garments) = all.into_iter().unzip();
        Round { upper, lower, layer, off, kept, stays, list, garments }
    }
    /// What may come off, the least first: one of several layers, when another garment of its
    /// sort is all it takes (a long shirt for a short one, the tank top with it stays); the half that shows something blocked; both halves, when no replacement for one
    /// can be worn with what stays (a cropped top kept only by high-waisted shorts shows the
    /// stomach over any other bottom): the kept piece was blocked on its own anyway.
    fn rounds(&self) -> Vec<Round> {
        let mut out = Vec::new();
        let slots: &[u8] = match self.first {
            (true, false) => &[1, 2, 3, 14],
            (false, true) => &[4, 5, 6, 11, 15],
            _ => &[],
        };
        let mut layers: Vec<(u32, Worn)> = Vec::new();
        for w in self.worn.iter().filter(|w| slots.contains(&w.slot)) {
            let Some(g) = w.garment else { continue };
            // The layer that already covers the most of what is blocked is changed first.
            let shows = (0..11).filter(|&r| catalog::region_bit(self.sex, r).is_some_and(|b| self.blocked >> b & 1 != 0));
            layers.push((shows.map(|r| u32::from(g.exposure[r])).sum(), *w));
        }
        if layers.len() > 1 {
            layers.sort_by_key(|l| l.0);
            out.extend(layers.into_iter().map(|l| self.round(self.first.0, self.first.1, Some(l.1))));
        }
        out.push(self.round(self.first.0, self.first.1, None));
        if self.first != (true, true) {
            out.push(self.round(true, true, None));
        }
        out
    }
    /// What is on the character once the game has checked the outfit with the plan in it: the given
    /// pieces come last in the list, so a kept piece that does not go with one is taken off.
    /// None: the two given do not go together, one of them would come off.
    fn after(&self, round: &Round, plan: &Plan) -> Option<After> {
        let given = plan.iter().flatten().enumerate().map(|(k, c)| rules::Piece { kind: rules::kind(c.item, c.ty), at: 256 + k, group: None });
        let pieces: Vec<rules::Piece> = round.list.iter().copied().chain(given).collect();
        let on = self.lists.stay(&pieces);
        if on[round.list.len()..].contains(&false) {
            return None;
        }
        let (mut all, mut left) = (catalog::Layers::new(), catalog::Layers::new());
        let mut lost = 0;
        // Something must go on hiding the nude lower body: no skirt with nothing under it.
        let mut hides = plan.iter().flatten().any(|c| c.garment.flags & catalog::HIDES != 0);
        for (garment, &on) in round.garments.iter().zip(&on) {
            let w = garment.map(|i| &round.stays[i]);
            lost += usize::from(!on && !w.is_some_and(|w| (8..=9).contains(&w.slot)));
            let Some(g) = w.and_then(|w| w.garment) else { continue };
            all.wear(&g, self.sex);
            if on {
                left.wear(&g, self.sex);
                hides |= g.flags & catalog::HIDES != 0;
            }
        }
        for ch in plan.iter().flatten() {
            all.wear(&ch.garment, self.sex);
            left.wear(&ch.garment, self.sex);
        }
        if self.hidden && !self.rest_hides && !hides {
            return None;
        }
        let bits = left.bits(self.sex);
        Some(After { bits, revealed: (bits & !all.bits(self.sex)).count_ones(), lost })
    }
    /// Whether everything given stays on and nothing blocked shows.
    fn fits(&self, round: &Round, plan: &Plan) -> bool {
        self.after(round, plan).is_some_and(|a| a.bits & self.blocked == 0)
    }
    /// A given garment that is not the character's own.
    fn fresh(&self, c: &Choice) -> bool {
        !(c.owner == self.set && self.worn.iter().any(|w| w.item == c.item))
    }
    /// How often the plan's new garments were given this session (`ladder::used`).
    fn used(&self, plan: &Plan) -> u32 {
        plan.iter().flatten().filter(|c| self.fresh(c)).map(|c| ladder::used(&c.garment)).sum()
    }
    /// How much the plan repeats what others around wear: (garments, model and colour, that
    /// somebody else has on; models somebody else has on). A character's own garment given again
    /// counts for nothing.
    fn repeats(&self, plan: &Plan, others: &super::stock::Others) -> (usize, usize) {
        let new = plan.iter().flatten().filter(|c| self.fresh(c));
        new.fold((0, 0), |(same, model), c| {
            (same + usize::from(others.items.contains_key(&c.item)), model + usize::from(others.models.get(&c.garment.family).is_some_and(|&n| n > 0)))
        })
    }
    /// Allowed replacements, best first. `everyone`: anybody's clothes, not only `extra`;
    /// `bare`: underwear for a naked half; `wide`: more. Only the first `enough` are certain: going
    /// through the game's rules is the slow part.
    fn build(&self, round: &Round, extra: &[(u32, u32, u32)], everyone: bool, bare: bool, wide: bool, enough: usize) -> Vec<Plan> {
        let bare_skin = catalog::uncovered(self.sex, &self.cover.all);
        let shown = self.cover.bits(self.sex);
        // Nothing they have on already: neither what comes off nor a second one of what stays.
        let worn_now: Vec<u32> = self.worn.iter().map(|w| w.item).collect();
        // No skirt where nothing under it would hide the nude body.
        let open_below = self.hidden && !self.rest_hides && !round.stays.iter().any(|w| w.garment.is_some_and(|g| g.flags & catalog::HIDES != 0));
        let rank = |side: Side, limit: usize| {
            let step = match side {
                Side::Upper => self.steps[0],
                Side::Lower => self.steps[1],
                Side::Full => None,
            };
            let step = step.filter(|s| bare || *s != ladder::Step::Underwear);
            let mut want = wanted(side, &self.worn, &round.off, bare_skin, shown);
            let mut blocked = self.blocked;
            if let Some(g) = round.layer.and_then(|w| w.garment) {
                // It only has to cover what the others leave bare.
                blocked &= round.kept.bits(self.sex);
                (want.bits, want.exposure) = (g.bits, g.exposure);
            }
            if step == Some(ladder::Step::Underwear) {
                // Chosen as underwear, covering the back too: no thongs unasked.
                want.exposure[7] = 0;
                want.context = style::UNDERWEAR;
                want.contexts = 1 << style::UNDERWEAR;
                want.kind = if side == Side::Upper { 20 } else { 1 };
            }
            ladder::rank(&ladder::Ask {
                side,
                sex: self.sex,
                blocked,
                want: &want,
                worn_now: &worn_now,
                seed: self.seed,
                extra,
                limit,
                everyone,
                step,
                layer: round.layer.map(|w| w.slot),
                hides: open_below && side != Side::Upper,
                worn: &self.others,
                folk: self.folk,
            })
        };
        let pairs = |limit: usize| {
            let (ups, lows) = (rank(Side::Upper, limit), rank(Side::Lower, limit));
            let mut pairs: Vec<_> = ups
                .iter()
                .flat_map(|u| lows.iter().map(move |l| (u.score + l.score, *u, *l)))
                .collect();
            pairs.sort_by_key(|x| x.0);
            pairs.into_iter().map(|(_, u, l)| [Some(u), Some(l)]).collect::<Vec<Plan>>()
        };
        let single = if wide || round.layer.is_some() { 120 } else { 24 };
        let mut plans: Vec<Plan> = Vec::new();
        let mut unfit = Vec::new();
        if !bare && round.upper && round.lower && self.present & (1 << 7) != 0 {
            // A dress first becomes another dress, when one is allowed.
            // One of another setting (a nightdress for an evening dress) waits for the rest.
            let dresses = rank(Side::Full, 24);
            let take = if wide { 24 } else { 6 };
            unfit.extend(dresses.iter().filter(|f| f.unfit).take(take).map(|f| [Some(*f), None]));
            let fit: Vec<_> = dresses.iter().filter(|f| !f.unfit).map(|f| [Some(*f), None]).collect();
            // With only one or two models (in however many colours), some wear a skirt or
            // trousers with a top, or every dress in the street would become the same one.
            let models: std::collections::HashSet<u16> = fit.iter().filter_map(|p| p[0]).map(|c| c.garment.family).collect();
            let fit = fit.into_iter().take(take);
            if ladder::draw(self.seed, DRESSES) < models.len() as u64 {
                plans.extend(fit);
            } else {
                unfit.splice(0..0, fit);
            }
        }
        match (round.upper, round.lower) {
            (true, true) => plans.extend(pairs(if wide { 24 } else { 6 })),
            (true, false) => plans.extend(rank(Side::Upper, single).into_iter().map(|u| [Some(u), None])),
            (false, true) => plans.extend(rank(Side::Lower, single).into_iter().map(|l| [Some(l), None])),
            _ => {}
        }
        plans.extend(unfit);
        let mut ranked = self.judged(round, plans, enough);
        // None of the closest tops goes with any of the closest bottoms: further ones, and at last
        // every one there is, until some do. Nobody stays as they were while any pair can be worn.
        if wide && round.upper && round.lower && ranked.is_empty() {
            ranked = [96, usize::MAX].into_iter().find_map(|limit| {
                let more: Vec<Plan> = pairs(limit).into_iter().filter(|x| self.fits(round, x)).take(24).collect();
                (!more.is_empty()).then(|| self.judged(round, more, enough))
            }).unwrap_or_default();
        }
        ranked
    }
    /// Only what stays on and shows nothing blocked. Then the user's order: the exposure level
    /// (nothing bare that the outfit covered, once the game takes off what does not go with
    /// the new pieces); then variety (nothing somebody around wears); then everything
    /// else they wear stays on; then what was given least, and the closest sort and setting.
    fn judged(&self, round: &Round, plans: Vec<Plan>, enough: usize) -> Vec<Plan> {
        let mut plans: Vec<_> = plans.into_iter().map(|x| ((self.repeats(&x, &self.others), self.used(&x)), x)).collect();
        plans.sort_by_key(|x| x.0);
        let mut ranked = Vec::new();
        // Those that take nothing off and uncover nothing come in their final order already.
        let mut certain = 0;
        for (((same, model), used), x) in plans {
            let Some(a) = self.after(round, &x).filter(|a| a.bits & self.blocked == 0) else { continue };
            ranked.push(((a.revealed, same, model, a.lost, used), x));
            certain += usize::from((a.revealed, a.lost) == (0, 0));
            if certain >= enough {
                break;
            }
        }
        ranked.sort_by_key(|x| x.0);
        ranked.into_iter().map(|x| x.1).collect()
    }
    /// The replacements to try, best first: at most 24.
    fn plans(&self, round: &Round, enough: usize) -> Vec<Plan> {
        let mut plans: Vec<Plan> = Vec::new();
        let add = |plans: &mut Vec<Plan>, more: Vec<Plan>| {
            for x in more {
                if !plans.iter().any(|y| items_of(y) == items_of(&x)) {
                    plans.push(x);
                }
            }
        };
        if self.bare && round.layer.is_none() {
            // Theirs first, then anyone's; at most half the tries, clothes stay the fallback.
            let mut theirs = self.own_bare.clone();
            theirs.extend_from_slice(&self.own);
            if self.player.is_some() {
                plans = self.build(round, &theirs, false, true, false, enough);
            }
            plans.truncate(4);
            add(&mut plans, self.build(round, &theirs, true, true, false, enough));
            plans.truncate(8);
        }
        if self.player.is_some() {
            // At most a third of the tries: when none of theirs can be worn, others still can.
            plans.extend(self.build(round, &self.own, false, false, false, enough).into_iter().take(8));
        }
        add(&mut plans, self.build(round, &self.own, true, false, false, enough));
        plans.truncate(24);
        plans
    }
    /// A garment of the stock, or one of a protagonist's own, by its item.
    fn choice(&self, item: u32) -> Option<Choice> {
        let own = self.own.iter().chain(&self.own_bare);
        let (item, ty, owner) = own.copied().find(|o| o.0 == item).or_else(|| super::stock::piece(item))?;
        Some(Choice { item, ty, owner, garment: catalog::worn(item, ty)?, score: 0, unfit: false })
    }
    /// The best replacement there is: what this character already got, else
    /// the first of the first round that has any.
    fn best(&self, rounds: &[Round]) -> Option<(usize, Plan)> {
        let given = GIVEN.lock().ok().and_then(|g| g.get(&(self.seed, self.blocked)).copied());
        let before = given.and_then(|(k, items)| {
            let plan = items.map(|i| if i == 0 { None } else { self.choice(i) });
            let whole = plan.iter().zip(items).all(|(c, i)| c.map_or(i == 0, |c| super::stock::ready(c.item)));
            let round = rounds.get(k).filter(|_| whole)?;
            self.fits(round, &plan).then(|| ((k, plan), self.repeats(&plan, &self.others)))
        });
        if let Some((plan, (0, 0))) = before {
            return Some(plan);
        }
        // What was made ready for this very outfit comes first.
        let firm = self.list().is_some_and(|l| l.uniform || l.poor);
        let ready = self.ready(rounds, false).into_iter().next();
        if let Some(new) = ready.as_ref().filter(|x| firm || self.repeats(&x.1, &self.others).0 == 0) {
            return match before {
                Some((old, n)) if self.repeats(&new.1, &self.others) >= n => Some(old),
                _ => ready,
            };
        }
        // All there is is looked through before an allowed garment is taken off too.
        let wide = |r: &Round| self.build(r, &self.own, true, false, true, 1).into_iter().next();
        let new = rounds.iter().enumerate().find_map(|(k, r)| Some((k, self.plans(r, 1).into_iter().next().or_else(|| wide(r))?)));
        // Everything made ready is on somebody around: further ones, unless they are too.
        let new = match (ready, new) {
            (Some(r), Some(n)) if self.repeats(&r.1, &self.others).0 <= self.repeats(&n.1, &self.others).0 => Some(r),
            (r, None) => r,
            (_, n) => n,
        };
        // Somebody else around has the same model by now: changed only for what repeats less.
        match (before, new) {
            (Some((old, n)), Some(new)) if self.repeats(&new.1, &self.others) >= n => Some(old),
            (Some((old, _)), None) => Some(old),
            (_, new) => new,
        }
    }
    fn list(&self) -> Option<super::ready::List> {
        (self.player.is_none() && !self.bare).then(|| super::ready::of(self.set, self.sex, self.blocked)).flatten()
    }
    /// The substitutes made ready for this outfit that can be worn now, best first, each with its
    /// round. Unless `all` are asked for, only as far as the best one is certain: going through the
    /// game's rules is the slow part of a decision.
    fn ready(&self, rounds: &[Round], all: bool) -> Vec<(usize, Plan)> {
        let Some(list) = self.list() else { return Vec::new() };
        let mut found = Vec::new();
        for (rank, (off, items)) in list.plans().enumerate() {
            let round = rounds.iter().position(|r| match (off, r.layer) {
                (super::ready::Off::Layer(slot), Some(w)) => w.slot == slot,
                (super::ready::Off::Halves { upper, lower }, None) => (r.upper, r.lower) == (upper, lower),
                _ => false,
            });
            let Some(k) = round else { continue };
            if items.iter().flatten().any(|&i| !super::stock::ready(i) || self.worn.iter().any(|w| w.item == i)) {
                continue;
            }
            let plan = items.map(|i| i.and_then(|i| self.choice(i)));
            if plan.iter().flatten().count() != items.iter().flatten().count() {
                continue;
            }
            // Never what somebody around wears, nor its model close by; then what suits them best,
            // giving way a little to what fewer people wear and what was given less.
            let models = |m: &super::stock::Counts<u16>| plan.iter().flatten().filter_map(|c| m.get(&c.garment.family)).max().copied().unwrap_or(0);
            // One layer among several is enough: the rest of what they wear stays.
            let tier = rank as u32 / 6 + if rounds[k].layer.is_none() && rounds[0].layer.is_some() { 3 } else { 0 };
            let key = if list.uniform {
                (0, 0, tier)
            } else {
                let worn = models(&self.others.models).min(3) + self.used(&plan).min(6) / 2;
                (self.repeats(&plan, &self.others).0, models(&self.others.near), tier + worn)
            };
            let draw = ladder::draw(self.seed ^ (rank as u64 + 1) << 32, 1 << 20);
            found.push((key, draw, k, plan));
        }
        found.sort_by_key(|x| (x.0, x.1));
        let mut out = Vec::new();
        for alike in found.chunk_by(|a, b| a.0 == b.0) {
            for &(key, draw, k, plan) in alike {
                if let Some(a) = self.after(&rounds[k], &plan).filter(|a| a.bits & self.blocked == 0) {
                    out.push(((a.revealed, key, a.lost, draw), (k, plan)));
                    if !all && (a.revealed, a.lost) == (0, 0) {
                        break;
                    }
                }
            }
            // Nothing further can come before one that uncovers nothing new.
            if !all && out.iter().any(|x| x.0.0 == 0) {
                break;
            }
        }
        out.sort_by_key(|x| x.0);
        out.into_iter().map(|x| x.1).collect()
    }
    fn remember(&self, k: usize, plan: &Plan) {
        if let Ok(mut g) = GIVEN.lock() {
            if g.len() >= 8192 {
                g.clear();
            }
            g.insert((self.seed, self.blocked), (k, items_of(plan)));
        }
    }
}

fn commit(
    p: &Pending,
    lib: u32,
    count: usize,
    saved: *mut u64,
    flag: u8,
    resolve: Resolve,
) -> Option<Outcome> {
    // Only the known outer resolver's stack-local arrays. Nested calls and
    // any changed layout must keep their original results.
    let cptr = p.ctx as *mut Context;
    if p.ctx % 8 != 0 || p.ctx < p.sp || p.ctx - p.sp > 0x10000 {
        return None;
    }
    let c = unsafe { cptr.read() };
    let (n, m) = (c.items.len as usize, c.tree.len as usize);
    if c.id != p.id
        || c.set != p.set
        || c.items.cap != 256
        || c.tree.cap != 256
        || c.items.ptr != p.ctx + 0x840
        || c.tree.ptr != p.ctx + 0x40
        || n > 256
        || m > 256
        || m < 2
    {
        return None;
    }
    let mut items = [[0u8; 24]; 256];
    let mut nodes = [[0u8; 8]; 256];
    unsafe {
        std::ptr::copy_nonoverlapping(c.items.ptr as *const Item, items.as_mut_ptr(), n);
        std::ptr::copy_nonoverlapping(c.tree.ptr as *const Node, nodes.as_mut_ptr(), m);
    }
    // Children are never dressed by the mod, whatever they wear and whatever is blocked; nor
    // are characters whose clothes are part of their body's model.
    if items[..n].iter().any(|row| catalog::for_child(word(row, 0)) || catalog::whole_character(word(row, 0))) {
        CLEAN.fetch_add(1, Relaxed);
        return Some(Outcome::Clean);
    }
    // The garments the game resolved, nested groups included.
    // Which of them go together as a group.
    let leaves = rules::leaves(&nodes[..m], n, count);
    if leaves.is_none() {
        CHECK_FAIL.fetch_add(1, Relaxed);
    }
    let mut worn: Vec<Worn> = Vec::with_capacity(n);
    let mut rest = Vec::with_capacity(n);
    for (at, row) in items[..n].iter().enumerate() {
        let item = word(row, 0);
        let garment = catalog::worn(item, word(row, 4));
        let slot = slot_of(row);
        let group = leaves.as_ref().and_then(|l| l[at].group);
        let piece = rules::Piece { kind: rules::kind_of_row(lib, row), at, group };
        if garment.is_none() && !(1..=17).contains(&slot) {
            rest.push(piece);
            continue;
        }
        worn.push(Worn {
            item,
            slot,
            garment,
            piece,
        });
    }
    let sex = body(p.kind, &worn, &items[..n]);
    if sex == 0 {
        CLEAN.fetch_add(1, Relaxed);
        return Some(Outcome::Clean);
    }
    super::stock::library(lib);
    // Loaded for its wardrobe by the mod itself: judged like any other, but it is nobody.
    let donor = super::stock::donor(p.filing, p.id);
    let blocked = (p.mask & super::sex_mask(sex)) as u32;
    // As the game is about to leave it: what its check takes off covers nothing, and a piece is
    // judged by the way the others make it worn.
    let done = finish::run(lib, &items[..n], &nodes[..m], count);
    let left: Vec<Worn> = match &done {
        Some(done) => {
            for w in worn.iter_mut() {
                if let Some(r) = done.rows.iter().find(|r| r.0 == w.piece.at) {
                    w.garment = catalog::worn(w.item, r.2);
                }
            }
            worn.iter().copied().filter(|w| done.rows.iter().any(|r| r.0 == w.piece.at)).collect()
        }
        // Not a whole tree: by the mod's own copy of the rules.
        None => {
            let mut pieces: Vec<rules::Piece> = rest.iter().copied().chain(worn.iter().map(|w| w.piece)).collect();
            pieces.sort_by_key(|x| x.at);
            let stay = rules::lists().stay(&pieces);
            worn.iter().copied().filter(|w| stay[w.piece.at]).collect()
        }
    };
    let mut judged = judge(&left, sex, blocked, |w| ladder::unknown(w.item, w.slot, sex, p.set));
    if let Some(done) = &done {
        judged.2 |= shown(done, &items, sex).0 & blocked;
    }
    let bad = judged.2;
    recent::note(sex, p.set, p.id, &worn, judged.0.bits(sex), bad);
    if bad == 0 {
        CLEAN.fetch_add(1, Relaxed);
        if p.bits & p.mask != 0 {
            // The wardrobe tables expected this preset to need a change; its build complies.
            super::refresh::prepared(p.filing, p.set, p.id, p.mask);
        }
        let on = worn.iter().filter(|w| (1..=17).contains(&w.slot)).map(|w| w.item).collect();
        if !donor {
            super::stock::crowd::note(p.filing, p.set, p.id, on, p.place);
        }
        return Some(Outcome::Clean);
    }
    FILTERED.fetch_add(1, Relaxed);
    let mut case = Case::new(p, sex, worn, rest, judged);
    // Bare below and that is blocked: what is given must hide it, not only hang over it.
    let bare_below = catalog::region_bit(sex, 8).is_some_and(|b| blocked >> b & 1 != 0) && case.first.1;
    case.hidden = done.as_ref().is_some_and(|d| !d.nude || bare_below);
    case.rest_hides = done.as_ref().is_none_or(|d| !d.nude) && !left.iter().any(|w| w.garment.is_some_and(|g| g.flags & catalog::HIDES != 0));
    let rounds = case.rounds();
    // The best there is, once the stock is in memory (stock.rs); what the game refuses is passed
    // over for the next.
    let best = case.best(&rounds);
    if let Some((k, plan)) = best.as_ref().filter(|_| !donor) {
        reserve(&case, p, &rounds[*k], plan);
    }
    let firm = case.list().is_some_and(|l| l.uniform || l.poor);
    // All the ready ones, looked at only when the best cannot be given.
    let ready = std::cell::LazyCell::new(|| case.ready(&rounds, true));
    let first_round = best.as_ref().map_or(0, |b| b.0);
    // For the log when nothing is changed: options tried, refused by the game, not fitting the tree.
    let (mut tried, mut refused, mut unfit) = (0usize, 0usize, 0usize);
    let mut taken = 0usize;
    let mut order: Vec<usize> = (0..rounds.len()).collect();
    order[..=first_round].rotate_right(1);
    for k in order {
        let round = &rounds[k];
        let swap = Swap {
            set: p.set,
            upper: round.upper,
            lower: round.lower,
            layer: round.layer.map(|w| w.item),
        };
        let mut plans: Vec<Plan> = best.iter().filter(|b| b.0 == k).map(|b| b.1).collect();
        let mut others = false;
        // Then the next best, and then all the rest: nobody stays as they were while anything
        // allowed can be worn.
        let mut dead: Vec<u32> = Vec::new();
        let mut stage = 0;
        let mut at = 0;
        let unfit_before = unfit;
        loop {
            if at >= plans.len() && !others {
                // The other ready ones next, before anything else.
                others = true;
                let more: Vec<Plan> = ready.iter().filter(|x| x.0 == k && plans.iter().all(|p| items_of(p) != items_of(&x.1))).map(|x| x.1).collect();
                plans.extend(more);
                continue;
            }
            if at >= plans.len() {
                stage += 1;
                at = 0;
                plans = match stage {
                    1 => case.plans(round, 24),
                    2 if round.layer.is_none() => case.build(round, &case.own, true, false, true, usize::MAX),
                    _ => break,
                };
                continue;
            }
            if tried >= MOST_TRIES || unfit - unfit_before >= MOST_UNFIT {
                break;
            }
            let plan = &plans[at];
            at += 1;
            if plan.iter().flatten().any(|c| dead.contains(&c.item)) {
                continue;
            }
            if !donor {
                let _claim = CLAIM.lock().unwrap_or_else(|e| e.into_inner());
                let now = super::stock::crowd::others(p.filing, p.set, p.place);
                // Somebody took one of its garments meanwhile: what this character got before is
                // passed over (the next stage has the rest); any other goes to the end, still there
                // when nothing else fits.
                if !(firm && stage == 0) && case.repeats(plan, &now).0 > 0 && taken < MOST_TAKEN && (stage == 0 || at < plans.len()) {
                    taken += 1;
                    if stage > 0 {
                        let again = *plan;
                        plans.push(again);
                    }
                    continue;
                }
                reserve(&case, p, round, plan);
            }
            tried += 1;
            let a = match resolve_items(&c, plan, lib, flag, resolve) {
                Ok(a) => a,
                Err(item) => {
                    dead.push(item);
                    refused += 1;
                    continue;
                }
            };
            let mut items2 = items;
            let mut nodes2 = nodes;
            let Some((new_n, new_m, children)) =
                merge(&mut items2, &mut nodes2, n, m, count, &swap, &a)
            else {
                unfit += 1;
                continue;
            };
            // The list exactly as the game is about to check it, with the game's own kinds.
            if !holds(&case, lib, &items2[..new_n], &nodes2[..new_m], children as usize, plan) {
                WOULD_FALL.fetch_add(1, Relaxed);
                continue;
            }
            if settings::rules() != p.mask || settings::restore() {
                return Some(Outcome::Unresolved);
            }
            // The iterator has finished. Commit both checked arrays together, preserving
            // all non-garment nodes and the caller's group ID and completion callbacks.
            unsafe {
                std::ptr::copy_nonoverlapping(items2.as_ptr(), c.items.ptr as *mut Item, new_n);
                std::ptr::copy_nonoverlapping(nodes2.as_ptr(), c.tree.ptr as *mut Node, new_m);
                (*cptr).items.len = new_n as u32;
                (*cptr).tree.len = new_m as u32;
                (*cptr).variant = a.variant;
                saved.write((saved.read() & !255) | children as u64);
            }
            super::refresh::prepared(p.filing, p.set, p.id, p.mask);
            let picked: Vec<Choice> = plan.iter().flatten().copied().collect();
            case.remember(k, plan);
            let given: Vec<u32> = picked.iter().map(|c| c.item).collect();
            if !donor {
                picked.iter().filter(|c| case.fresh(c)).for_each(|c| ladder::given(&c.garment));
            }
            #[cfg(test)]
            LAST_GIVEN.with(|g| *g.borrow_mut() = given.clone());
            let stays = case.worn.iter().filter(|w| (1..=17).contains(&w.slot) && !round.off.contains(&w.item));
            let on = stays.map(|w| w.item).chain(given.iter().copied()).collect();
            if !donor {
                super::stock::crowd::note(p.filing, p.set, p.id, on, p.place);
            }
            // One line for each replacement an outfit got, not only for its first.
            let key = picked.iter().fold(p.mask as u32, |k, c| k.rotate_left(7) ^ c.item);
            ladder::event(p.set, p.id, key, || {
                let what = match case.player {
                    Some(0) => "(Lucia) replaced",
                    Some(_) => "(Jason) replaced",
                    None if round.layer.is_some() => "replaced only the layer",
                    None => "replaced",
                };
                let line = describe(sex, p, bad, &round.off, &picked, what);
                // Every garment row as committed, in order: given ones starred, item:way:owner.
                // Compared with what the person really wears, it shows what the game takes off.
                let rows: Vec<String> = items2[..new_n]
                    .iter()
                    .filter(|r| (1..=17).contains(&slot_of(r)))
                    .map(|r| format!("{}{:08x}:{:08x}:{:08x}", if picked.iter().any(|c| c.item == word(r, 0)) { "*" } else { "" }, word(r, 0), word(r, 4), word(r, 16)))
                    .collect();
                // Whether it is the best there is or a later one, and how much of
                // it others around wear already (garments, models) out of how many outfits known.
                let pick = match best.as_ref().map(|b| items_of(&b.1)) {
                    Some(b) if b == items_of(plan) => if case.list().is_some_and(|l| l.plans().any(|x| x.1.map(|i| i.unwrap_or(0)) == b)) { "ready" } else { "best" }.to_string(),
                    Some(_) => format!("next{stage}"),
                    None => format!("none{stage}"),
                };
                let (same, model) = case.repeats(plan, &case.others);
                let line = format!("{line} pick={pick} rep={same}/{model} crowd={} rows=[{}]", super::stock::crowd::size(), rows.join(" "));
                if round.off.is_empty() {
                    // Nothing to take off: what was there, to check the addition held.
                    let on: Vec<String> = case.worn.iter().take(12).map(|w| format!("{:08x}:{}", w.item, w.slot)).collect();
                    format!("{line}; was wearing {} pieces [{}]", case.worn.len(), on.join(" "))
                } else {
                    line
                }
            });
            return Some(Outcome::Changed);
        }
    }
    if tried == 0 {
        NO_OPTION.fetch_add(1, Relaxed);
    }
    if !donor {
        // Nothing was given: what was tried is on nobody.
        let on = case.worn.iter().filter(|w| (1..=17).contains(&w.slot)).map(|w| w.item).collect();
        super::stock::crowd::note(p.filing, p.set, p.id, on, p.place);
    }
    ladder::event(p.set, p.id, p.mask as u32, || {
        let why = if tried == 0 {
            "kept: no allowed replacement".to_string()
        } else {
            format!("kept: {tried} allowed options tried, {refused} refused by the game, {unfit} did not fit the outfit")
        };
        // What the character had on, so a kept outfit can be looked up afterwards.
        let on: Vec<String> = case.worn.iter().take(12).map(|w| format!("{:08x}", w.item)).collect();
        let why = format!("{why}; wearing {} pieces [{}]", case.worn.len(), on.join(" "));
        describe(sex, p, bad, &rounds.last().map_or(Vec::new(), |r| r.off.clone()), &[], &why)
    });
    Some(Outcome::Unresolved)
}

/// Choosing and putting the choice in the crowd go together: a street fills up on several of
/// the game's threads at once (live 2026-12-22: one shirt given to 8 outfits in a minute, each
/// chosen before the others were noted), and each one must see what the others just took.
static CLAIM: std::sync::Mutex<()> = std::sync::Mutex::new(());
/// Plans passed over in one build because somebody took one of their garments meanwhile.
const MOST_TAKEN: usize = 24;

/// Whether the finished list survives the game's check: everything given stays on, and what is
/// left shows nothing blocked.
fn holds(case: &Case, lib: u32, items: &[Item], nodes: &[Node], children: usize, plan: &Plan) -> bool {
    let Some(done) = finish::run(lib, items, nodes, children) else { return false };
    let given = done.rows.iter().filter(|r| plan.iter().flatten().any(|c| c.item == word(&items[r.0], 0))).count();
    given == plan.iter().flatten().count() && !(case.hidden && done.nude) && shown(&done, items, case.sex).0 & case.blocked == 0
}

/// What a finished list shows (after one pass of ways or after two, whichever looks get), and how
/// many of its pieces are worn in another way than they were asked in.
fn shown(done: &finish::Finished, items: &[Item], sex: u8) -> (u32, usize) {
    let bits = |way: fn(&(usize, u32, u32)) -> u32| {
        let mut l = catalog::Layers::new();
        for r in &done.rows {
            if let Some(g) = catalog::worn(word(&items[r.0], 0), way(r)) {
                l.wear(&g, sex);
            }
        }
        l.bits(sex)
    };
    let once = bits(|r| r.1);
    let turned = done.rows.iter().filter(|r| r.2 != word(&items[r.0], 4)).count();
    (if done.rows.iter().any(|r| r.1 != r.2) { once | bits(|r| r.2) } else { once }, turned)
}

/// What was chosen counts as worn from the moment it is chosen, not only once it is on: a crowd
/// is decided all at once (a street filling up), and each next one must see it taken.
fn reserve(case: &Case, p: &Pending, round: &Round, plan: &Plan) {
    let given: Vec<u32> = plan.iter().flatten().map(|c| c.item).collect();
    let stays = case.worn.iter().filter(|w| (1..=17).contains(&w.slot) && !round.off.contains(&w.item));
    let on = stays.map(|w| w.item).chain(given.iter().copied()).collect();
    super::stock::crowd::note(p.filing, p.set, p.id, on, p.place);
}

fn describe(sex: u8, p: &Pending, bad: u32, removed: &[u32], picked: &[Choice], what: &str) -> String {
    let removed: Vec<String> = removed.iter().take(6).map(|i| format!("{i:08x}")).collect();
    let picked: Vec<String> = picked
        .iter()
        .map(|c| format!("{:08x}:{}:slot{}", c.item, c.garment.context_name(), c.garment.slot))
        .collect();
    format!(
        "{} set={:08x} id={:08x} shows=[{}] {what} [{}] with [{}]",
        if sex == 1 { "F" } else { "M" },
        p.set,
        p.id,
        ladder::bit_names(sex, bad),
        removed.join(" "),
        picked.join(" "),
    )
}
unsafe extern "C" fn leave(r: *mut Regs, ctx: usize, lib: usize, count: usize) {
    let _spent = crate::spent::on(crate::spent::DECIDE);
    let saved = unsafe { std::ptr::addr_of_mut!((*r).ret) };
    let Some(p) = ACTIVE.with(Cell::get) else {
        return;
    };
    if p.sp != saved as usize + 8 {
        return;
    }
    ACTIVE.with(|a| a.set(None));
    DONE.fetch_add(1, Relaxed);
    let result = if ctx == p.ctx {
        apply(&p, lib as u32, count & 255, saved)
    } else {
        None
    };
    #[cfg(feature = "full-log")]
    if ctx == p.ctx && result.is_some() {
        // The number of the outfit's own members is in the register the commit writes.
        proof::foresee(&p, lib as u32, unsafe { saved.read() } as usize & 255);
    }
    match result {
        Some(Outcome::Changed) => &CHANGED,
        Some(Outcome::Clean) => &KEPT,
        Some(Outcome::Unresolved) => {
            &MISSED
        }
        None => &SHORT,
    }
    .fetch_add(1, Relaxed);
    super::trace(p.filing, p.id, |t| {
        t.lists = t.lists.saturating_add(1);
        if !matches!(result, Some(Outcome::Changed | Outcome::Clean)) {
            t.partial = t.partial.saturating_add(1);
        }
    });
}

/// The outfits checked in the last minutes, clean ones included, for "Report a miss".
pub(super) mod recent {
    use std::collections::VecDeque;
    use std::sync::Mutex;
    use std::time::Instant;
    struct Seen {
        at: Instant,
        clock: String,
        sex: u8,
        set: u32,
        id: u32,
        pieces: Vec<(u32, u8)>,
        shows: u32,
        bad: u32,
    }
    static RING: Mutex<VecDeque<Seen>> = Mutex::new(VecDeque::new());
    const KEEP: usize = 400;
    pub(super) fn note(sex: u8, set: u32, id: u32, worn: &[super::Worn], shows: u32, bad: u32) {
        let Ok(mut r) = RING.try_lock() else { return };
        if r.len() >= KEEP {
            r.pop_front();
        }
        r.push_back(Seen {
            at: Instant::now(),
            clock: crate::now_text(),
            sex,
            set,
            id,
            pieces: worn.iter().take(16).map(|w| (w.item, w.slot)).collect(),
            shows,
            bad,
        });
    }
    /// Writes every outfit checked in the last 90 seconds to the log, newest first.
    pub(in crate::wears) fn report() -> usize {
        let lines: Vec<String> = {
            let r = RING.lock().unwrap_or_else(|e| e.into_inner());
            r.iter()
                .rev()
                .take_while(|s| s.at.elapsed().as_secs() <= 90)
                .map(|s| {
                    let pieces: Vec<String> = s.pieces.iter().map(|(i, sl)| format!("{i:08x}:{sl}")).collect();
                    format!(
                        "  {} {} set={:08x} id={:08x} {} shows=[{}] pieces [{}]",
                        &s.clock[11..],
                        if s.sex == 1 { "F" } else { "M" },
                        s.set,
                        s.id,
                        if s.bad == 0 { "passed" } else { "changed" },
                        super::ladder::bit_names(s.sex, s.shows),
                        pieces.join(" ")
                    )
                })
                .collect()
        };
        crate::log(&format!(
            "MISS REPORTED by the player: {} outfits checked in the last 90 seconds, newest first",
            lines.len()
        ));
        for l in &lines {
            crate::log(l);
        }
        lines.len()
    }
}
