//! Verify the source at entry. Commit only fully resolved garments at group exit.
use super::{mem, settings, stock, word, HashMap, LazyLock, Regs};
use crate::hook::{self, Patch};
use std::cell::Cell;
type Piece = (u32, u32);
const COMMON: u32 = 0x44e21c90;
const MAX: usize = 96;
pub(super) fn part((a, t): Piece) -> u8 {
    let data = include_bytes!("parts.bin");
    let (mut lo, mut hi) = (0, data.len() / 9);
    while lo < hi {
        let mid = (lo + hi) / 2;
        let j = mid * 9;
        let p = (word(data, j + 4), word(data, j));
        if p == (t, a) {
            return data[j + 8];
        }
        if p < (t, a) {
            lo = mid + 1
        } else {
            hi = mid
        }
    }
    0
}
use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};
const ENTER: usize = 0x27769a2;
const BEGIN_BYTES: &[u8] = &[0x49, 0xc1, 0xe4, 3, 0x45, 0x31, 0xf6];
const LEAVE: usize = 0x2776a0e;
const END_BYTES: &[u8] = &[0x48, 0x8b, 0x44, 0x24, 0x40];
static SHORT: AtomicUsize = AtomicUsize::new(0);
static SEEN: AtomicUsize = AtomicUsize::new(0);
static UNKNOWN: AtomicUsize = AtomicUsize::new(0);
static KEPT: AtomicUsize = AtomicUsize::new(0);
static MISSED: AtomicUsize = AtomicUsize::new(0);
static CHANGED: AtomicUsize = AtomicUsize::new(0);
static DONE: AtomicUsize = AtomicUsize::new(0);
static MISMATCH: AtomicUsize = AtomicUsize::new(0);
pub(super) fn report() -> String {
    format!("groups={} unindexed={} kept={} committed={} evaluated={} unresolved={} mismatch={} invalid={}",
        SEEN.load(Relaxed),UNKNOWN.load(Relaxed),KEPT.load(Relaxed),CHANGED.load(Relaxed),DONE.load(Relaxed),MISSED.load(Relaxed),MISMATCH.load(Relaxed),SHORT.load(Relaxed))
}
fn replace(slot: u8, upper: bool, lower: bool) -> bool {
    match slot {
        1..=3 => upper,
        4..=6 | 11 => lower,
        7 => upper && lower,
        12 | 13 | 16 | 17 => upper || lower,
        14 => upper,
        15 => lower,
        _ => false,
    }
}

fn check(at: usize, code: &[u8]) -> Result<(), String> {
    let mut found = vec![0u8; code.len()];
    if mem::bytes(at, &mut found) && found == code { Ok(()) } else { Err(format!("code at {at:#x} differs")) }
}
/// As `check`, for a routine that is only called: a jump another mod put at its start runs the
/// game's code too.
fn callable(at: usize, code: &[u8]) -> Result<(), String> {
    let mut b = [0u8; 2];
    if mem::bytes(at, &mut b) && (b[0] == 0xe9 || b == [0xff, 0x25]) { Ok(()) } else { check(at, code) }
}
#[path = "finish.rs"]
mod finish;
#[cfg(feature = "full-log")]
#[path = "proof.rs"]
mod proof;
include!("resolved.rs");
/// Has the game's lists read on its update, not first while an outfit is built.
pub(super) fn lists_ready() {
    rules::lists();
}
pub(super) fn install(base: usize, patches: &mut Vec<Patch>) -> Result<(), String> {
    let mut code = [0u8; 8];
    if !mem::bytes(base + RESOLVE, &mut code) || code != PROLOGUE {
        return Err("component resolver mismatch".into());
    }
    check(base + rules::KIND_OF, &rules::KIND_OF_CODE)?;
    callable(base + finish::CHECK, &finish::CHECK_CODE)?;
    callable(base + finish::WAYS, &finish::WAYS_CODE)?;
    check(base + stock::RECORD_CODE.0, stock::RECORD_CODE.1)?;
    patches.push(hook::hook_pairs(
        base + ENTER,
        BEGIN_BYTES,
        enter,
        "temporary garment list",
    )?);
    patches.push(hook::hook_count(
        base + LEAVE,
        END_BYTES,
        leave,
        "garment iteration end",
    )?);
    #[cfg(feature = "full-log")]
    patches.extend(proof::install(base));
    // Without these, replacements are only what the game has loaded for others.
    match stock::CODE.iter().try_for_each(|&(at, code)| callable(base + at, code)) {
        Ok(()) => stock::start(),
        Err(e) => crate::log(&format!("Clothing: only garments in memory are offered. {e}")),
    }
    Ok(())
}

include!("tailor_tests.rs");
