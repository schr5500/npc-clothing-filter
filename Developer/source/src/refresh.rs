//! One redraw per changed policy, on the regular game tick. Never edit the actor.
use super::{mem, settings, word, Regs, AMBIENT, KINDS};
use crate::wears as game;
use std::{
    cell::Cell,
    collections::{HashMap, VecDeque},
    sync::atomic::{AtomicUsize, Ordering::Relaxed},
    sync::{LazyLock, Mutex},
    time::{Duration, Instant},
};
static IDENTIFIED: AtomicUsize = AtomicUsize::new(0);
static UNVERIFIED: AtomicUsize = AtomicUsize::new(0);
const LIMIT: usize = 512;
const DELAY: Duration = Duration::from_millis(400);
const TTL: Duration = Duration::from_secs(180);
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
struct Identity {
    table: u64,
    record: u64,
    world: u64,
    handle: u32,
    key: u64,
}
fn identity(ped: usize) -> Option<Identity> {
    if ped < 65536 {
        return None;
    }
    let table = mem::u64(ped)?;
    let record = mem::u64(ped.checked_add(0x20)?)?;
    let world = mem::u64(ped.checked_add(0x28)?)?;
    let handle = mem::u32(ped.checked_add(0x9c)?)?;
    if table < 65536 || record < 65536 || world == 0 || handle & 0x3e0000 != 0x60000 {
        return None;
    }
    let key = mem::u64((record as usize).checked_add(0x60)?)?;
    Some(Identity {
        table,
        record,
        world,
        handle,
        key,
    })
}
#[derive(Clone, Copy)]
struct Actor {
    who: Identity,
    seen: Instant,
    look: [u8; 16],
    current: u32,
    waited: bool,
    mask: usize,
    bits: usize,
    kind: u8,
}
#[derive(Clone, Copy, PartialEq, Eq)]
struct Policy {
    mask: usize,
    story: bool,
}
impl Policy {
    fn current() -> Self {
        Self {
            mask: if settings::restore() {
                0
            } else {
                settings::rules()
            },
            story: settings::story(),
        }
    }
    fn for_kind(self, kind: u8) -> usize {
        if !self.story && kind & AMBIENT == 0 {
            return 0;
        }
        // Every level of this body, the garment-level bits 20-22 (bra, underwear) included.
        self.mask & super::sex_mask(kind)
    }
}
fn affected(a: &Actor, p: Policy) -> bool {
    let mask = p.for_kind(a.kind);
    if changes(a.mask, mask, a.bits) {
        return true;
    }
    // The bra and underwear levels are judged from the garments themselves when the outfit is
    // built, not from the old region bits: any change of them redraws a dressed actor once (the
    // same preset first, so an outfit that still passes looks the same).
    if (a.mask ^ mask) & GARMENT_LEVELS != 0 && a.bits != 0 {
        return true;
    }
    let Some(rows) = CLOSET.get(&(a.who.key, word(&a.look, 4))) else {
        return false;
    };
    rows.iter()
        .filter(|c| c.id == a.current || c.id == word(&a.look, 0))
        .any(|c| policy_changed(a.kind, *c, a.mask, mask))
}
const GARMENT_LEVELS: usize = (super::catalog::BRA_W | super::catalog::BRIEFS_W | super::catalog::BRIEFS_M) as usize;
fn policy_changed(kind: u8, c: Choice, old: usize, new: usize) -> bool {
    if changes(old, new, c.bits) {
        return true;
    }
    let shorts = if kind & 3 == 1 { 12 } else { 1536 };
    if (old ^ new) & shorts == 0
        || (old | new) & c.bits == 0
        || !super::water::relevant(c.set, kind)
    {
        return false;
    }
    super::water::layers(kind, c.bits, old | new).1
}
fn changes(old: usize, new: usize, bits: usize) -> bool {
    (old & bits) != (new & bits)
        || (bits & 4096 != 0 && (old | new) & 4096 != 0 && (old ^ new) & 0xe00 != 0)
}
#[derive(Default)]
struct State {
    actors: HashMap<usize, Actor>,
    policy: Option<Policy>,
    deadline: Option<Instant>,
    queue: VecDeque<usize>,
    sent: usize,
    skipped: usize,
    rejected: usize,
    scripted: VecDeque<(Instant, usize, Instant)>,
    later: VecDeque<(Instant, usize, Instant)>,
    asked: std::collections::HashSet<(u64, u32)>,
    corrected: std::collections::HashSet<(u32, u64)>,
    requested: usize,
    unready: usize,
    pending: HashMap<u32, Vec<(usize, Instant, Instant)>>,
    woke: std::collections::HashSet<(usize, Instant)>,
    different: usize,
    /// The user changed a filter this session. Until then nobody is ever dressed by the mod.
    changed: bool,
}
static STATE: LazyLock<Mutex<State>> = LazyLock::new(Default::default);
thread_local! {static REDRAW:Cell<usize>=const{Cell::new(0)};static TRACK:Cell<Option<(usize,usize,Actor)>>=const{Cell::new(None)};}
static LOOKS: LazyLock<HashMap<(u64, u32, u32), usize>> = LazyLock::new(|| {
    let mut map = HashMap::new();
    for row in include_bytes!("catalog165.bin").chunks_exact(21) {
        let key = u64::from_le_bytes(row[0..8].try_into().unwrap());
        if let Some(&kind) = KINDS.get(&key) {
            if let Some(bits) = super::known_rules(word(row, 16), kind) {
                map.insert((key, word(row, 8), word(row, 12)), bits);
            }
        }
    }
    map
});
pub(super) fn init() {
    LazyLock::force(&LOOKS);
    LazyLock::force(&CLOSET);
}
pub(super) fn reset() {
    if let Ok(mut m) = APPLIED.lock() {
        m.clear();
    }
    if let Ok(mut s) = STATE.lock() {
        IDENTIFIED.store(0, Relaxed);
        UNVERIFIED.store(0, Relaxed);
        *s = State { changed: s.changed, ..State::default() }
    }
}
pub(crate) fn capture(r: &Regs, record: usize) {
    TRACK.with(|x| x.set(None));
    let ped = r.rcx as usize;
    if REDRAW.with(Cell::get) == ped {
        return;
    }
    // New requests supersede queued work, including composed and scripted changes.
    if let Ok(mut s) = STATE.lock() {
        s.actors.remove(&ped);
    }
    let Some(key) = mem::u64(record.wrapping_add(0x60)) else {
        return;
    };
    let Some(&kind) = KINDS.get(&key) else { return };
    let mut look = [0u8; 16];
    if !mem::bytes(r.rdx as usize, &mut look[..12]) || look[8] != 4 || look[9] != 4 {
        return;
    }
    let Some(&bits) = LOOKS.get(&(key, word(&look, 4), word(&look, 0))) else {
        return;
    };
    if bits == 0 {
        return;
    }
    let Some(who) = identity(ped).filter(|w| w.record == record as u64 && w.key == key) else {
        UNVERIFIED.fetch_add(1, Relaxed);
        return;
    };
    IDENTIFIED.fetch_add(1, Relaxed);
    // A fresh dress after a policy change may still refer to an old
    // resident preset. Settings at capture time don't describe that build.
    let mut mask = Policy::current().for_kind(kind);
    // Inspect the actual build, including female and scripted wardrobes.
    if bits != 0 {
        if let Some(c) = CLOSET
            .get(&(key, word(&look, 4)))
            .and_then(|v| v.iter().find(|c| c.id == word(&look, 0)))
        {
            let material = APPLIED
                .lock()
                .ok()
                .and_then(|m| m.get(&(c.set, c.id)).copied());
            mask = observed_mask(kind, *c, mask, material);
        }
    }
    let a = Actor {
        who,
        seen: Instant::now(),
        look,
        current: word(&look, 0),
        waited: false,
        mask,
        bits,
        kind,
    };
    TRACK.with(|x| x.set(Some((std::ptr::addr_of!(r.ret) as usize, ped, a))))
}
pub(super) fn accepted(sp: usize, ok: bool) {
    let Some((saved, ped, mut a)) = TRACK.with(Cell::take) else {
        return;
    };
    if saved != sp || !ok {
        return;
    }
    // Material may have been prepared synchronously after capture.
    // Recheck before enqueueing anything. Never replay a successful dress.
    if a.mask == 0 {
        if let Some(c) = CLOSET
            .get(&(a.who.key, word(&a.look, 4)))
            .and_then(|v| v.iter().find(|c| c.id == a.current))
        {
            if let Some(b) = APPLIED
                .lock()
                .ok()
                .and_then(|m| m.get(&(c.set, c.id)).copied())
            {
                a.mask = b.mask & super::sex_mask(a.kind);
            }
        }
    }
    if let Ok(mut s) = STATE.lock() {
        if s.actors.len() >= LIMIT {
            if let Some((&old, _)) = s.actors.iter().min_by_key(|(_, x)| x.seen) {
                s.actors.remove(&old);
            }
        }
        if s.changed
            && s.deadline.is_none()
            && s.policy.is_some_and(|p| affected(&a, p))
            && s.corrected.len() < LIMIT
            && s.corrected.insert((a.who.handle, a.who.key))
        {
            if a.kind & AMBIENT == 0 {
                // Defer the one scripted preparation until after initial streaming.
                // A new natural request supersedes this timestamp.
                s.scripted
                    .push_back((a.seen + Duration::from_millis(1750), ped, a.seen));
            } else if !s.queue.contains(&ped) {
                s.queue.push_back(ped);
            }
        }
        s.actors.insert(ped, a);
    }
}
impl State {
    // A wardrobe can become ready much later than the menu press. Only
    // wake actors for which no dress was sent, once, on that wardrobe's event.
    fn wake(&mut self, filing: u32, now: Instant) {
        let Some(list) = self.pending.remove(&filing) else {
            return;
        };
        for (ped, stamp, until) in list {
            if now <= until
                && self.actors.get(&ped).is_some_and(|a| a.seen == stamp)
                && self.woke.insert((ped, stamp))
            {
                self.later
                    .push_back((now + Duration::from_millis(1750), ped, stamp));
            }
        }
    }
    fn poll(&mut self, p: Policy, now: Instant) -> Option<(usize, Actor)> {
        let changed = self.policy.replace(p).is_some_and(|v| v != p);
        if changed {
            self.changed = true;
            self.queue.clear();
            self.later.clear();
            self.scripted.clear();
            self.asked.clear();
            self.corrected.clear();
            self.pending.clear();
            self.woke.clear();
            self.deadline = Some(now + DELAY);
        }
        if self.deadline.is_some_and(|at| at <= now) && super::stock::enough() {
            self.deadline = None;
            self.actors
                .retain(|_, a| now.saturating_duration_since(a.seen) < TTL);
            let mut work: Vec<_> = self
                .actors
                .iter()
                .filter(|(_, a)| affected(&a, p))
                .map(|(&k, a)| (a.seen, k))
                .collect();
            work.sort_unstable();
            self.queue = work.into_iter().rev().map(|(_, k)| k).collect();
            self.sent = 0;
            self.skipped = 0;
            self.rejected = 0;
            self.requested = 0;
            self.unready = 0;
            self.different = 0;
        }
        while self.scripted.front().is_some_and(|x| x.0 <= now) {
            let (_, ped, stamp) = self.scripted.pop_front()?;
            if let Some(a) = self.actors.get(&ped).copied().filter(|a| {
                a.seen == stamp && now.saturating_duration_since(stamp) < TTL && affected(a, p)
            }) {
                return Some((ped, a));
            }
        }
        while self.later.front().is_some_and(|x| x.0 <= now) {
            let Some((_, ped, stamp)) = self.later.pop_front() else {
                break;
            };
            if let Some(mut a) = self.actors.get(&ped).copied().filter(|x| {
                x.seen == stamp && now.saturating_duration_since(x.seen) < TTL && affected(x, p)
            }) {
                a.waited = true;
                return Some((ped, a));
            }
        }
        while let Some(ped) = self.queue.pop_front() {
            let Some(&a) = self.actors.get(&ped) else {
                continue;
            };
            if now.saturating_duration_since(a.seen) < TTL && affected(&a, p) {
                return Some((ped, a));
            }
        }
        None
    }
}
fn valid(ped: usize, a: Actor) -> bool {
    if identity(ped) != Some(a.who) {
        return false;
    }
    let Some(model) = game::lookup(a.who.key) else {
        return false;
    };
    model.record == a.who.record as usize
        && model.number != game::NO_MODEL
        && mem::u32(model.record.wrapping_add(game::RECORD_WARDROBE)) == Some(word(&a.look, 4))
}

// A successful dress call is not proof that components were rebuilt. Only the
// component resolver publishes a filtered preset. A later build supersedes it.
#[derive(Clone, Copy, Debug)]
struct Built {
    mask: usize,
}
type Applied = HashMap<(u32, u32), Built>;
static APPLIED: LazyLock<Mutex<Applied>> = LazyLock::new(Default::default);
pub(super) fn invalidate(set: u32, id: u32) {
    if let Ok(mut map) = APPLIED.lock() {
        map.remove(&(set, id));
    }
}
pub(super) fn prepared(filing: u32, set: u32, id: u32, mask: usize) {
    // Publish before waking a waiting actor. Do not hold both locks.
    if let Ok(mut map) = APPLIED.lock() {
        map.insert((set, id), Built { mask });
    } else {
        return;
    }
    if filing != 0 {
        if let Ok(mut s) = STATE.lock() {
            s.wake(filing, Instant::now());
        }
    }
}
#[derive(Clone, Copy)]
struct Choice {
    id: u32,
    set: u32,
    bits: usize,
    style: u8,
    foot: Option<u8>,
    eligible: bool,
}
static CLOSET: LazyLock<HashMap<(u64, u32), Vec<Choice>>> = LazyLock::new(|| {
    let mut map = HashMap::new();
    for r in include_bytes!("catalog165.bin").chunks_exact(21) {
        let key = u64::from_le_bytes(r[..8].try_into().unwrap());
        let filing = word(r, 8);
        let id = word(r, 12);
        let set = word(r, 16);
        if let Some(&bits) = LOOKS.get(&(key, filing, id)) {
            map.entry((key, filing))
                .or_insert_with(Vec::new)
                .push(Choice {
                    id,
                    set,
                    bits,
                    style: super::style(set),
                    foot: super::look_tags(set).map(|f| f & 1),
                    eligible: r[20] == 1,
                });
        }
    }
    map
});
// Prefer the original request. Only ordinary population models can use another
// eligible preset with the same wardrobe and style. Prefer matching footwear. Never change a
// scripted identity or try a blocked preset merely because a record exists.
fn observed_mask(kind: u8, src: Choice, mask: usize, built: Option<Built>) -> usize {
    if let Some(b) = built {
        return b.mask & super::sex_mask(kind);
    }
    // An unconfirmed blocked preset requires one check, even for story actors.
    if src.bits & mask != 0 {
        return 0;
    }
    if kind & AMBIENT == 0 || kind & 3 != 2 {
        return mask;
    }
    if src.bits & 4096 != 0 && super::own::needs_briefs(kind, src.set, 4096) {
        return 0;
    }
    if src.bits & 0x1600 == 0x600 {
        return mask & !0xe00;
    }
    mask
}
fn choices(a: Actor, mask: usize, applied: &Applied) -> Vec<(Choice, bool)> {
    let filing = word(&a.look, 4);
    let original = word(&a.look, 0);
    let Some(rows) = CLOSET.get(&(a.who.key, filing)) else {
        return vec![];
    };
    let Some(src) = rows.iter().find(|x| x.id == original) else {
        return vec![];
    };
    let water = super::water::relevant(src.set, a.kind);
    let mut out = vec![];
    for &c in rows {
        let stock = c.bits & mask == 0;
        let exact = c.id == original;
        if !exact
            && (a.kind & AMBIENT == 0
                || !c.eligible
                || mask == 0
                || (src.bits & mask == 0 && !(stock && c.bits == src.bits))
                || (water && !super::water::relevant(c.set,a.kind) && !matches!(c.bits,0xf8700|0xf8f00) && !matches!(src.bits,0xf8700|0xf8f00))
                || c.style != src.style
                || c.foot != src.foot
                || (!stock
                    && c.bits != src.bits
                    && !(mask & 0x1800 == 0x1800
                        && matches!(c.bits, 0xf8700 | 0xf8f00 | 0xf9f00)
                        && matches!(src.bits, 0xf8700 | 0xf8f00 | 0xf9f00))))
        {
            continue;
        }
        let built = applied.get(&(c.set, c.id)).copied();
        let ready = if stock {
            built.is_none()
        } else {
            built.is_some_and(|m| !policy_changed(a.kind, c, m.mask, mask))
        };
        if ready && c.id == a.current && !exact {
            continue;
        }
        out.push((c, ready));
    }
    out.sort_by_key(|(c, ok)| {
        (
            !ok,
            c.id != original,
            c.bits & mask != 0,
            (c.id ^ a.who.handle ^ original).wrapping_mul(0x9e3779b1),
        )
    });
    out
}
fn preset(a: Actor, id: u32) -> [u8; 16] {
    let mut b = a.look;
    b[..4].copy_from_slice(&id.to_le_bytes());
    b
}
pub(super) fn resident(look: &[u8; 16]) -> bool {
    let find: game::OutfitRecordOf =
        unsafe { std::mem::transmute(game::at(game::OUTFIT_RECORD_OF)) };
    let rec = unsafe { find(look.as_ptr()) } as usize;
    rec >= 65536 && rec.checked_add(0x3d8).and_then(mem::u64).is_some()
}
/// Has the game load the preset; the request is given back later (stock.rs).
fn load(a: Actor, number: u32, look: [u8; 16]) -> bool {
    let what = super::stock::Preset { key: a.who.key, filing: word(&look, 4), id: word(&look, 0), set: 0 };
    super::stock::request(what, number, look)
}
fn select(a: Actor, mask: usize, allow_load: bool) -> Option<(u32, bool)> {
    let filing = word(&a.look, 4);
    let options = choices(a, mask, &*APPLIED.lock().ok()?);
    if options.is_empty() {
        return None;
    }
    let table = mem::u64(game::at(0x078a9640))?;
    let live = super::entries(table as usize, filing)?;
    let mut cold = None;
    let mut stale = None;
    let mut checked = 0;
    for (c, ready) in options {
        if !ready && !allow_load {
            break;
        }
        if !live.chunks_exact(32).any(|r| {
            word(r, 0) == c.id
                && word(r, 4) == c.set
                && word(r, 12) == 0
                && (r[24] == 1 || c.id == word(&a.look, 0))
        }) {
            continue;
        }
        let present = resident(&preset(a, c.id));
        if ready && present {
            return Some((c.id, false));
        }
        if allow_load && !present && cold.is_none() {
            cold = Some((c.id, true));
        }
        if allow_load && present && !ready && stale.is_none() {
            // One preparation request only. Never apply until revalidated.
            stale = Some((c.id, true));
        }
        checked += 1;
        if checked >= 32 || (!ready && cold.is_some()) {
            break;
        }
    }
    prepare_target(cold, stale)
}
fn prepare_target(cold: Option<(u32, bool)>, stale: Option<(u32, bool)>) -> Option<(u32, bool)> {
    cold.or(stale)
}
pub(crate) fn tick() {
    let start = Instant::now();
    for _ in 0..10 {
        if !step() || start.elapsed() >= Duration::from_micros(950) {
            break;
        }
    }
}
fn step() -> bool {
    let p = Policy::current();
    let work = STATE
        .lock()
        .ok()
        .and_then(|mut s| s.poll(p, Instant::now()));
    let Some((ped, a)) = work else { return false };
    let mask = p.for_kind(a.kind);
    let still_current = || {
        Policy::current() == p
            && STATE
                .lock()
                .is_ok_and(|s| s.actors.get(&ped).is_some_and(|v| v.seen == a.seen))
    };
    let mut target = 0;
    // 1 accepted, 2 refused, 3 no confirmed preset, 4 file request,
    // 5 actor superseded, 6 waiting for a newly prepared wardrobe.
    let mut status = 5;
    if valid(ped, a) && still_current() {
        status = 3;
        if let Some((id, cold)) = select(a, mask, !a.waited) {
            target = id;
            let b = preset(a, id);
            if valid(ped, a) && still_current() && (a.kind & AMBIENT != 0 || id == word(&a.look, 0))
            {
                if cold {
                    let first = STATE
                        .lock()
                        .is_ok_and(|mut s| s.asked.len() < 64 && s.asked.insert((a.who.key, id)));
                    if !first {
                        status = 6;
                    } else if game::lookup(a.who.key)
                        .filter(|m| m.record == a.who.record as usize)
                        .is_some_and(|m| load(a, m.number, b))
                    {
                        status = 4;
                    }
                } else if game::local_player() == ped as u64 {
                    status = 5; // Never force the controlled actor through a scripted dress callback.
                } else {
                    let ok = REDRAW.with(|guard| {
                        guard.set(ped);
                        let result =
                            game::dress_now(ped as u64, b.as_ptr() as usize, "live filter");
                        guard.set(0);
                        result
                    });
                    status = if ok { 1 } else { 2 };
                }
            } else {
                status = 5;
            }
        }
        if status == 3 && !a.waited {
            status = 6;
        }
    }
    if let Ok(mut s) = STATE.lock() {
        match status {
            1 => {
                s.sent += 1;
                if s.corrected.len() < LIMIT {
                    s.corrected.insert((a.who.handle, a.who.key));
                }
                if target != a.current {
                    s.different += 1
                }
            }
            2 => s.rejected += 1,
            3 => {
                s.unready += 1;
                if !s.woke.contains(&(ped, a.seen)) {
                    s.pending.entry(word(&a.look, 4)).or_default().push((
                        ped,
                        a.seen,
                        Instant::now() + Duration::from_secs(45),
                    ));
                }
            }
            4 | 6 => {
                if status == 4 {
                    s.requested += 1
                };
                s.later
                    .push_back((Instant::now() + Duration::from_millis(1750), ped, a.seen));
            }
            _ => s.skipped += 1,
        }
        if let Some(actor) = s.actors.get_mut(&ped).filter(|x| x.seen == a.seen) {
            if status == 1 {
                actor.mask = mask;
                actor.current = target;
            } else if status == 5 {
                s.actors.remove(&ped);
            }
        }
    }
    // At most one new file request per update.
    status != 4
}
pub(super) fn summary() -> String {
    STATE
        .try_lock()
        .map(|s| {
            format!(
                "live_tracked={} live_waiting={} live_sent={} live_skipped={} live_refused={} live_identified={} live_unverified={} live_alternate={} live_loads={} live_unready={} ticks={} frames={}",
                s.actors.len(),
                s.queue.len()+s.later.len(),
                s.sent,
                s.skipped,
                s.rejected, IDENTIFIED.load(Relaxed), UNVERIFIED.load(Relaxed),s.different,s.requested,s.unready,game::TICKS.load(Relaxed), game::FRAMES.load(Relaxed)
            )
        })
        .unwrap_or_default()
}
#[cfg(test)]
mod tests {
    use super::*;
    fn actor(t: Instant) -> Actor {
        Actor {
            who: Identity {
                table: 1,
                record: 2,
                world: 3,
                handle: 4,
                key: 5,
            },
            seen: t,
            look: [0; 16],
            kind: 6,
            current: 0,
            waited: false,
            mask: 4096,
            bits: 2048,
        }
    }
    fn beach_actor(k: u64, f: u32, id: u32) -> Actor {
        let mut a = actor(Instant::now());
        a.who.key = k;
        a.kind = KINDS[&k];
        a.look[..4].copy_from_slice(&id.to_le_bytes());
        a.look[4..8].copy_from_slice(&f.to_le_bytes());
        a.look[8..12].copy_from_slice(&0xff010404u32.to_le_bytes());
        a.current = id;
        a.bits = LOOKS[&(k, f, id)];
        a
    }
    #[test]
    fn short_filter_rechecks_cached_swim_coverage() {
        let mut c = Choice {
            id: 1,
            set: 0x4d3202ce,
            bits: 10,
            style: 0,
            foot: None,
            eligible: true,
        };
        assert!(policy_changed(5, c, 8, 12));
        assert!(policy_changed(5, c, 12, 8));
        assert!(!policy_changed(5, c, 2, 6)); // upper-only replacement
        c.set = 0;
        assert!(!policy_changed(5, c, 8, 12));
    }
    #[test]
    fn alternate_is_also_checked_on_next_change() {
        let k = 0xbf7ae364541b5534;
        let f = 0xc651f417;
        let id = CLOSET[&(k, f)]
            .iter()
            .find(|c| c.bits & 4096 != 0)
            .unwrap()
            .id;
        let mut a = beach_actor(k, f, id);
        a.current = CLOSET[&(k, f)]
            .iter()
            .find(|c| c.id != id && c.bits & 0x700 == 0x700)
            .unwrap()
            .id;
        a.mask = 0;
        assert!(affected(
            &a,
            Policy {
                mask: 1024,
                story: true
            }
        ));
        assert!(!affected(
            &a,
            Policy {
                mask: 255,
                story: true
            }
        ));
    }
    #[test]
    fn cached_is_not_approved_until_prepared() {
        let k = 0xeff0471ecd97c00e;
        let f = 0x69c27d50;
        for c in &CLOSET[&(k, f)] {
            let a = beach_actor(k, f, c.id);
            let mut m = Applied::from([(
                (c.set, c.id),
                Built {
                    mask: 0x10ee,
                },
            )]);
            assert!(choices(a, 0x1f00, &m).iter().all(|x| !x.1));
            let next = choices(a, 0x1f00, &m)
                .into_iter()
                .find(|x| x.0.id != c.id)
                .unwrap()
                .0;
            m.insert(
                (next.set, next.id),
                Built {
                    mask: 0x1fff,
                },
            );
            let best = choices(a, 0x1f00, &m)[0];
            assert!(best.1);
            assert_eq!(best.0.id, next.id);
            assert_eq!(choices(a, 4096, &m)[0].0.id, c.id);
            assert_eq!(choices(Actor { kind: 2, ..a }, 0x1f00, &m).len(), 1);
            assert_eq!(choices(a, 0, &m).len(), 1);
            assert_eq!(preset(a, next.id)[4..], a.look[4..]);
        }
    }
    #[test]
    fn deferred_work_expires_and_cancels() {
        let t = Instant::now();
        let mut s = State::default();
        let p = Policy {
            mask: 8191,
            story: true,
        };
        s.actors.insert(1, actor(t));
        s.actors.insert(2, actor(t));
        s.pending.insert(10, vec![(1, t, t + TTL), (2, t, t)]);
        s.wake(11, t);
        assert!(s.later.is_empty());
        s.wake(10, t + DELAY);
        s.wake(10, t + DELAY);
        assert_eq!(s.later.len(), 1);
        assert!(s.poll(p, t + Duration::from_secs(3)).unwrap().1.waited);
        assert!(s.poll(p, t + Duration::from_secs(4)).is_none());
        s.later.push_back((t, 1, t));
        assert!(s
            .poll(
                Policy {
                    mask: 0,
                    story: true
                },
                t + Duration::from_secs(5)
            )
            .is_none());
        assert!(s.later.is_empty());
    }
    #[test]
    fn beach_requests_change_with_policy() {
        let light = Policy {
            mask: 0x10fe,
            story: true,
        };
        let strict = Policy {
            mask: 0x1fff,
            story: true,
        };
        let model = 0xeff0471ecd97c00eu64;
        for look in [0x1b387452, 0xe7640caa] {
            let kind = KINDS[&model];
            let bits = LOOKS[&(model, 0x69c27d50, look)];
            assert_eq!(bits, 0xf9f00);
            assert!(changes(light.for_kind(kind), strict.for_kind(kind), bits));
            assert!(changes(strict.for_kind(kind), light.for_kind(kind), bits));
        }
    }
    #[test]
    fn delayed_story_request_drops_superseded_and_never_repeats() {
        let mut a = beach_actor(0x6b13b6b43f959856, 0xe472b687, 0x2f6863dd);
        a.mask = 0;
        let t = a.seen;
        let mut s = State::default();
        let p = Policy {
            mask: 0x50ee,
            story: true,
        };
        s.actors.insert(7, a);
        s.scripted.push_back((t, 7, t - Duration::from_millis(1)));
        s.scripted.push_back((t + DELAY, 7, t));
        assert!(s.poll(p, t).is_none());
        assert_eq!(s.poll(p, t + DELAY).unwrap().0, 7);
        assert!(s.poll(p, t + DELAY * 2).is_none());
    }
    #[test]
    fn story_requires_evidence_and_same_preset() {
        let mut a = beach_actor(0x6b13b6b43f959856, 0xe472b687, 0x2f6863dd);
        let mask = 0x50ee;
        let empty = Applied::new();
        let cold = choices(a, mask, &empty);
        assert_eq!(cold.len(), 1);
        let (c, ready) = cold[0];
        assert!(!ready);
        a.mask = observed_mask(a.kind, c, mask, None);
        assert!(affected(&a, Policy { mask, story: true }));
        let proof = Built {
            mask,
        };
        let built = Applied::from([((c.set, c.id), proof)]);
        let ready = choices(a, mask, &built);
        assert_eq!(ready.len(), 1);
        assert!(ready[0].1);
        assert_eq!(ready[0].0.id, a.current);
        a.mask = observed_mask(a.kind, c, mask, Some(proof));
        assert!(!affected(&a, Policy { mask, story: true }));
    }
    #[test]
    fn one_pass_and_expiration() {
        let mut s = State::default();
        let t = Instant::now();
        let light = Policy {
            mask: 0x10fe,
            story: true,
        };
        let strict = Policy {
            mask: 8191,
            story: true,
        };
        s.actors.insert(1, actor(t));
        s.actors.insert(2, actor(t));
        s.actors.insert(3, actor(t - TTL));
        assert!(s.poll(light, t).is_none());
        assert!(s.poll(strict, t).is_none());
        assert!(s.poll(light, t + DELAY / 2).is_none());
        assert!(s.poll(light, t + DELAY * 2).is_none());
        assert!(s.poll(strict, t + DELAY * 3).is_none());
        assert!(s.poll(strict, t + DELAY * 4).is_some());
        assert!(s.poll(strict, t + DELAY * 4).is_some());
        assert!(s.poll(strict, t + DELAY * 5).is_none());
        assert!(changes(4096, 8191, 4096));
        assert!(changes(8191, 0, 4));
        assert!(!changes(4096, 4096, 2048));
        assert!(!changes(0x10ef, 0x1fef, 16));
    }
    #[test]
    fn nobody_is_dressed_before_a_filter_is_changed() {
        let t = Instant::now();
        let strict = Policy { mask: 8191, story: true };
        let mut s = State::default();
        // Built otherwise than the filters say, for whatever reason: left alone.
        s.actors.insert(1, actor(t));
        for k in 0..50 {
            assert!(s.poll(strict, t + DELAY * k).is_none());
        }
        assert!(!s.changed);
        // The user changes a filter: once.
        assert!(s.poll(Policy { mask: 0x10fe, story: true }, t).is_none());
        assert!(s.changed);
    }
}

#[cfg(test)]
#[test]
fn resident_requires_preparation_before_redraw() {
    assert_eq!(prepare_target(None, Some((25, true))), Some((25, true)));
    assert_eq!(
        prepare_target(Some((24, true)), Some((25, true))),
        Some((24, true))
    );
    assert!(prepare_target(None, None).is_none());
    let c = Choice {
        id: 5,
        set: 0x548b5e44,
        bits: 0x200d,
        style: 0,
        foot: None,
        eligible: true,
    };
    let build = Built {
        mask: 0x2000,
    };
    assert_eq!(observed_mask(1, c, 0x1fff, Some(build)), 0x2000);
    assert!(policy_changed(1, c, 0x2000, 8));
    assert!(!policy_changed(1, c, 0x2000, 0x2002));
}
#[cfg(test)]
#[test]
fn garment_levels_reach_the_live_policy() {
    let p = Policy { mask: settings::ALL_RULES, story: true };
    let (woman, man) = (1 | AMBIENT, 2 | AMBIENT);
    assert_ne!(p.for_kind(woman) & super::catalog::BRA_W as usize, 0);
    assert_ne!(p.for_kind(woman) & super::catalog::BRIEFS_W as usize, 0);
    assert_ne!(p.for_kind(man) & super::catalog::BRIEFS_M as usize, 0);
    assert_eq!(p.for_kind(man) & super::catalog::BRA_W as usize, 0);
}
