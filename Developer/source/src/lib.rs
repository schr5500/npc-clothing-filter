//! Content Filter: clothing, videos, pictures, speech and subtitles. The DLL keeps its original
//! filename (content-filter.dll) so updates replace it.
//! The log is `content-filter.log` beside this DLL.

#![allow(non_snake_case, static_mut_refs, clippy::missing_safety_doc)]

mod hook;
mod iat;
mod media;
mod scenes;
mod reel;
mod speech;
mod loading;
mod parts;
mod pictures;
mod text;
mod video;
mod mem;
mod spent;
mod settings;
mod ui;
#[rustfmt::skip]
mod words;

mod wears;
#[cfg(test)]
mod media_tests;

use std::ffi::c_void;
use std::io::Write;
use std::path::PathBuf;
use std::sync::OnceLock;
use std::time::Duration;

use windows_sys::core::BOOL;
use windows_sys::Win32::Foundation::{CloseHandle, HMODULE, INVALID_HANDLE_VALUE, SYSTEMTIME, TRUE};
use windows_sys::Win32::System::Diagnostics::Debug::ReadProcessMemory;
use windows_sys::Win32::System::LibraryLoader::{
    DisableThreadLibraryCalls, GetModuleFileNameW,
};
use windows_sys::Win32::System::Memory::{
    VirtualQuery, MEMORY_BASIC_INFORMATION, MEM_COMMIT, PAGE_EXECUTE, PAGE_EXECUTE_READ,
    PAGE_EXECUTE_READWRITE, PAGE_EXECUTE_WRITECOPY, PAGE_GUARD, PAGE_NOACCESS,
};
use windows_sys::Win32::System::SystemInformation::GetLocalTime;
use windows_sys::Win32::System::SystemServices::DLL_PROCESS_ATTACH;
use windows_sys::Win32::System::Threading::{CreateThread, GetCurrentProcess, GetCurrentProcessId};

const VERSION: &str = "2.0.1";

/// The game this is for: game_scarlett_master.exe of the Xbox version 1.0.2.1, by its PE header.
const GAME_MACHINE: u16 = 0x8664;
const GAME_TIMESTAMP: u32 = 0x6AF7_83D4;
const GAME_SIZE_OF_IMAGE: u32 = 0x0B06_D000;

/// This DLL's own path.
pub(crate) static SELF_PATH: OnceLock<PathBuf> = OnceLock::new();

#[no_mangle]
pub unsafe extern "system" fn DllMain(
    module: HMODULE,
    reason: u32,
    _reserved: *mut c_void,
) -> BOOL {
    if reason == DLL_PROCESS_ATTACH {
        DisableThreadLibraryCalls(module);
        let _ = SELF_PATH.set(module_path(module));
        // The thread starts once the loader lock is released.
        CreateThread(
            std::ptr::null(),
            0,
            Some(worker),
            std::ptr::null(),
            0,
            std::ptr::null_mut(),
        );
    }
    TRUE
}


pub(crate) fn module_path(module: HMODULE) -> PathBuf {
    let mut buf = [0u16; 1024];
    let n = unsafe { GetModuleFileNameW(module, buf.as_mut_ptr(), buf.len() as u32) } as usize;
    PathBuf::from(String::from_utf16_lossy(&buf[..n.min(buf.len())]))
}

/// One line at a time: the game's thread and the menu's both write.
static LOG_LOCK: std::sync::Mutex<()> = std::sync::Mutex::new(());

/// The `full-log` build (for testing) also writes `clothing-events.log` and `media-events.log`
/// and lets the log grow to 4 MB. The public build keeps one small log: at most 1 MB on disk,
/// at most 256 KB written per session.
pub(crate) const FULL_LOG: bool = cfg!(feature = "full-log");
const LOG_KEEP: u64 = if FULL_LOG { 4 << 20 } else { 1 << 20 };
const LOG_SESSION: usize = if FULL_LOG { usize::MAX } else { 256 << 10 };
static LOG_WRITTEN: std::sync::atomic::AtomicUsize = std::sync::atomic::AtomicUsize::new(0);

/// The local time as the log writes it.
pub(crate) fn now_text() -> String {
    let mut t: SYSTEMTIME = unsafe { std::mem::zeroed() };
    unsafe { GetLocalTime(&mut t) };
    format!(
        "{:04}-{:02}-{:02} {:02}:{:02}:{:02}",
        t.wYear, t.wMonth, t.wDay, t.wHour, t.wMinute, t.wSecond
    )
}

pub(crate) fn log(line: &str) {
    let Some(path) = SELF_PATH.get() else { return };
    let file = path.with_file_name("content-filter.log");
    let _held = LOG_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let written = LOG_WRITTEN.fetch_add(line.len() + 26, std::sync::atomic::Ordering::Relaxed);
    if written > LOG_SESSION {
        return;
    }
    let over = written + line.len() + 26 > LOG_SESSION;
    let line = if over { "the log is full for this session: later lines are left out" } else { line };
    let mut t: SYSTEMTIME = unsafe { std::mem::zeroed() };
    unsafe { GetLocalTime(&mut t) };
    if let Ok(mut f) = std::fs::OpenOptions::new()
        .create(true)
        .append(true)
        .open(file)
    {
        let _ = writeln!(
            f,
            "{:04}-{:02}-{:02} {:02}:{:02}:{:02}.{:03}  {line}",
            t.wYear, t.wMonth, t.wDay, t.wHour, t.wMinute, t.wSecond, t.wMilliseconds
        );
    }
}

/// Up to 1.7 the mod was named protagonist-swap.dll. The two must not both change the game: where
/// the old one runs from, when it does. That need not be this mod's folder: runners also load
/// mods from a second one, and a file deleted while the game runs goes on running. A second
/// download has another name ("protagonist-swap (1).dll"), so every loaded file is looked at.
fn old_version() -> Option<PathBuf> {
    use windows_sys::Win32::System::Diagnostics::ToolHelp::*;
    // SAFETY: a list of this process's modules, closed again; the entry is sized as asked for.
    unsafe {
        // Windows refuses the list while files are being loaded, and says to ask again.
        let list = (0..50).find_map(|i| {
            std::thread::sleep(std::time::Duration::from_millis(i.min(1) * 10));
            Some(CreateToolhelp32Snapshot(TH32CS_SNAPMODULE, 0)).filter(|&l| l != INVALID_HANDLE_VALUE)
        })?;
        let mut entry: MODULEENTRY32W = std::mem::zeroed();
        entry.dwSize = std::mem::size_of::<MODULEENTRY32W>() as u32;
        let mut more = Module32FirstW(list, &mut entry);
        let mut found = None;
        while more != 0 && found.is_none() {
            let path = module_path(entry.hModule);
            found = is_old_version(&path).then_some(path);
            more = Module32NextW(list, &mut entry);
        }
        CloseHandle(list);
        found
    }
}

/// Whether a loaded file is the mod under its old name, or a copy of it.
fn is_old_version(path: &std::path::Path) -> bool {
    path.file_name().is_some_and(|n| {
        let n = n.to_string_lossy().to_lowercase().replace('_', "-");
        n.starts_with("protagonist-swap") && (n.ends_with(".dll") || n.ends_with(".asi"))
    })
}

unsafe extern "system" fn worker(_: *mut c_void) -> u32 {
    let host = module_path(std::ptr::null_mut());
    // The log starts anew once it has grown past its size.
    if let Some(path) = SELF_PATH.get() {
        let file = path.with_file_name("content-filter.log");
        if std::fs::metadata(&file).is_ok_and(|m| m.len() > LOG_KEEP) {
            let _ = std::fs::remove_file(&file);
        }
    }
    log(&format!(
        "Content Filter {VERSION} loaded; host {} (pid {})",
        host.display(),
        GetCurrentProcessId()
    ));

    // The game's image: looked for every 0.25 s for up to five minutes (the runtime maps it
    // some time after the start).
    let mut game = 0usize;
    for _ in 0..1200 {
        if let Some(base) = find_game() {
            game = base;
            break;
        }
        std::thread::sleep(Duration::from_millis(250));
    }
    if game == 0 {
        log("game NOT found within five minutes (another game version?): the mod stays off");
        return 0;
    }
    log(&format!(
        "game found at 0x{game:X} (game_scarlett_master.exe 1.0.2.1)"
    ));
    if let Some(line) = settings::reload() {
        log(&line);
    }

    // The menu (F1) comes with the game itself, whatever else starts, with the menu's keys hidden
    // from the game while it is open: its Status row says what does not work and why.
    log(&iat::install());
    std::thread::spawn(ui::run);

    // The hooks: once the code at every hook's place has been as this build has it for 3 s
    // (the runtime may still be setting the code up right after the image appears), or for 10 s
    // with some places held by another mod, whose parts then stay off.
    let mut steady = 0;
    let mut before = wears::Code::Other;
    let mut placed = false;
    let mut clothing = false;
    let mut astray = 0;
    let old = old_version();
    if let Some(path) = &old {
        parts::none(parts::old_version(path, path.exists()));
    }
    let old = old.is_some();
    for _ in 0..if old { 0 } else { 1200 } {
        let code = if runs(game) { wears::code(game) } else { wears::Code::Other };
        steady = match code {
            wears::Code::Other => 0,
            _ if code == before => steady + 1,
            _ => 1,
        };
        before = code;
        // A copy that looked like the game for a moment (the runtime may unpack the image in a
        // buffer of its own first): the image the game runs from is looked for again.
        astray = if steady == 0 { astray + 1 } else { 0 };
        if astray >= 8 {
            astray = 0;
            if let Some(base) = find_game().filter(|&b| b != game) {
                log(&format!("the game's code runs at 0x{base:X}, not at 0x{game:X}: that one was a copy"));
                game = base;
            }
        }
        if steady >= if code == wears::Code::Ready { 12 } else { 40 } {
            // Each part on its own: one that cannot start leaves the others.
            let started = match wears::install(game) {
                Ok(hooks) => (parts::State::On, hooks),
                Err(e) => (parts::State::Off(parts::why(&e)), e),
            };
            clothing = started.0 == parts::State::On;
            parts::set(parts::Part::Clothing, started);
            media::install(game);
            parts::set(parts::Part::Pictures, pictures::install(game));
            parts::set(parts::Part::Loading, loading::install(game));
            placed = true;
            break;
        }
        std::thread::sleep(Duration::from_millis(250));
    }
    if !placed && !old {
        parts::none(parts::ODD_CODE);
    }

    let mut report_at = std::time::Instant::now();
    // From now on: the settings file, read again every second.
    loop {
        if let Some(line) = settings::reload() {
            log(&line);
        }
        if clothing {
            wears::settle();
        } else {
            spent::log();
        }
        media::flush();
        loading::flush();
        if clothing && report_at.elapsed() >= Duration::from_secs(10) {
            wears::report();
            report_at = std::time::Instant::now();
        }
        std::thread::sleep(Duration::from_secs(1));
    }
}
/// Walks this process's memory for the start of a mapped image whose PE header is the game's.
/// Headers are read with ReadProcessMemory, so a page that goes away meanwhile is only a failed
/// read.
unsafe fn find_game() -> Option<usize> {
    let process = GetCurrentProcess();
    let mut addr = 0x10000usize;
    let mut info: MEMORY_BASIC_INFORMATION = std::mem::zeroed();
    while addr < 0x7FFF_FFFF_0000 {
        if VirtualQuery(
            addr as *const c_void,
            &mut info,
            std::mem::size_of::<MEMORY_BASIC_INFORMATION>(),
        ) == 0
        {
            break;
        }
        let base = info.BaseAddress as usize;
        let size = info.RegionSize;
        // Not only allocation starts: a runtime may map the image inside a larger reservation.
        if info.State == MEM_COMMIT
            && info.Protect & (PAGE_NOACCESS | PAGE_GUARD) == 0
            && size >= 0x1000
            && is_game_header(process, base)
            // A copy of the file (Darner keeps one) has the same header: only the mapped image
            // has this build's code at the hooks' places, and runs it.
            && wears::code(base) != wears::Code::Other
            && runs(base)
        {
            return Some(base);
        }
        let next = base.saturating_add(size);
        if next <= addr {
            break;
        }
        addr = next;
    }
    None
}

/// Whether the game's code at this image may be executed: a copy in a buffer may not.
fn runs(base: usize) -> bool {
    let mut info: MEMORY_BASIC_INFORMATION = unsafe { std::mem::zeroed() };
    let size = std::mem::size_of::<MEMORY_BASIC_INFORMATION>();
    // SAFETY: only asks about an address; nothing is read there.
    if unsafe { VirtualQuery((base + wears::probe()) as *const c_void, &mut info, size) } == 0 {
        return false;
    }
    let exec = PAGE_EXECUTE | PAGE_EXECUTE_READ | PAGE_EXECUTE_READWRITE | PAGE_EXECUTE_WRITECOPY;
    info.State == MEM_COMMIT && info.Protect & exec != 0 && info.Protect & PAGE_GUARD == 0
}

unsafe fn is_game_header(process: *mut c_void, base: usize) -> bool {
    let mut h = [0u8; 0x400];
    let mut read = 0usize;
    if ReadProcessMemory(
        process,
        base as *const c_void,
        h.as_mut_ptr().cast(),
        h.len(),
        &mut read,
    ) == 0
        || read != h.len()
    {
        return false;
    }
    if &h[..2] != b"MZ" {
        return false;
    }
    let pe = u32::from_le_bytes([h[0x3c], h[0x3d], h[0x3e], h[0x3f]]) as usize;
    if pe + 24 + 60 > h.len() || &h[pe..pe + 4] != b"PE\0\0" {
        return false;
    }
    let u16_at = |o: usize| u16::from_le_bytes([h[o], h[o + 1]]);
    let u32_at = |o: usize| u32::from_le_bytes([h[o], h[o + 1], h[o + 2], h[o + 3]]);
    u16_at(pe + 4) == GAME_MACHINE
        && u32_at(pe + 8) == GAME_TIMESTAMP
        && u32_at(pe + 24 + 56) == GAME_SIZE_OF_IMAGE
}
