//! The game owns outfit selection, loading, callbacks, and actor lifetime.
use super::{lookup, mem, settings, Regs, RECORD_WARDROBE};
use std::{
    collections::HashMap,
    sync::{
        atomic::{AtomicUsize, Ordering::Relaxed},
        LazyLock, RwLock,
    },
    time::Instant,
};
#[path = "profile.rs"]
pub(super) mod profile;
#[path = "refresh.rs"]
pub(super) mod refresh;
#[path = "catalog.rs"]
mod catalog;
#[path = "rules.rs"]
mod rules;
#[path = "folk.rs"]
mod folk;
#[path = "ladder.rs"]
mod ladder;
#[path = "style.rs"]
mod style;
#[path = "ready.rs"]
mod ready;
#[path = "stock.rs"]
mod stock;
#[path = "tailor.rs"]
mod tailor;
#[path = "own.rs"]
mod own;
#[path = "water.rs"]
mod water;
#[path = "choice.rs"]
mod choice;

fn look_tags(set: u32) -> Option<u8> {
    let data = include_bytes!("looktags.bin");
    let (mut lo, mut hi) = (0, data.len() / 5);
    while lo < hi {
        let m = lo + (hi - lo) / 2;
        match word(data, m * 5).cmp(&set) {
            std::cmp::Ordering::Equal => return Some(data[m * 5 + 4]),
            std::cmp::Ordering::Less => lo = m + 1,
            _ => hi = m,
        }
    }
    None
}
include!("wardrobe_table.rs");
static MODELS: &[u8] = include_bytes!("population.bin");
const AMBIENT: u8 = 4;

// Only category masks influence eligibility. Population and location are game-owned.
fn restrictions(id: u32, kind: u8) -> usize {
    known_rules(id, kind).unwrap_or(sex_mask(kind))
}
fn known_rules(id: u32, kind: u8) -> Option<usize> {
    let data = include_bytes!("exposure.bin");
    let mut lo = 0;
    let mut hi = data.len() / 8;
    while lo < hi {
        let mid = (lo + hi) / 2;
        match word(data, mid * 8).cmp(&id) {
            std::cmp::Ordering::Less => lo = mid + 1,
            std::cmp::Ordering::Greater => hi = mid,
            _ => return Some(word(data, mid * 8 + 4) as usize & sex_mask(kind)),
        }
    }
    None
}
fn sex_mask(kind: u8) -> usize {
    if kind & 3 == 1 {
        0x3060ff
    } else {
        0x4f9f00
    }
}
const LOWER: usize = 0x601e6c;
const UPPER: usize = 0x7fffff ^ LOWER;

fn style(set: u32) -> u8 {
    let bytes = include_bytes!("style.bin");
    let (mut lo, mut hi) = (0, bytes.len() / 5);
    while lo < hi {
        let mid = (lo + hi) / 2;
        let id = word(bytes, mid * 5);
        if id == set {
            return bytes[mid * 5 + 4];
        }
        if id < set {
            lo = mid + 1
        } else {
            hi = mid
        }
    }
    0
}
static KINDS: LazyLock<HashMap<u64, u8>> = LazyLock::new(|| {
    MODELS
        .chunks_exact(9)
        .map(|r| (u64::from_le_bytes(r[..8].try_into().unwrap()), r[8]))
        .collect()
});
include!("npc_tests.rs");

fn enabled(k: u8) -> bool {
    k & 3 != 0 && (settings::story() || k & AMBIENT != 0)
}
#[derive(Clone, Copy, Default)]
struct Pair {
    top: u32,
    bottom: u32,
}
#[derive(Clone, Copy)]
struct Source {
    kind: u8,
    filing: u32,
    bits: usize,
}
#[derive(Default)]
struct Index {
    sources: HashMap<(u32, u32), Source>,
}
/// The top and bottom of an outfit (groups.bin: set, top, bottom; sorted).
fn group(h: u32) -> Option<Pair> {
    let data = include_bytes!("groups.bin");
    let (mut lo, mut hi) = (0, data.len() / 12);
    while lo < hi {
        let i = (lo + hi) / 2;
        let row = &data[i * 12..i * 12 + 12];
        match word(row, 0).cmp(&h) {
            std::cmp::Ordering::Equal => {
                return Some(Pair {
                    top: word(row, 4),
                    bottom: word(row, 8),
                })
            }
            std::cmp::Ordering::Less => lo = i + 1,
            _ => hi = i,
        }
    }
    None
}
impl Index {
    fn new() -> Self {
        let mut out = Self::default();
        for r in include_bytes!("initial.bin")
            .chunks_exact(21)
            .chain(include_bytes!("players.bin").chunks_exact(21))
        {
            let k = u64::from_le_bytes(r[..8].try_into().unwrap());
            if let Some(&kind) = KINDS.get(&k) {
                out.add(kind, word(r, 8), word(r, 12), word(r, 16));
            }
        }
        for row in include_bytes!("catalog165.bin").chunks_exact(21) {
            let k = u64::from_le_bytes(row[..8].try_into().unwrap());
            if let Some(&kind) = KINDS.get(&k) {
                out.add(kind, word(row, 8), word(row, 12), word(row, 16));
            }
        }
        out
    }
    fn add(&mut self, kind: u8, filing: u32, id: u32, set: u32) {
        if filing == 0 || id == 0 || set == 0 || !matches!(kind & 3, 1 | 2) {
            return;
        }
        if group(set).is_none() {
            return;
        }
        let bits = restrictions(set, kind);
        let src = Source { kind, filing, bits };
        self.sources
            .entry((set, id))
            .and_modify(|s| {
                // Two owners of different kinds must never inherit each other's policy.
                if s.kind & 3 != kind & 3 {
                    s.kind = 0;
                }
                if s.filing != filing {
                    s.filing = 0;
                }
                s.kind &= kind;
            })
            .or_insert(src);
    }
}
static INDEX: LazyLock<RwLock<Index>> = LazyLock::new(|| RwLock::new(Index::new()));
static CURSOR: AtomicUsize = AtomicUsize::new(0);

static REQUESTS: AtomicUsize = AtomicUsize::new(0);
static BUILDS: AtomicUsize = AtomicUsize::new(0);

fn register(record: usize, kind: u8, table: usize) {
    let Some(filing) = record.checked_add(RECORD_WARDROBE).and_then(mem::u32) else {
        return;
    };
    let Some(rows) = entries(table, filing) else {
        return;
    };
    let Ok(mut index) = INDEX.write() else { return };
    for row in rows.chunks_exact(32) {
        if word(row, 12) == 0 {
            index.add(kind, filing, word(row, 0), word(row, 4));
        }
    }
}
pub(super) fn building(n: u32) {
    if settings::rules() == 0 || settings::restore() {
        return;
    }
    BUILDS.fetch_add(1, Relaxed);
    if CURSOR.load(Relaxed) >= MODELS.len() / 9 {
        return;
    }
    let Some(record) = super::record_of(n) else {
        return;
    };
    let Some(key) = record.checked_add(0x60).and_then(mem::u64) else {
        return;
    };
    let Some(&kind) = KINDS.get(&key) else { return };
    if let Some(table) = mem::u64(super::at(0x078a9640)) {
        register(record, kind, table as usize);
    }
}
/// Once a second, off the game's thread.
pub(super) fn settle() {
    ladder::flush();
    crate::spent::log();
}
pub(super) fn reset() {
    // Only numeric wardrobe metadata survives. No handles, ped addresses or requests.
    CURSOR.store(0, Relaxed);
    ladder::reset();
    stock::reset();
    tailor::reset();
    refresh::reset();
}
pub(super) fn prepare() {
    if settings::rules() == 0 || settings::restore() {
        // Off: what is on its way is given back; then nothing more is done.
        stock::let_go();
        return;
    }
    tailor::lists_ready();
    {
        let _spent = crate::spent::on(crate::spent::STOCK);
        stock::tick();
    }
    let count = MODELS.len() / 9;
    if CURSOR.load(Relaxed) >= 2 * count {
        return;
    }
    let Some(table) = mem::u64(super::at(0x078a9640)).filter(|p| *p >= 65536) else {
        return;
    };
    let start = Instant::now();
    for _ in 0..26 {
        let cursor = CURSOR.fetch_add(1, Relaxed);
        if cursor >= 2 * count {
            break;
        }
        let j = cursor % count * 9;
        let key = u64::from_le_bytes(MODELS[j..j + 8].try_into().unwrap());
        if let Some(m) = lookup(key) {
            if m.number != super::NO_MODEL && mem::u64(m.record.wrapping_add(0x60)) == Some(key) {
                register(m.record, MODELS[j + 8], table as usize);
            }
        }
        if start.elapsed().as_micros() >= 250 {
            break;
        }
    }
}

// Observe natural dress requests. Never change their arguments or callbacks.
// The exit is the common epilogue for both success and refusal, before stack unwind.
const RETURN: usize = 0x2778919;
const RETURN_BYTES: &[u8] = &[0x48, 0x81, 0xc4, 8, 1, 0, 0];
thread_local! {
    static REQUEST:std::cell::Cell<(usize,u32,u32)>=const {std::cell::Cell::new((0,0,0))};
}
static ACCEPTED: AtomicUsize = AtomicUsize::new(0);
static REJECTED: AtomicUsize = AtomicUsize::new(0);
#[derive(Default, Copy, Clone)]
struct Trace {
    filing: u32,
    id: u32,
    ok: u32,
    failed: u32,
    lists: u32,
    partial: u32,
}
static TRACE: std::sync::Mutex<[Trace; 128]> = std::sync::Mutex::new(
    [Trace {
        filing: 0,
        id: 0,
        ok: 0,
        failed: 0,
        lists: 0,
        partial: 0,
    }; 128],
);
/// Who wears the outfit from now on, to keep two people side by side from looking alike.
pub(super) fn dressed(regs: &Regs) {
    let mut b = [0; 12];
    if settings::rules() != 0 && mem::bytes(regs.rdx as usize, &mut b) {
        stock::crowd::dressed(regs.rcx as usize, (word(&b, 4), word(&b, 0)));
    }
}
pub(super) fn observe(regs: &Regs) {
    let mut b = [0; 12];
    if !mem::bytes(regs.rdx as usize, &mut b) || b[8] != 4 {
        return;
    }
    let sp = std::ptr::addr_of!(regs.ret) as usize;
    REQUEST.with(|c| c.set((sp, word(&b, 4), word(&b, 0))));
    REQUESTS.fetch_add(1, Relaxed);
}
unsafe extern "C" fn returned(r: *mut Regs, _: usize, _: usize) {
    let _spent = crate::spent::on(crate::spent::DRESSED);
    let sp = unsafe { std::ptr::addr_of!((*r).ret) as usize } + 0x148;
    REQUEST.with(|c| {
        let (expected, filing, id) = c.get();
        if expected != sp {
            return;
        }
        c.set((0, 0, 0));
        let ok = unsafe { (*r).rax as u8 } != 0;
        refresh::accepted(sp, ok);
        if ok { &ACCEPTED } else { &REJECTED }.fetch_add(1, Relaxed);
        trace(filing, id, |t| {
            if ok {
                t.ok = t.ok.saturating_add(1);
            } else {
                t.failed = t.failed.saturating_add(1);
            }
        });
    });
}
fn trace(filing: u32, id: u32, record: impl FnOnce(&mut Trace)) {
    if id == 0 {
        return;
    }
    if let Ok(mut traces) = TRACE.try_lock() {
        if let Some(t) = traces
            .iter_mut()
            .find(|x| x.id == 0 || (x.filing == filing && x.id == id))
        {
            t.id = id;
            t.filing = filing;
            record(t);
        }
    }
}
/// "Report a miss": the outfits checked in the last 90 seconds go to the log.
pub(super) fn report_miss() -> usize {
    tailor::recent::report()
}
pub(super) fn summary() {
    let mut text = format!(
        "Clothing mask={:04x} builds={} requests={} accepted={} refused={} {}",
        settings::rules(),
        BUILDS.load(Relaxed),
        REQUESTS.load(Relaxed),
        ACCEPTED.load(Relaxed),
        REJECTED.load(Relaxed),
        tailor::report()
    );
    if let Ok(mut trace) = TRACE.try_lock() {
        use std::fmt::Write;
        for t in trace.iter_mut().filter(|t| t.id != 0) {
            let _ = write!(
                text,
                " {:08x}/{:08x} ok={} refused={} evaluated={} retained={}",
                t.filing, t.id, t.ok, t.failed, t.lists, t.partial
            );
            *t = Trace::default();
        }
    }
    text.push_str(&format!(" {} {}", tailor::details(), choice::details()));
    text.push(' ');
    text.push_str(&refresh::summary());
    // The log restarts past 4 MB: skip a line that repeats the last one
    // (the frame count alone does not make it new).
    static LAST: std::sync::Mutex<String> = std::sync::Mutex::new(String::new());
    let key = without_ticks(&text);
    if let Ok(mut last) = LAST.lock() {
        if *last == key {
            return;
        }
        *last = key;
    }
    crate::log(&text);
}
fn without_ticks(text: &str) -> String {
    let Some(i) = text.find(" ticks=") else {
        return text.to_string();
    };
    let end = text[i + 1..].find(' ').map_or(text.len(), |j| i + 1 + j);
    format!("{}{}", &text[..i], &text[end..])
}
#[test]
fn repeated_summaries_ignore_the_frame_count() {
    assert_eq!(
        without_ticks("a=1 live_unready=0 ticks=206 warmed=35"),
        "a=1 live_unready=0 warmed=35"
    );
    assert_eq!(without_ticks("a=1 ticks=9"), "a=1");
    assert_eq!(without_ticks("a=1"), "a=1");
}
pub(super) fn install(base: usize, p: &mut Vec<crate::hook::Patch>) -> Result<(), String> {
    LazyLock::force(&INDEX);
    refresh::init();
    p.extend(profile::install(base));
    tailor::install(base, p)?;
    p.extend(choice::install(base));
    p.push(crate::hook::hook_mid(
        base + RETURN,
        RETURN_BYTES,
        returned,
        "outfit request result",
    )?);
    Ok(())
}
