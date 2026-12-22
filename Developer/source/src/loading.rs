//! Loading screens: a layer of a loading screen (a character, a crowd) that the Women / Men levels
//! hide is made fully transparent, so it is simply not there; the rest of the art stays. The
//! screens' pictures live in `data.rpf` as zlib streams. When the game reads one of the catalogued
//! streams, the bytes it just read are replaced by the same stream re-packed with the hidden
//! layers' blocks transparent, at exactly the same compressed length (padded with empty deflate
//! blocks), so nothing else in the archive moves. Done only while the loading filter is on and a
//! layer of that stream is hidden; every other read goes through untouched.
//!
//! The table (`loading.bin`): "LOAD", version 1, streams n, layers m, data.rpf size (u64); n ×
//! (u64 file offset, u32 compressed length, u32 unpacked length, u32 first layer, u32 layers),
//! sorted by offset; m × (u32 offset in the unpacked stream, u32 length, u32 levels (women << 8,
//! men << 16), u32 format: 3 BC7).
use std::collections::HashMap;
use std::ffi::c_void;
use std::sync::atomic::{AtomicU64, AtomicUsize, Ordering::Relaxed};
use std::sync::Mutex;

use windows_sys::Win32::Storage::FileSystem::{GetFileSizeEx, SetFilePointerEx, FILE_CURRENT};
use windows_sys::Win32::System::Memory::{VirtualProtect, PAGE_READWRITE};

use crate::parts::{State, Started, NO_TABLE, OTHER_WAY};
use crate::settings;

static TABLE: &[u8] = include_bytes!("loading.bin");
const HEADER: usize = 24;
const STREAM: usize = 24;
const LAYER: usize = 16;

fn now_secs() -> u64 {
    static START: std::sync::LazyLock<std::time::Instant> = std::sync::LazyLock::new(std::time::Instant::now);
    START.elapsed().as_secs()
}

static REAL_READ: AtomicUsize = AtomicUsize::new(0);
/// The game's import entry for ReadFile in 1.0.2.1 (api-ms-win-core-file-l1-1-0.dll).
const READ_FILE_RVA: usize = 0x679_3970;
/// Reads that reached a catalogued stream's range (data.rpf or not).
static READS_NEAR: AtomicU64 = AtomicU64::new(0);
static PATCHED: AtomicU64 = AtomicU64::new(0);
static FAILED: AtomicU64 = AtomicU64::new(0);

fn u32_at(i: usize) -> u32 {
    TABLE.get(i..i + 4).map_or(0, |b| u32::from_le_bytes(b.try_into().unwrap()))
}
fn u64_at(i: usize) -> u64 {
    TABLE.get(i..i + 8).map_or(0, |b| u64::from_le_bytes(b.try_into().unwrap()))
}

pub(crate) fn streams() -> usize {
    if TABLE.len() < HEADER || &TABLE[..4] != b"LOAD" || u32_at(4) != 1 {
        return 0;
    }
    let (n, m) = (u32_at(8) as usize, u32_at(12) as usize);
    if TABLE.len() < HEADER + n * STREAM + m * LAYER {
        return 0;
    }
    n
}
fn data_size() -> u64 {
    u64_at(16)
}

struct Stream {
    offset: u64,
    packed: usize,
    unpacked: usize,
    first: usize,
    layers: usize,
}
fn stream(i: usize) -> Stream {
    let at = HEADER + i * STREAM;
    Stream {
        offset: u64_at(at),
        packed: u32_at(at + 8) as usize,
        unpacked: u32_at(at + 12) as usize,
        first: u32_at(at + 16) as usize,
        layers: u32_at(at + 20) as usize,
    }
}
/// (offset, length, levels, format) of layer `j`.
fn layer(j: usize) -> (usize, usize, u32, u32) {
    let at = HEADER + streams() * STREAM + j * LAYER;
    (u32_at(at) as usize, u32_at(at + 4) as usize, u32_at(at + 8), u32_at(at + 12))
}

/// Whether the current settings hide a layer with these levels.
fn hidden(levels: u32, media: usize, rules: usize) -> bool {
    media & settings::MEDIA_LOADING != 0
        && (0..2).any(|sex| {
            let lv = (levels >> (8 + 8 * sex)) & 0xff;
            (0..8).any(|k| lv & 1 << k != 0 && rules & settings::LEVELS[sex][k] != 0)
        })
}

/// The layers of stream `i` hidden now, as a bit mask (bit k = its k-th layer).
fn mask_of(i: usize, media: usize, rules: usize) -> u64 {
    let s = stream(i);
    (0..s.layers.min(64))
        .filter(|&k| hidden(layer(s.first + k).2, media, rules))
        .fold(0, |m, k| m | 1 << k)
}

/// For the menu: the layers these levels hide, and all of them.
pub(crate) fn layers(rules: usize) -> (usize, usize) {
    let all = (0..streams()).map(|i| stream(i).layers).sum();
    ((0..all).filter(|&j| hidden(layer(j).2, settings::MEDIA_LOADING, rules)).count(), all)
}

/// A transparent BC7 block (mode 6, every field 0: colour and alpha 0).
const CLEAR_BC7: [u8; 16] = [0x40, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0];

fn adler32(data: &[u8]) -> u32 {
    let (mut a, mut b) = (1u32, 0u32);
    for chunk in data.chunks(5552) {
        for &x in chunk {
            a += u32::from(x);
            b += a;
        }
        a %= 65521;
        b %= 65521;
    }
    b << 16 | a
}

/// Empty deflate blocks filling exactly `p` bytes, the last one final (see the module notes).
pub(crate) fn padding(p: usize) -> Option<Vec<u8>> {
    if p < 2 {
        return None;
    }
    let mut bits: Vec<u8> = Vec::with_capacity(p * 8);
    let fixed = |bits: &mut Vec<u8>, last: u8| bits.extend_from_slice(&[last, 1, 0, 0, 0, 0, 0, 0, 0, 0]);
    let stored = |bits: &mut Vec<u8>, last: u8| {
        bits.extend_from_slice(&[last, 0, 0]);
        while bits.len() % 8 != 0 {
            bits.push(0);
        }
        for byte in [0u8, 0, 0xff, 0xff] {
            bits.extend((0..8).map(|i| (byte >> i) & 1));
        }
    };
    if p % 5 == 1 {
        if p == 6 {
            fixed(&mut bits, 0);
            stored(&mut bits, 1);
        } else {
            fixed(&mut bits, 0);
            stored(&mut bits, 0);
            for _ in 0..(p - 11) / 5 {
                stored(&mut bits, 0);
            }
            for i in 0..4 {
                fixed(&mut bits, u8::from(i == 3));
            }
        }
    } else {
        let tail = match p % 5 {
            2 => 2,
            3 => 3,
            4 => 4,
            _ => 5,
        };
        let m = tail - 1;
        for _ in 0..(p - tail) / 5 {
            stored(&mut bits, 0);
        }
        for i in 0..m {
            fixed(&mut bits, u8::from(i == m - 1));
        }
    }
    while bits.len() % 8 != 0 {
        bits.push(0);
    }
    let out: Vec<u8> = bits.chunks(8).map(|c| c.iter().enumerate().fold(0u8, |v, (i, &b)| v | b << i)).collect();
    (out.len() == p).then_some(out)
}

/// The stream unpacked, with the masked layers' blocks transparent.
pub(crate) fn unpack_clear(orig: &[u8], unpacked: usize, layers: &[(usize, usize)]) -> Option<Vec<u8>> {
    let mut data = miniz_oxide::inflate::decompress_to_vec_zlib(orig).ok()?;
    if data.len() != unpacked || orig.len() < 8 {
        return None;
    }
    for &(at, len) in layers {
        let blocks = data.get_mut(at..at + len)?;
        for b in blocks.chunks_exact_mut(16) {
            b.copy_from_slice(&CLEAR_BC7);
        }
    }
    Some(data)
}

/// The stream re-packed with the masked layers transparent, at exactly `orig.len()` bytes.
pub(crate) fn repack(orig: &[u8], unpacked: usize, layers: &[(usize, usize)]) -> Option<Vec<u8>> {
    use miniz_oxide::deflate::core::{compress_to_output, create_comp_flags_from_zip_params, CompressorOxide, TDEFLFlush, TDEFLStatus};
    let data = unpack_clear(orig, unpacked, layers)?;
    for level in [6, 9] {
        let mut c = Box::new(CompressorOxide::new(create_comp_flags_from_zip_params(level, -15, 0)));
        let mut body = Vec::with_capacity(orig.len());
        let (status, _) = compress_to_output(&mut c, &data, TDEFLFlush::Sync, |out| {
            body.extend_from_slice(out);
            true
        });
        if status != TDEFLStatus::Okay {
            continue;
        }
        let Some(p) = orig.len().checked_sub(2 + body.len() + 4) else { continue };
        let Some(pad) = padding(p) else { continue };
        let mut out = Vec::with_capacity(orig.len());
        out.extend_from_slice(&orig[..2]);
        out.extend_from_slice(&body);
        out.extend_from_slice(&pad);
        out.extend_from_slice(&adler32(&data).to_be_bytes());
        // Checked once: the new stream unpacks to the patched bytes.
        if out.len() == orig.len() && miniz_oxide::inflate::decompress_to_vec_zlib(&out).is_ok_and(|v| v == data) {
            return Some(out);
        }
    }
    None
}

/// Re-packed streams by (stream, mask), kept for a few minutes (a loading screen is read once
/// per load).
static CACHE: Mutex<Option<HashMap<(usize, u64), (u64, Option<Vec<u8>>)>>> = Mutex::new(None);

/// The original bytes of stream `s`, from data.rpf beside the game's handle.
fn original(file: *mut c_void, s: &Stream) -> Option<Vec<u8>> {
    use windows_sys::Win32::Storage::FileSystem::{GetFinalPathNameByHandleW, FILE_NAME_NORMALIZED};
    let mut buf = [0u16; 1024];
    let n = unsafe { GetFinalPathNameByHandleW(file, buf.as_mut_ptr(), buf.len() as u32, FILE_NAME_NORMALIZED) } as usize;
    if n == 0 || n >= buf.len() {
        return None;
    }
    let path = String::from_utf16_lossy(&buf[..n]);
    use std::io::{Read, Seek, SeekFrom};
    let mut f = std::fs::File::open(path.trim_start_matches(r"\\?\")).ok()?;
    f.seek(SeekFrom::Start(s.offset)).ok()?;
    let mut out = vec![0u8; s.packed];
    f.read_exact(&mut out).ok()?;
    Some(out)
}

fn is_data_rpf(file: *mut c_void) -> bool {
    let mut size = 0i64;
    unsafe { GetFileSizeEx(file, &mut size) != 0 && size as u64 == data_size() }
}

/// After the game read `[off, off + n)` of a file into `buf`.
unsafe fn after_read(file: *mut c_void, buf: *mut u8, off: u64, n: usize) {
    let (media, rules) = (settings::media(), settings::rules());
    let end = off + n as u64;
    let mut checked = None;
    for i in 0..streams() {
        let s = stream(i);
        let (a, b) = (s.offset, s.offset + s.packed as u64);
        if b <= off || a >= end {
            continue;
        }
        let mask = mask_of(i, media, rules);
        if mask == 0 {
            continue;
        }
        if !*checked.get_or_insert_with(|| is_data_rpf(file)) {
            return;
        }
        let now = now_secs();
        let mut cache = CACHE.lock().unwrap_or_else(|e| e.into_inner());
        let map = cache.get_or_insert_with(HashMap::new);
        let whole = (a >= off && b <= end).then(|| {
            // SAFETY: the bytes the game's read just wrote.
            unsafe { std::slice::from_raw_parts(buf.add((a - off) as usize), s.packed) }.to_vec()
        });
        let entry = map.entry((i, mask)).or_insert_with(|| {
            let built = whole.or_else(|| original(file, &s)).and_then(|orig| {
                let layers: Vec<(usize, usize)> = (0..s.layers)
                    .filter(|&k| mask & 1 << k != 0)
                    .map(|k| {
                        let (o, l, _, _) = layer(s.first + k);
                        (o, l)
                    })
                    .collect();
                repack(&orig, s.unpacked, &layers)
            });
            if built.is_none() {
                FAILED.fetch_add(1, Relaxed);
            }
            (now, built)
        });
        entry.0 = now;
        let Some(new) = &entry.1 else { continue };
        let from = a.max(off);
        let to = b.min(end);
        let src = &new[(from - a) as usize..(to - a) as usize];
        // SAFETY: the bytes the game's read just wrote, `n` long from `buf`.
        unsafe { std::ptr::copy_nonoverlapping(src.as_ptr(), buf.add((from - off) as usize), src.len()) };
        PATCHED.fetch_add(1, Relaxed);
    }
}

type ReadFileFn = unsafe extern "system" fn(*mut c_void, *mut u8, u32, *mut u32, *mut c_void) -> i32;

unsafe extern "system" fn read_file(file: *mut c_void, buf: *mut u8, len: u32, read: *mut u32, ov: *mut c_void) -> i32 {
    let real: ReadFileFn = unsafe { std::mem::transmute(REAL_READ.load(Relaxed)) };
    if settings::media() & settings::MEDIA_LOADING == 0 || buf.is_null() || len < 64 {
        return unsafe { real(file, buf, len, read, ov) };
    }
    // Where the read starts: the OVERLAPPED's offset, or the file's position.
    let off = if ov.is_null() {
        let mut pos = 0i64;
        if unsafe { SetFilePointerEx(file, 0, &mut pos, FILE_CURRENT) } == 0 {
            return unsafe { real(file, buf, len, read, ov) };
        }
        pos as u64
    } else {
        let p = ov as *const u32;
        unsafe { u64::from(*p.add(4)) | u64::from(*p.add(5)) << 32 }
    };
    let r = unsafe { real(file, buf, len, read, ov) };
    if r != 0 {
        let n = if read.is_null() { len } else { unsafe { *read } } as usize;
        // A read that ends below the first stream or starts past the last is not ours.
        if n > 0 && streams() > 0 {
            let first = stream(0).offset;
            let last = stream(streams() - 1);
            if off + n as u64 > first && off < last.offset + last.packed as u64 {
                READS_NEAR.fetch_add(1, Relaxed);
                let _spent = crate::spent::on(crate::spent::READ);
                unsafe { after_read(file, buf, off, n) };
            }
        }
    }
    r
}

/// Points the game's ReadFile import at ours. Returns a line for the log.
pub(crate) fn install(base: usize) -> Started {
    if streams() == 0 {
        return (State::Off(NO_TABLE), "loading screens: no table".into());
    }
    INSTALL_TRIED.store(true, Relaxed);
    let exe = crate::module_path(base as _);
    let rpf = DATA_RPF.get_or_init(|| find_data_rpf(&exe));
    match rpf {
        Some(p) => crate::log(&format!("loading screens: data.rpf found at {}", p.display())),
        None => crate::log(&format!("loading screens: no data.rpf beside {} (looked for among the open files at the first loading screen)", exe.display())),
    }
    // By name, from whichever DLL the runner left it under; else this build's known entry
    // (api-ms-win-core-file-l1-1-0.dll!ReadFile), the game's version being checked at start.
    let (slot, how) = match crate::iat::import_slot_any(base, "ReadFile") {
        Some(s) => (s, "by name"),
        None => (base + READ_FILE_RVA, "at the known entry"),
    };
    let slot = slot as *mut usize;
    unsafe {
        let old = std::ptr::read_volatile(slot);
        if old == 0 {
            return (State::Partly(OTHER_WAY), "loading screens: the ReadFile import is empty: watched at DirectStorage load only".into());
        }
        REAL_READ.store(old, Relaxed);
        let mut prot = 0;
        if VirtualProtect(slot as _, 8, PAGE_READWRITE, &mut prot) == 0 {
            REAL_READ.store(0, Relaxed);
            return (State::Partly(OTHER_WAY), "loading screens: the import could not be changed: watched at DirectStorage load only".into());
        }
        std::ptr::write_volatile(slot, read_file as *const () as usize);
        VirtualProtect(slot as _, 8, prot, &mut prot);
    }
    (State::On, format!("{} layers in {} streams watched at read (ReadFile found {how}) and at DirectStorage load", u32_at(12), streams()))
}

/// Once a second: re-packed streams not used for five minutes are let go.
pub(crate) fn flush() {
    let now = now_secs();
    if let Ok(mut c) = CACHE.try_lock() {
        if let Some(map) = c.as_mut() {
            map.retain(|_, (at, _)| now.saturating_sub(*at) < 300);
        }
    }
    if let Ok(mut c) = UNPACKED.try_lock() {
        if let Some(map) = c.as_mut() {
            map.retain(|_, (at, _)| now.saturating_sub(*at) < 300);
        }
    }
}

// The game reads the loading screens' streams through DirectStorage (one request per stream,
// unpacked by the queue), not through ReadFile. A request for a catalogued stream with a hidden
// layer becomes a copy from memory of that stream already unpacked, its hidden layers clear;
// the same way the pictures in the world are hidden (see `pictures::enqueue`).

/// data.rpf beside the game's executable, when its size is the table's.
static DATA_RPF: std::sync::OnceLock<Option<std::path::PathBuf>> = std::sync::OnceLock::new();
/// Unpacked streams by (stream, mask), with when last used. A request reads its source after
/// the call returns, so a buffer stays five minutes after its last use.
static UNPACKED: Mutex<Option<HashMap<(usize, u64), (u64, Option<Box<[u8]>>)>>> = Mutex::new(None);
/// Requests that read a catalogued stream whole / were given the cleared copy / read part of one.
static DS_SEEN: AtomicU64 = AtomicU64::new(0);
static DS_HIDDEN: AtomicU64 = AtomicU64::new(0);
static DS_PARTIAL: AtomicU64 = AtomicU64::new(0);
/// Whole-stream requests whose unpacked size is not the table's (left alone).
static DS_SIZE_ODD: AtomicU64 = AtomicU64::new(0);

/// The stream starting at `offset`, `stored` bytes long; or note a request that reads part of one.
fn stream_at(offset: u64, stored: u32) -> Option<usize> {
    let n = streams();
    let (mut lo, mut hi) = (0, n);
    while lo < hi {
        let mid = (lo + hi) / 2;
        if stream(mid).offset < offset {
            lo = mid + 1;
        } else {
            hi = mid;
        }
    }
    if lo < n && stream(lo).offset == offset && stream(lo).packed == stored as usize {
        return Some(lo);
    }
    // Part of a stream (or a larger read holding one): counted to see how a runner reads them.
    let end = offset + u64::from(stored);
    let near = [lo.checked_sub(1), Some(lo)].into_iter().flatten().filter(|&i| i < n).any(|i| {
        let s = stream(i);
        s.offset < end && offset < s.offset + s.packed as u64
    });
    if near {
        DS_PARTIAL.fetch_add(1, Relaxed);
    }
    None
}

/// For a DirectStorage read of `stored` bytes at `offset` into `size` bytes: the unpacked stream
/// with its hidden layers clear, when it is a catalogued stream with a layer the filters hide.
/// The pointer stays valid at least five minutes.
pub(crate) fn cleared_source(offset: u64, stored: u32, size: u32) -> Option<*const c_void> {
    let i = stream_at(offset, stored)?;
    DS_SEEN.fetch_add(1, Relaxed);
    let s = stream(i);
    if size as usize != s.unpacked {
        DS_SIZE_ODD.fetch_add(1, Relaxed);
        return None;
    }
    let mask = mask_of(i, settings::media(), settings::rules());
    // Once per stream, for the log: proof that loading screens reach us and what they hide.
    static NOTED: AtomicU64 = AtomicU64::new(0);
    if i < 64 && NOTED.fetch_or(1 << i, Relaxed) & 1 << i == 0 {
        crate::log(&format!(
            "loading screen picture {i} requested: {} of its {} layers hidden by the current filters",
            mask.count_ones(),
            s.layers
        ));
    }
    if mask == 0 {
        return None;
    }
    let path = DATA_RPF.get()?.as_ref().or_else(|| OPEN_RPF.get_or_init(open_data_rpf).as_ref())?;
    let now = now_secs();
    let mut cache = UNPACKED.lock().unwrap_or_else(|e| e.into_inner());
    let map = cache.get_or_insert_with(HashMap::new);
    let entry = map.entry((i, mask)).or_insert_with(|| {
        use std::io::{Read, Seek, SeekFrom};
        let built = std::fs::File::open(path).ok().and_then(|mut f| {
            f.seek(SeekFrom::Start(s.offset)).ok()?;
            let mut orig = vec![0u8; s.packed];
            f.read_exact(&mut orig).ok()?;
            let layers: Vec<(usize, usize)> = (0..s.layers)
                .filter(|&k| mask & 1 << k != 0)
                .map(|k| {
                    let (o, l, _, _) = layer(s.first + k);
                    (o, l)
                })
                .collect();
            unpack_clear(&orig, s.unpacked, &layers).map(Vec::into_boxed_slice)
        });
        if built.is_none() {
            FAILED.fetch_add(1, Relaxed);
        }
        (now, built)
    });
    entry.0 = now;
    let p = entry.1.as_ref()?.as_ptr().cast();
    DS_HIDDEN.fetch_add(1, Relaxed);
    Some(p)
}

/// Finds the game's data.rpf (checked by the table's size): beside the game's image, the
/// working folder, or beside a DLL the game loads from its own folder (a runner may map the
/// game's image from a cache of its own, as VODKA does).
fn find_data_rpf(exe: &std::path::Path) -> Option<std::path::PathBuf> {
    use windows_sys::Win32::System::LibraryLoader::GetModuleHandleW;
    let mut dirs: Vec<std::path::PathBuf> = exe.parent().map(|d| d.to_path_buf()).into_iter().collect();
    dirs.extend(std::env::current_dir().ok());
    for name in ["Bink2Scarlett.dll", "XCurl.dll", "libHttpClient.GDK.dll", "XboxBvhBuilder.dll"] {
        let w: Vec<u16> = name.encode_utf16().chain(Some(0)).collect();
        let m = unsafe { GetModuleHandleW(w.as_ptr()) };
        if !m.is_null() {
            dirs.extend(crate::module_path(m).parent().map(|d| d.to_path_buf()));
        }
    }
    let size = data_size();
    dirs.iter()
        .flat_map(|d| [d.join("data.rpf"), d.join("game").join("data.rpf")])
        .find(|p| std::fs::metadata(p).is_ok_and(|m| m.len() == size))
}

/// data.rpf as the game has it open, when it was not found by folder.
static OPEN_RPF: std::sync::OnceLock<Option<std::path::PathBuf>> = std::sync::OnceLock::new();

/// The path of the file the game has open with data.rpf's size: this process's handles are
/// looked at once (disk files only, by size first), on the first catalogued request.
fn open_data_rpf() -> Option<std::path::PathBuf> {
    use windows_sys::Win32::Storage::FileSystem::{GetFileType, GetFinalPathNameByHandleW, FILE_NAME_NORMALIZED, FILE_TYPE_DISK};
    let size = data_size();
    let found = (1..0x10000usize).map(|i| (i * 4) as *mut c_void).find_map(|h| unsafe {
        if GetFileType(h) != FILE_TYPE_DISK {
            return None;
        }
        let mut n = 0i64;
        if GetFileSizeEx(h, &mut n) == 0 || n as u64 != size {
            return None;
        }
        let mut buf = [0u16; 1024];
        let len = GetFinalPathNameByHandleW(h, buf.as_mut_ptr(), buf.len() as u32, FILE_NAME_NORMALIZED) as usize;
        if len == 0 || len >= buf.len() {
            return None;
        }
        let path = String::from_utf16_lossy(&buf[..len]);
        let path = std::path::PathBuf::from(path.trim_start_matches(r"\\?\"));
        path.file_name().is_some_and(|f| f.eq_ignore_ascii_case("data.rpf")).then_some(path)
    });
    crate::log(&match &found {
        Some(p) => format!("loading screens: data.rpf found open at {}", p.display()),
        None => "loading screens: data.rpf is not open as a file: loading screens are not filtered with this runner".into(),
    });
    found
}

/// A line for the menu when loading screens cannot be filtered.
pub(crate) fn notice() -> Option<&'static str> {
    let no_file = DATA_RPF.get().is_some_and(Option::is_none) && OPEN_RPF.get().is_some_and(Option::is_none);
    (streams() > 0 && INSTALL_TRIED.load(Relaxed) && REAL_READ.load(Relaxed) == 0 && no_file)
        .then_some("Loading screens are not filtered: the game's data.rpf could not be found. Details in the log.")
}
static INSTALL_TRIED: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);

pub(crate) fn details() -> String {
    format!(
        "loading_reads_near={} loading_reads_patched={} loading_repack_failed={} loading_ds_seen={} loading_ds_hidden={} loading_ds_partial={} loading_ds_size_odd={}",
        READS_NEAR.load(Relaxed),
        PATCHED.load(Relaxed),
        FAILED.load(Relaxed),
        DS_SEEN.load(Relaxed),
        DS_HIDDEN.load(Relaxed),
        DS_PARTIAL.load(Relaxed),
        DS_SIZE_ODD.load(Relaxed)
    )
}

/// The levels of every layer, and whether a setting hides one, for the tests.
#[cfg(test)]
pub(crate) fn all_levels() -> Vec<u32> {
    let m: usize = (0..streams()).map(|i| stream(i).layers).sum();
    (0..m).map(|j| layer(j).2).collect()
}
#[cfg(test)]
pub(crate) fn hides(levels: u32, media: usize, rules: usize) -> bool {
    hidden(levels, media, rules)
}
#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn padding_fills_exactly() {
        for p in 2..400 {
            let pad = padding(p).unwrap_or_else(|| panic!("no padding for {p}"));
            assert_eq!(pad.len(), p);
            // A raw deflate stream of only these blocks unpacks to nothing.
            assert_eq!(miniz_oxide::inflate::decompress_to_vec(&pad).unwrap(), Vec::<u8>::new(), "p={p}");
        }
    }

    #[test]
    fn repack_keeps_length_and_clears_layers() {
        // A stream of noisy data with a "layer" in the middle.
        let mut x = 0x2545_f491_4f6c_dd1du64;
        let data: Vec<u8> = (0..200_000)
            .map(|_| {
                x ^= x << 13;
                x ^= x >> 7;
                x ^= x << 17;
                (x >> 56) as u8 & 0x3f
            })
            .collect();
        let orig = miniz_oxide::deflate::compress_to_vec_zlib(&data, 6);
        let out = repack(&orig, data.len(), &[(16_000, 64_000)]).expect("repacked");
        assert_eq!(out.len(), orig.len());
        let back = miniz_oxide::inflate::decompress_to_vec_zlib(&out).unwrap();
        assert_eq!(&back[..16_000], &data[..16_000]);
        assert!(back[16_000..80_000].chunks(16).all(|b| b == CLEAR_BC7));
        assert_eq!(&back[80_000..], &data[80_000..]);
    }

    #[test]
    fn stream_at_finds_whole_streams_only() {
        for i in 0..streams() {
            let s = stream(i);
            assert_eq!(stream_at(s.offset, s.packed as u32), Some(i));
            assert_eq!(stream_at(s.offset, s.packed as u32 - 16), None);
            assert_eq!(stream_at(s.offset + 16, 4096), None);
        }
        assert_eq!(stream_at(0, 4096), None);
        assert!(DS_PARTIAL.load(Relaxed) >= 2 * streams() as u64);
    }

    #[test]
    fn table_is_sorted() {
        let n = streams();
        assert!(n > 0);
        assert!((1..n).all(|i| stream(i - 1).offset + stream(i - 1).packed as u64 <= stream(i).offset));
        assert_eq!(data_size() > 0, true);
    }

    /// Every catalogued stream of the real data.rpf re-packs at its exact length with all its
    /// layers cleared (skipped unless GAME_DATA_RPF names the game's data.rpf).
    #[test]
    #[ignore]
    fn real_streams_repack() {
        use std::io::{Read, Seek, SeekFrom};
        // GAME_DATA_RPF: the game's data.rpf.
        let Some(path) = std::env::var_os("GAME_DATA_RPF") else { return };
        let Ok(mut f) = std::fs::File::open(path) else { return };
        let t = std::time::Instant::now();
        for i in 0..streams() {
            let s = stream(i);
            let mut orig = vec![0u8; s.packed];
            f.seek(SeekFrom::Start(s.offset)).unwrap();
            f.read_exact(&mut orig).unwrap();
            let layers: Vec<(usize, usize)> = (0..s.layers).map(|k| (layer(s.first + k).0, layer(s.first + k).1)).collect();
            assert!(repack(&orig, s.unpacked, &layers).is_some(), "stream {i}");
            let clear = unpack_clear(&orig, s.unpacked, &layers).expect("unpacked");
            assert_eq!(clear.len(), s.unpacked);
            let (o, l) = layers[0];
            assert!(clear[o..o + l].chunks(16).all(|b| b == CLEAR_BC7));
        }
        eprintln!("{} streams in {:?}", streams(), t.elapsed());
    }
}
