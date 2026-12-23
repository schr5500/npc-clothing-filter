//! Pictures in the world (posters, billboards, magazine covers, photos on walls): a picture the
//! filters hide is never loaded. The game reads every texture from its texture packs through
//! DirectStorage, one request per chunk (a mip, or the small mips together); a chunk of a
//! catalogued picture is known by its place in the pack and its stored size. When the filters
//! hide that picture, the request is turned into a copy from a block of one flat neutral colour
//! of the same format and size: the game gets a plain grey picture instead of reading and
//! unpacking the real one. Nothing is stored per picture and nothing is written to the game's
//! files; with the mod off (or the filter off) every request goes through untouched.
//!
//! The table (`pictures.bin`, made offline from the reviewed textures):
//! "PICS", version 2, n, caps[3] (size of the flat blocks per format: BC1, BC3, BC7), then n sorted
//! u64 keys (`offset | stored << 40`, the size cut to 24 bits) and n u32 infos (`cats | women levels
//! << 8 | men levels << 16 | format << 24`, + 3 when the picture is cut to a shape; levels and cats
//! bits 0 to 3 as the scene table's, see `speech::hides`; bits 4 to 7 the words written on it).
//! Chunks larger than the blocks follow: m, m rows (format, size, start, length), and for each a
//! short zlib stream of the flat block, which the runner unpacks itself.
//!
//! The hook: the runtimes hand the game one method table for all DirectStorage queues; a queue is
//! made once to find that table and its "enqueue request" entry is pointed at ours (so queues the
//! game made before the mod started are covered too).

use std::ffi::c_void;
use std::sync::atomic::{AtomicU64, AtomicUsize, Ordering::Relaxed};
use std::sync::OnceLock;

use windows_sys::Win32::System::Memory::{VirtualProtect, PAGE_READWRITE};

use crate::parts::{State, Started, NO_TABLE, OTHER_WAY};
use crate::settings;

static TABLE: &[u8] = include_bytes!("pictures.bin");

/// The game's import of `DStorageGetFactory` (XCRDAPI.dll), filled by the runtime.
const GET_FACTORY_IMPORT: usize = 0x679_3FB8;
const FACTORY_IID: [u8; 16] = [
    0x11, 0x9d, 0x95, 0x62, 0x5f, 0xd4, 0x84, 0x48, 0xa0, 0xa3, 0xf7, 0x86, 0x2e, 0xa2, 0x43, 0xae,
];

const ZLIB: u64 = 1;
const BCPACK: u64 = 0xf << 1;
const PAGE_DESTINATION: u64 = 1 << 21;
const MEMORY_SOURCE: u64 = 1 << 22;

/// A read request as the game builds it (0x48 bytes).
#[repr(C)]
#[derive(Clone, Copy)]
struct Request {
    options: u64,
    destination: *mut c_void,
    page_offset: u64,
    destination_size: u32,
    source: *const c_void,
    offset: u64,
    source_size: u32,
    intermediate_size: u32,
    tag: u64,
    name: *const u8,
}
const _: () = assert!(std::mem::size_of::<Request>() == 0x48);

#[repr(C)]
struct QueueDesc {
    source_type: u64,
    capacity: u16,
    priority: i8,
    name: *const u8,
    unknown: u64,
}

static REAL: AtomicUsize = AtomicUsize::new(0);
static SEEN: AtomicU64 = AtomicU64::new(0);
/// Every request through our entry, catalogued or not: none at all means the runner loads
/// textures another way.
static CALLS: AtomicU64 = AtomicU64::new(0);
static ACTIVE: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);
static SINCE: std::sync::OnceLock<std::time::Instant> = std::sync::OnceLock::new();
static TOLD: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);

/// A line for the menu when pictures in the world are not filtered with this runner.
pub(crate) fn notice() -> Option<&'static str> {
    if !ACTIVE.load(Relaxed) {
        return SINCE.get().map(|_| "Posters and pictures in the world are not filtered with this runner (its texture loading is not the one the mod knows). Videos, cutscenes and loading screens are not affected. Details in the log.");
    }
    let quiet = CALLS.load(Relaxed) == 0 && SINCE.get().is_some_and(|t| t.elapsed().as_secs() >= 180);
    if quiet {
        if !TOLD.swap(true, Relaxed) {
            crate::log("pictures: no texture load came through the DirectStorage queue in 3 minutes: this runner loads textures another way, posters are not filtered");
        }
        return Some("Posters and pictures in the world are not filtered with this runner: it loads textures another way. Videos, cutscenes and loading screens are not affected. Details in the log.");
    }
    None
}
static HIDDEN: AtomicU64 = AtomicU64::new(0);
static TOO_BIG: AtomicU64 = AtomicU64::new(0);

fn u32_at(i: usize) -> u32 {
    TABLE.get(i..i + 4).map_or(0, |b| u32::from_le_bytes(b.try_into().unwrap()))
}

pub(crate) fn entries() -> usize {
    if TABLE.len() < 24 || &TABLE[..4] != b"PICS" || u32_at(4) != 2 {
        return 0;
    }
    let n = u32_at(8) as usize;
    if TABLE.len() < 24 + n * 12 {
        return 0;
    }
    n
}

fn key_at(i: usize) -> u64 {
    u64::from_le_bytes(TABLE[24 + i * 8..32 + i * 8].try_into().unwrap())
}

pub(crate) fn key(offset: u64, stored: u32) -> u64 {
    offset | u64::from(stored & 0xff_ffff) << 40
}

/// Whether the filters hide a picture: by what it shows, or by the words on it (the switches for
/// words on screen).
pub(crate) fn hides(info: u32, media: usize, rules: usize) -> bool {
    crate::speech::hides(u64::from(info & 0xff_ff0f), media, rules)
        || info >> 4 & 0xf & u32::from(crate::media::text_bits(media)) != 0
}

/// The info of a catalogued chunk.
pub(crate) fn find(key: u64) -> Option<u32> {
    let n = entries();
    let (mut lo, mut hi) = (0, n);
    while lo < hi {
        let mid = (lo + hi) / 2;
        match key_at(mid).cmp(&key) {
            std::cmp::Ordering::Less => lo = mid + 1,
            std::cmp::Ordering::Greater => hi = mid,
            std::cmp::Ordering::Equal => return Some(u32_at(24 + n * 8 + mid * 4)),
        }
    }
    None
}

/// One block of flat mid grey (opaque) per format: BC1 (twice, 16 bytes), BC3, BC7 (mode 6); then
/// the same formats fully see-through, for pictures cut to a shape (stickers, round portraits).
pub(crate) const BLOCKS: [[u8; 16]; 6] = [
    [0x10, 0x84, 0x10, 0x84, 0, 0, 0, 0, 0x10, 0x84, 0x10, 0x84, 0, 0, 0, 0],
    [0xff, 0xff, 0, 0, 0, 0, 0, 0, 0x10, 0x84, 0x10, 0x84, 0, 0, 0, 0],
    bc7_flat(64, 127),
    [0, 0, 0, 0, 0xff, 0xff, 0xff, 0xff, 0, 0, 0, 0, 0xff, 0xff, 0xff, 0xff],
    [0, 0, 0, 0, 0, 0, 0, 0, 0x10, 0x84, 0x10, 0x84, 0, 0, 0, 0],
    bc7_flat(64, 0),
];

/// A BC7 mode 6 block whose two endpoints are both (c, c, c, a) with p-bits 1 and every index 0.
pub(crate) const fn bc7_flat(c: u64, a: u64) -> [u8; 16] {
    // Bits from the lowest: mode 6 (6 zeros, a one), R0 R1 G0 G1 B0 B1 A0 A1 (7 bits each),
    // P0 P1, then 63 index bits (all 0).
    let mut lo: u64 = 1 << 6;
    let mut at = 7;
    let mut k = 0;
    while k < 8 {
        let v = if k < 6 { c } else { a };
        lo |= v << at;
        at += 7;
        k += 1;
    }
    lo |= 1 << at; // P0 (bit 63)
    let hi: u64 = 1; // P1 (bit 64)
    let mut out = [0u8; 16];
    let mut i = 0;
    while i < 8 {
        out[i] = (lo >> (8 * i)) as u8;
        out[8 + i] = (hi >> (8 * i)) as u8;
        i += 1;
    }
    out
}

/// The packed flat stream for a chunk larger than its format's block; its size must fit exactly.
fn packed(format: u32, size: u32) -> Option<&'static [u8]> {
    let m = 24 + entries() * 12;
    (0..u32_at(m) as usize).map(|i| m + 4 + i * 16).find(|&r| u32_at(r) == format && u32_at(r + 4) == size).and_then(|r| {
        let at = u32_at(r + 8) as usize;
        TABLE.get(at..at + u32_at(r + 12) as usize)
    })
}

/// What a hidden chunk is read from: its address, its bytes and the options that unpack it. The
/// flat buffer for a format (1 BC1, 2 BC3, 3 BC7; 4 to 6 the same, see-through) is made once at
/// its table's size and kept for the session (requests read it after the call returns).
fn flat(format: u32, size: u32) -> Option<(*const c_void, u32, u64)> {
    static BUFS: [OnceLock<Box<[u8]>>; 6] = [const { OnceLock::new() }; 6];
    let f = format.checked_sub(1)? as usize;
    if f > 5 {
        return None;
    }
    let cap = u32_at(12 + 4 * (f % 3)) as usize;
    if size as usize > cap {
        let Some(z) = packed(format, size) else {
            TOO_BIG.fetch_add(1, Relaxed);
            return None;
        };
        return Some((z.as_ptr().cast(), z.len() as u32, ZLIB));
    }
    let buf = BUFS[f].get_or_init(|| {
        let mut b = vec![0u8; cap.div_ceil(16) * 16].into_boxed_slice();
        for c in b.chunks_exact_mut(16) {
            c.copy_from_slice(&BLOCKS[f]);
        }
        b
    });
    Some((buf.as_ptr().cast(), size, 0))
}

/// The same request, filled with the flat colour instead of the picture.
fn flat_read(r: &Request, format: u32) -> Option<Request> {
    let (source, source_size, unpack) = flat(format, r.destination_size)?;
    let options = (r.options & !(ZLIB | BCPACK)) | MEMORY_SOURCE | unpack;
    Some(Request { options, source, offset: 0, source_size, intermediate_size: 0, ..*r })
}

type Enqueue = unsafe extern "system" fn(*mut c_void, *const Request);

/// Full log: each catalogued chunk the first time it is read, so a check in game shows which
/// pictures (by their place in the packs) went through here and whether they were hidden.
fn first_sight(key: u64, info: u32, hide: bool) {
    static SEEN_KEYS: std::sync::Mutex<Option<std::collections::HashSet<u64>>> = std::sync::Mutex::new(None);
    if let Ok(mut s) = SEEN_KEYS.try_lock() {
        if s.get_or_insert_with(Default::default).insert(key) {
            crate::media::note(format!("picture {key:014x} info={info:08x} hidden={}", u8::from(hide)));
        }
    }
}

unsafe extern "system" fn enqueue(queue: *mut c_void, request: *const Request) {
    let _spent = crate::spent::on(crate::spent::PICTURES);
    let real: Enqueue = unsafe { std::mem::transmute(REAL.load(Relaxed)) };
    CALLS.fetch_add(1, Relaxed);
    if let Some(r) = unsafe { request.as_ref() } {
        if r.options & (MEMORY_SOURCE | PAGE_DESTINATION) == 0 && r.source_size != 0 {
            // A loading screen's stream with a hidden layer: the same stream unpacked, cleared.
            if let Some(src) = crate::loading::cleared_source(r.offset, r.source_size, r.destination_size) {
                let mut c = *r;
                c.options = (r.options & !(ZLIB | BCPACK)) | MEMORY_SOURCE;
                c.source = src;
                c.offset = 0;
                c.source_size = r.destination_size;
                c.intermediate_size = 0;
                return unsafe { real(queue, &c) };
            }
            if let Some(info) = find(key(r.offset, r.source_size)) {
                SEEN.fetch_add(1, Relaxed);
                let media = settings::media();
                let hide = hides(info, media, settings::rules());
                if crate::FULL_LOG {
                    first_sight(key(r.offset, r.source_size), info, hide);
                }
                if hide {
                    if let Some(c) = flat_read(r, info >> 24) {
                        HIDDEN.fetch_add(1, Relaxed);
                        return unsafe { real(queue, &c) };
                    }
                }
            }
        }
    }
    unsafe { real(queue, request) }
}

/// Points the queues' "enqueue request" at ours. Returns a line for the log.
pub(crate) fn install(base: usize) -> Started {
    let off = |detail: String| (State::Off(OTHER_WAY), detail);
    SINCE.get_or_init(std::time::Instant::now);
    let n = entries();
    if n == 0 {
        return (State::Off(NO_TABLE), "pictures: no table".into());
    }
    unsafe {
        let get = std::ptr::read_volatile((base + GET_FACTORY_IMPORT) as *const usize);
        if get == 0 {
            return off("pictures: the DirectStorage import is empty: left out".into());
        }
        let get: unsafe extern "system" fn(*const [u8; 16], *mut *mut c_void) -> i32 =
            std::mem::transmute(get);
        let mut factory: *mut c_void = std::ptr::null_mut();
        let hr = get(&FACTORY_IID, &mut factory);
        if hr < 0 || factory.is_null() {
            return off(format!("pictures: no DirectStorage factory ({hr:#x}): left out"));
        }
        let fvt = *(factory as *const *const usize);
        let create: unsafe extern "system" fn(
            *mut c_void,
            *const QueueDesc,
            *const [u8; 16],
            *mut *mut c_void,
        ) -> i32 = std::mem::transmute(*fvt.add(0x50 / 8));
        let desc = QueueDesc {
            source_type: 0,
            capacity: 1,
            priority: 0,
            name: b"content filter probe\0".as_ptr(),
            unknown: 1,
        };
        let mut queue: *mut c_void = std::ptr::null_mut();
        let hr = create(factory, &desc, &[0u8; 16], &mut queue);
        if hr < 0 || queue.is_null() {
            return off(format!("pictures: no probe queue ({hr:#x}): left out"));
        }
        let qvt = *(queue as *const *mut usize);
        let slot = qvt.add(0x18 / 8);
        let mut patched = false;
        if *slot != enqueue as *const () as usize {
            REAL.store(*slot, Relaxed);
            let mut old = 0;
            if VirtualProtect(slot as _, 8, PAGE_READWRITE, &mut old) != 0 {
                std::ptr::write_volatile(slot, enqueue as *const () as usize);
                VirtualProtect(slot as _, 8, old, &mut old);
                patched = true;
            }
        }
        let release: unsafe extern "system" fn(*mut c_void) -> u32 = std::mem::transmute(*qvt.add(2));
        release(queue);
        SINCE.get_or_init(std::time::Instant::now);
        ACTIVE.store(patched, Relaxed);
        if patched {
            (State::On, format!("{n} chunks of catalogued pictures watched at texture load"))
        } else {
            off("pictures: the queue table could not be changed: left out".into())
        }
    }
}

pub(crate) fn details() -> String {
    format!(
        "picture_requests={} picture_chunks_seen={} picture_chunks_hidden={} picture_too_big={}",
        CALLS.load(Relaxed),
        SEEN.load(Relaxed),
        HIDDEN.load(Relaxed),
        TOO_BIG.load(Relaxed)
    )
}

/// The info of every picture, for the tests.
#[cfg(test)]
pub(crate) fn all_infos() -> Vec<u64> {
    let n = entries();
    (0..n).map(|i| u64::from(u32_at(24 + n * 8 + i * 4) & 0xff_ffff)).collect()
}
#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn table_is_sorted() {
        let n = entries();
        assert!(n > 0);
        assert!((1..n).all(|i| key_at(i - 1) < key_at(i)));
        assert_eq!(find(key_at(n / 2)), Some(u32_at(24 + n * 8 + n / 2 * 4)));
        assert!((0..3).all(|f| u32_at(12 + 4 * f) % 16 == 0));
        // Every picture has a flat block to stand for it.
        assert!((0..n).all(|i| (1..=6).contains(&(u32_at(24 + n * 8 + i * 4) >> 24))));
    }

    /// The three club photo dictionaries (offset, stored size): stored sizes past 24 bits.
    const CLUB: [(u64, u32); 3] = [(87_896_640, 27_997_977), (116_421_184, 27_917_971), (59_376_192, 27_966_081)];
    const CLUB_SIZE: u32 = 33_226_752;

    #[test]
    fn club_photos_are_found_and_follow_their_levels() {
        use crate::settings::{LEVELS, MEDIA_SCENES, MEDIA_SEX_SCENES};
        for (i, (offset, stored)) in CLUB.into_iter().enumerate() {
            let info = find(key(offset, stored)).expect("club photos");
            assert_eq!(info, 3 << 24 | (1 << 3 | 1 << 6) << 8 | if i == 1 { 4 } else { 0 });
            assert!(hides(info, MEDIA_SCENES, LEVELS[0][3]) && hides(info, MEDIA_SCENES, LEVELS[0][6]));
            assert!(!hides(info, MEDIA_SCENES, LEVELS[1][3]) && !hides(info, 0, LEVELS[0][3]));
            assert_eq!(hides(info, MEDIA_SEX_SCENES, 0), i == 1);
        }
    }

    /// Second textures of a print that is tagged elsewhere, and small people in interface pictures:
    /// all were missed once.
    #[test]
    fn copies_and_small_people_are_tagged() {
        for (offset, stored, info) in [
            (355_732_480, 2_848, 0x600_8000), // patches, one bare figure
            (352_348_160, 13_482, 0x500_4800), // bikini
            (113_481_216, 12_332, 0x600_0800), // mermaid
            (52_178_688, 3_022, 0x600_0600), // crop top
            (383_833_600, 95_787, 0x101_0200), // short sleeves behind, sleeveless woman
            (477_995_008, 86_440, 0x101_0000), // short sleeves
        ] {
            let now = find(key(offset, stored)).unwrap();
            assert_eq!((now & info & 0xff_ffff, now >> 24), (info & 0xff_ffff, info >> 24), "{offset}: {now:x}");
        }
    }

    /// Every packed stream gives exactly its size in flat blocks: longer would fail in the runner,
    /// shorter would leave old memory in the texture.
    #[test]
    fn packed_streams_are_flat_and_exact() {
        let m = 24 + entries() * 12;
        let rows: Vec<(u32, u32)> = (0..u32_at(m) as usize).map(|i| (u32_at(m + 4 + i * 16), u32_at(m + 8 + i * 16))).collect();
        assert!(rows.contains(&(3, CLUB_SIZE)) && rows.contains(&(6, 4 << 20)));
        for (format, size) in rows {
            let z = packed(format, size).unwrap();
            let out = miniz_oxide::inflate::decompress_to_vec_zlib(z).unwrap();
            assert_eq!(out.len(), size as usize);
            assert!(out.chunks_exact(16).all(|b| b == BLOCKS[format as usize - 1]));
            assert!(packed(format, size - 16).is_none() && packed(format, size + 16).is_none());
        }
    }

    /// The request the runner gets for a hidden club photo, and what working it out costs.
    #[test]
    fn a_hidden_club_photo_is_a_packed_read_from_memory() {
        let (offset, source_size) = CLUB[0];
        let own = Request {
            options: ZLIB,
            destination: std::ptr::null_mut(),
            page_offset: 7,
            destination_size: CLUB_SIZE,
            source: std::ptr::without_provenance(0x1234),
            offset,
            source_size,
            intermediate_size: 0,
            tag: 9,
            name: std::ptr::null(),
        };
        let t = std::time::Instant::now();
        let info = find(key(own.offset, own.source_size)).unwrap();
        assert!(hides(info, crate::settings::MEDIA_SCENES, crate::settings::LEVELS[0][3]));
        let c = flat_read(&own, info >> 24).unwrap();
        let took = t.elapsed();
        println!("club photo request: {took:?}");
        assert!(took.as_micros() < 1000, "{took:?}");
        let z = packed(3, CLUB_SIZE).unwrap();
        assert_eq!((c.options, c.source, c.offset, c.source_size), (ZLIB | MEMORY_SOURCE, z.as_ptr().cast(), 0, z.len() as u32));
        assert_eq!((c.page_offset, c.destination_size, c.tag), (7, CLUB_SIZE, 9));
        // Any other size is left alone; a picture that fits the block is copied, not unpacked.
        assert!(flat_read(&Request { destination_size: CLUB_SIZE - 16, ..own }, 3).is_none());
        let c = flat_read(&Request { destination_size: 65_536, options: ZLIB | BCPACK, ..own }, 6).unwrap();
        assert_eq!((c.options, c.source_size), (MEMORY_SOURCE, 65_536));
    }

    #[test]
    fn bc7_block_is_mode6_grey() {
        let b = BLOCKS[2];
        assert_eq!(b[0] & 0x7f, 0x40); // mode 6
        let lo = u64::from_le_bytes(b[..8].try_into().unwrap());
        let field = |k: u32| (lo >> (7 + 7 * k)) & 0x7f;
        assert!((0..6).all(|k| field(k) == 64));
        assert!((6..8).all(|k| field(k) == 127));
        assert_eq!(lo >> 63, 1);
        assert_eq!(b[8], 1);
        assert!(b[9..].iter().all(|&x| x == 0));
    }
}
