//! Clothing hooks: the game dresses a character, the filter checks the outfit. Callbacks never swap the player.
use std::sync::atomic::{AtomicBool, AtomicU64, AtomicUsize, Ordering::Relaxed};

use crate::hook::{self, Patch, Regs};
use crate::mem;
#[path = "npc.rs"]
mod npc;
use crate::settings;
fn say(text: std::fmt::Arguments) {
    crate::log(&text.to_string());
}

/// Where the game keeps its models: a key-to-number map and the models' records.
const MAP_COUNT: usize = 0x076d_5cd4;
const MAP_BUCKETS: usize = 0x076d_5cd8;
const IN_USE: usize = 0x076d_5cc0;
const RECORDS: usize = 0x076d_5c98;
const STRIDE: usize = 0x076d_5ca0;
const BUCKET: usize = 0x58;
const NO_MODEL: u32 = 0x3f_ffff;

const LOCAL_PLAYER: usize = 0x0ab5_6e38;
/// The make-the-player routine: `push rsi; push rdi; push rbx; sub rsp, 0x1c0`.
const CREATE_PLAYER: usize = 0x0267_38d0;
const CREATE_PLAYER_PROLOGUE: [u8; 10] =
    [0x56, 0x57, 0x53, 0x48, 0x81, 0xEC, 0xC0, 0x01, 0x00, 0x00];
const APPLY_OUTFIT: usize = 0x0277_8520;
const APPLY_OUTFIT_PROLOGUE: [u8; 19] = [
    0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x55, 0x53, 0x48, 0x81, 0xEC, 0x08,
    0x01, 0x00, 0x00,
];
const BUILD_PED: usize = 0x00dc_3fb0;
const BUILD_PED_PROLOGUE: [u8; 14] = [
    0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x56, 0x57, 0x55, 0x53, 0x48, 0x83, 0xEC, 0x60,
];
const EVERY_FRAME_SITE: usize = 0x021f_1fe4;
const EVERY_FRAME_TARGET: usize = 0x00c4_ce10;
/// The game's task that takes every outfit record one step further, once a frame. The site
/// above comes only about once a second.
const FRAME_SITE: usize = 0x0279_fbd8;
const FRAME_TARGET: usize = 0x0279_f920;
/// Asks for a character's files without waiting for them: `fn(ticket, model, look, flags,
/// reason, 1, 1, chosen)`, as LOAD_LOOK (0x05ba_fa20) calls it before it halts the game until
/// they are in.
const REQUEST: usize = 0x007a_0f90;
const REQUEST_CODE: [u8; 16] = [
    0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x55, 0x53, 0x48, 0x83, 0xec, 0x38,
];
const OUTFIT_RECORD_OF: usize = 0x0277_8940;
const DRESS: usize = 0x019e_4e60;
/// Where a model record keeps the hash its outfits are filed under.
const RECORD_WARDROBE: usize = 0x21c;
#[cfg(test)]
const LUCIA_KEY: u64 = 0x6b13_b6b4_3f95_9856;
#[cfg(test)]
const JASON_KEY: u64 = 0xfbf1_dae4_1545_b75d;
/// The game's count of its frames: all of them, and those outside a pause (what its
/// GetFrameCount gives). And the loading screen on now, 0 for none.
const ALL_FRAMES: usize = 0x0a94_378c;
const PLAY_FRAMES: usize = 0x0abb_ef44;
const LOADING: usize = 0x0745_3ed0;
static BASE: AtomicUsize = AtomicUsize::new(0);
static IN_TICK: AtomicBool = AtomicBool::new(false);
static TICKS: AtomicU64 = AtomicU64::new(0);
static IN_FRAME: AtomicBool = AtomicBool::new(false);
static FRAMES: AtomicU64 = AtomicU64::new(0);
/// Only called on the game tick with a validated ped and a persistent look buffer.
fn dress_now(player: u64, look: usize, what: &str) -> bool {
    // SAFETY: two of the game's routines with the arguments its own code gives them.
    let (record_of, dress): (OutfitRecordOf, Dress) = unsafe {
        (
            std::mem::transmute(at(OUTFIT_RECORD_OF)),
            std::mem::transmute(at(DRESS)),
        )
    };
    // SAFETY: as above, on the game's own thread.
    let record = unsafe { record_of(look as *const u8) } as usize;
    let Some(token) = record
        .checked_add(0x3d8)
        .filter(|_| record >= 0x10000)
        .and_then(mem::u64)
    else {
        say(format_args!(
            "  the outfit record of {what} was not found: it shows when the game next dresses them"
        ));
        return false;
    };
    let blocks = [[0u8; 32]; 2];
    // SAFETY: as above; the blocks are ours and empty.
    let done = unsafe {
        dress(
            player,
            look as *const u8,
            2,
            token,
            blocks[0].as_ptr(),
            blocks[1].as_ptr(),
        )
    };
    done != 0
}
fn at(rva: usize) -> usize {
    BASE.load(Relaxed) + rva
}

#[derive(Clone, Copy)]
struct Model {
    number: u32,
    record: usize,
}

fn record_of(number: u32) -> Option<usize> {
    if number == NO_MODEL {
        return None;
    }
    let in_use = mem::u64(at(IN_USE))? as usize;
    if mem::u8(in_use + (number >> 3) as usize)? >> (number & 7) & 1 == 0 {
        return None;
    }
    let records = mem::u64(at(RECORDS))? as usize;
    let stride = mem::u32(at(STRIDE))? as usize;
    if records == 0 {
        return None;
    }
    let record = mem::u64(records + number as usize * stride)? as usize;
    (record != 0).then_some(record)
}

/// The model of `key`, the way the game's own lookup goes through its map.
fn lookup(key: u64) -> Option<Model> {
    let buckets = u64::from(mem::u32(at(MAP_COUNT))?);
    if key == 0 || buckets == 0 {
        return None;
    }
    let bucket = at(MAP_BUCKETS) + (key % buckets) as usize * BUCKET;
    let entries = (mem::u32(bucket + 4)? as usize).min(1 << 20);
    let (keys, numbers) = (
        mem::u64(bucket + 8)? as usize,
        mem::u64(bucket + 0x18)? as usize,
    );
    let i = (0..entries).find(|&i| mem::u64(keys + i * 8) == Some(key))?;
    let number = mem::u32(numbers + i * 4)? & NO_MODEL;
    Some(Model {
        number,
        record: record_of(number)?,
    })
}

fn local_player() -> u64 {
    mem::u64(at(LOCAL_PLAYER)).unwrap_or(0)
}

type Request = unsafe extern "C" fn(*mut u8, *const u32, *const u8, *const u32, u8, u8, u8, *mut u8);
type OutfitRecordOf = unsafe extern "C" fn(*const u8) -> u64;
type Dress = unsafe extern "C" fn(u64, *const u8, u8, u64, *const u8, *const u8) -> u8;

fn request_files() -> Request {
    unsafe { std::mem::transmute(at(REQUEST)) }
}






// Exclude both protagonists even if an older INI or wardrobe requests a different look.
#[cfg(test)]
fn player_record(record: usize) -> bool {
    matches!(
        record.checked_add(0x60).and_then(mem::u64),
        Some(LUCIA_KEY | JASON_KEY)
    )
}
unsafe extern "C" fn outfit_entered(regs: *mut Regs) {
    let _spent = crate::spent::on(crate::spent::DRESS);
    let regs = unsafe { &mut *regs };
    if regs.rcx < 0x10000 {
        return;
    }
    let Some(record) = (regs.rcx as usize).checked_add(0x20).and_then(mem::u64) else {
        return;
    };
    if record < 0x10000 {
        return;
    }
    {
        npc::refresh::capture(regs, record as usize);
        npc::observe(regs);
        npc::dressed(regs);
    }
}
unsafe extern "C" fn build_entered(regs: *mut Regs) {
    let _spent = crate::spent::on(crate::spent::BUILD);
    let regs = unsafe { &mut *regs };
    let n = regs.rcx as u32 & NO_MODEL;
    {
        // The population table excludes both player keys. No request to load a
        // protagonist's files is made here or in the dress callback.
        if n != NO_MODEL {
            npc::building(n);
        }
    }
}
unsafe extern "C" fn create_entered(_regs: *mut Regs) {
    if IN_TICK.load(Relaxed) {
        return;
    }
    {
        npc::reset();
    }
}
unsafe extern "C" fn tick(_regs: *mut Regs) {
    let _spent = crate::spent::on(crate::spent::TICK);
    if IN_TICK.swap(true, Relaxed) {
        return;
    }
    if TICKS.fetch_add(1, Relaxed) == 0 {
        note_thread("dress");
    }
    npc::refresh::tick();
    IN_TICK.store(false, Relaxed);
}
unsafe extern "C" fn frame(_regs: *mut Regs) {
    let _spent = crate::spent::on(crate::spent::FRAME);
    if IN_FRAME.swap(true, Relaxed) {
        return;
    }
    if FRAMES.fetch_add(1, Relaxed) == 0 {
        note_thread("outfit");
    }
    if crate::FULL_LOG {
        // SAFETY: three numbers in the data of the game's image, which is there while it runs.
        let read = |rva| unsafe { std::ptr::read_volatile(at(rva) as *const u32) };
        crate::spent::step(read(ALL_FRAMES), read(PLAY_FRAMES), read(LOADING) != 0);
    }
    npc::prepare();
    IN_FRAME.store(false, Relaxed);
}
fn note_thread(which: &str) {
    // SAFETY: no arguments, no effects.
    let id = unsafe { windows_sys::Win32::System::Threading::GetCurrentThreadId() };
    say(format_args!("first {which} update, on thread {id}"));
}
/// The clothing hooks: all of them, or none.
pub fn install(base: usize) -> Result<String, String> {
    BASE.store(base, Relaxed);
    let patches: Vec<Patch> = vec![
        hook::hook_entry(
            base + APPLY_OUTFIT,
            &APPLY_OUTFIT_PROLOGUE,
            outfit_entered,
            "dress hook",
        )?,
        hook::hook_entry(
            base + BUILD_PED,
            &BUILD_PED_PROLOGUE,
            build_entered,
            "build hook",
        )?,
        hook::hook_entry(
            base + CREATE_PLAYER,
            &CREATE_PLAYER_PROLOGUE,
            create_entered,
            "session hook",
        )?,
        hook::redirect_call(
            base + EVERY_FRAME_SITE,
            base + EVERY_FRAME_TARGET,
            tick,
            false,
            "dress update hook",
        )?,
        hook::redirect_call(
            base + FRAME_SITE,
            base + FRAME_TARGET,
            frame,
            false,
            "every-frame hook",
        )?,
    ];

    let patches = {
        let mut p = patches;
        npc::install(base, &mut p)?;
        p
    };
    hook::write_live(&patches)?;
    Ok(format!("{} hooks", patches.len()))
}
pub fn playing() -> bool {
    npc::profile::playing()
}
pub fn settle() {
    npc::settle();
}
pub fn report_miss() -> usize {
    npc::report_miss()
}
pub fn report() {
    npc::summary();
}
/// A place of the game's code: it runs only where its page may be executed.
pub fn probe() -> usize {
    DRESS
}
/// What an image's code looks like at the places the mod knows.
#[derive(Clone, Copy, PartialEq, Debug)]
pub enum Code {
    /// All as this build has it.
    Ready,
    /// This build, with some places not (yet) as it has them: still being set up, or held by
    /// another mod. That many are right.
    Held(usize),
    /// Not the image the game runs.
    Other,
}
/// The clothing and the media places together: whatever another mod holds, a third of them being
/// right tells the running image from a copy laid out as the file is, where none is.
fn judge(right: usize, all: usize) -> Code {
    match right {
        n if n == all => Code::Ready,
        n if n * 3 >= all => Code::Held(n),
        _ => Code::Other,
    }
}
pub fn code(base: usize) -> Code {
    let check = |rva: usize, bytes: &[u8]| {
        let mut b = vec![0u8; bytes.len()];
        mem::bytes(base + rva, &mut b) && b == bytes
    };
    let call = |site: usize, target: usize| {
        let mut b = [0u8; 5];
        mem::bytes(base + site, &mut b) && hook::is_call_to(&b, base + site, base + target)
    };
    let clothing = [
        check(DRESS, &[0x56, 0x57, 0x53, 0x48, 0x81, 0xec, 0x90, 0, 0, 0]),
        check(
            OUTFIT_RECORD_OF,
            &[0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x30],
        ),
        call(DRESS + 0x68, APPLY_OUTFIT),
        check(APPLY_OUTFIT, &APPLY_OUTFIT_PROLOGUE),
        check(BUILD_PED, &BUILD_PED_PROLOGUE),
        check(CREATE_PLAYER, &CREATE_PLAYER_PROLOGUE),
        call(EVERY_FRAME_SITE, EVERY_FRAME_TARGET),
        call(FRAME_SITE, FRAME_TARGET),
    ];
    let media = [&crate::media::PLACES[..], &crate::speech::PLACES, &crate::video::PLACES, &crate::text::PLACES].concat();
    let right = clothing.iter().filter(|c| **c).count() + media.iter().filter(|(at, b)| check(*at, b)).count();
    judge(right, clothing.len() + media.len())
}

#[cfg(test)]
#[test]
fn a_place_held_by_another_mod_does_not_stop_the_start() {
    // 8 clothing places and 7 of the media: either all held by other mods is still this game.
    assert_eq!(judge(15, 15), Code::Ready);
    assert_eq!(judge(14, 15), Code::Held(14));
    assert_eq!(judge(7, 15), Code::Held(7));
    assert_eq!(judge(0, 15), Code::Other);
    // No code of this game at all: an address that cannot be read.
    assert_eq!(code(0), Code::Other);
}

#[cfg(test)]
#[test]
fn protagonists_have_correct_policy() {
    let mut rec = [0u64; 13];
    let models = include_bytes!("population.bin");
    for key in [LUCIA_KEY, JASON_KEY] {
        rec[12] = key;
        assert!(player_record(rec.as_ptr() as usize));
        assert_eq!(
            models
                .chunks_exact(9)
                .find(|m| m[..8] == key.to_le_bytes())
                .unwrap()[8],
            if key == LUCIA_KEY { 1 } else { 2 }
        );
    }
    rec[12] = 0xf46eb42f183dd48b;
    assert!(!player_record(rec.as_ptr() as usize));
}
