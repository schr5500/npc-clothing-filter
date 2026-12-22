//! While the menu is open, the game must not see the keys and buttons that drive it. Both
//! runtimes read the keyboard with `GetAsyncKeyState` (Darner also with raw input) and Xbox pads
//! with `XInputGetState`, through their exe's import table; those entries are pointed at ours,
//! which ask the real functions and hide the menu's keys while it is open. (A pad read another
//! way, such as larp's SDL for PlayStation pads, is not hidden.)

use std::ffi::c_void;
use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};

use windows_sys::Win32::System::LibraryLoader::GetModuleHandleW;
use windows_sys::Win32::System::Memory::{VirtualProtect, PAGE_READWRITE};

use crate::mem;

static REAL_ASYNC: AtomicUsize = AtomicUsize::new(0);
static REAL_XINPUT: AtomicUsize = AtomicUsize::new(0);
static REAL_RAW: AtomicUsize = AtomicUsize::new(0);

/// The keys the menu uses; hidden from the game while it is open.
fn menu_key(vk: i32) -> bool {
    // Arrows, Enter, and the menu key (F1 unless the settings say otherwise).
    matches!(vk, 0x25..=0x28 | 0x0D) || vk == i32::from(crate::settings::menu_key())
}

unsafe extern "system" fn async_key_state(vk: i32) -> i16 {
    if crate::ui::is_open() && menu_key(vk) {
        return 0;
    }
    let real: unsafe extern "system" fn(i32) -> i16 =
        unsafe { std::mem::transmute(REAL_ASYNC.load(Relaxed)) };
    unsafe { real(vk) }
}

unsafe extern "system" fn xinput_get_state(user: u32, state: *mut u8) -> u32 {
    let real: unsafe extern "system" fn(u32, *mut u8) -> u32 =
        unsafe { std::mem::transmute(REAL_XINPUT.load(Relaxed)) };
    let r = unsafe { real(user, state) };
    if r == 0 && !state.is_null() && crate::ui::is_open() {
        // XINPUT_STATE: dwPacketNumber (4), then XINPUT_GAMEPAD (12): all of it reads as idle.
        unsafe { std::ptr::write_bytes(state.add(4), 0, 12) };
    }
    r
}

unsafe extern "system" fn raw_input_data(
    input: *mut c_void,
    command: u32,
    data: *mut u8,
    size: *mut u32,
    header: u32,
) -> u32 {
    let real: unsafe extern "system" fn(*mut c_void, u32, *mut u8, *mut u32, u32) -> u32 =
        unsafe { std::mem::transmute(REAL_RAW.load(Relaxed)) };
    let r = unsafe { real(input, command, data, size, header) };
    const RID_INPUT: u32 = 0x1000_0003;
    if crate::ui::is_open()
        && command == RID_INPUT
        && !data.is_null()
        && r != u32::MAX
        && r >= 24 + 16
    {
        // RAWINPUTHEADER (24 bytes on x64): dwType first; 1 is a keyboard. RAWKEYBOARD: MakeCode,
        // Flags, Reserved, VKey (u16 each), ...
        let kind = unsafe { std::ptr::read_unaligned(data as *const u32) };
        // A release (RI_KEY_BREAK, bit 0 of Flags) always reaches the game: a key it saw go down
        // before the menu opened (the menu key itself, if the game uses it too) must not stay held.
        let release = unsafe { std::ptr::read_unaligned(data.add(24 + 2) as *const u16) } & 1 != 0;
        if kind == 1 && !release {
            let vkey = unsafe { data.add(24 + 6) } as *mut u16;
            if menu_key(i32::from(unsafe { std::ptr::read_unaligned(vkey) })) {
                unsafe { std::ptr::write_unaligned(vkey, 0xFF) };
                unsafe { std::ptr::write_unaligned(data.add(24) as *mut u16, 0) };
            }
        }
    }
    r
}

/// Points the host exe's imports at ours. Returns how many were changed, for the log.
pub fn install() -> String {
    let base = unsafe { GetModuleHandleW(std::ptr::null()) } as usize;
    let mut done = Vec::new();
    for (dll, name, ours, real) in [
        (
            "user32.dll",
            "GetAsyncKeyState",
            async_key_state as *const () as usize,
            &REAL_ASYNC,
        ),
        (
            "xinput1_4.dll",
            "XInputGetState",
            xinput_get_state as *const () as usize,
            &REAL_XINPUT,
        ),
        (
            "user32.dll",
            "GetRawInputData",
            raw_input_data as *const () as usize,
            &REAL_RAW,
        ),
    ] {
        if let Some(slot) = import_slot(base, dll, name) {
            let old = unsafe { std::ptr::read_volatile(slot as *const usize) };
            real.store(old, Relaxed);
            let mut prot = 0;
            unsafe {
                if VirtualProtect(slot as _, 8, PAGE_READWRITE, &mut prot) != 0 {
                    std::ptr::write_volatile(slot as *mut usize, ours);
                    VirtualProtect(slot as _, 8, prot, &mut prot);
                    done.push(name);
                }
            }
        }
    }
    format!(
        "menu keys hidden from the game while the menu is open: {}",
        if done.is_empty() {
            "none (no imports found)".to_string()
        } else {
            done.join(", ")
        }
    )
}

/// Where the game's list of imports stands in this build. A runner that binds them itself may
/// empty the header's entry for it (larp does); the list and its names stay.
const GAME_IMPORTS: usize = 0x679_1ab4;

/// The import-table entry of `name` in the game's module, from whichever DLL imports it (a runner
/// may rename the DLLs it binds, such as the `api-ms-win-*` sets).
pub(crate) fn import_slot_any(base: usize, name: &str) -> Option<usize> {
    let at = directory(base)?;
    slot_in(base, at, None, name).or_else(|| slot_in(base, base + GAME_IMPORTS, None, name))
}

/// The address of the import-table entry of `dll!name` in the module at `base`.
pub(crate) fn import_slot(base: usize, dll: &str, name: &str) -> Option<usize> {
    slot_in(base, directory(base)?, Some(dll), name)
}

fn directory(base: usize) -> Option<usize> {
    let pe = base + mem::u32(base + 0x3c)? as usize;
    mem::u32(pe + 24 + 112 + 8).filter(|&at| at != 0).map(|at| base + at as usize)
}

/// Looks through the list of imports at `d`; every read is checked, as the list may not be there.
fn slot_in(base: usize, mut d: usize, dll: Option<&str>, name: &str) -> Option<usize> {
    let is = |at: usize, want: &str, any_case: bool| {
        let mut got = [0u8; 64];
        let got = &mut got[..want.len() + 1];
        if !mem::bytes(at, got) || got[want.len()] != 0 {
            return false;
        }
        let got = &got[..want.len()];
        if any_case { got.eq_ignore_ascii_case(want.as_bytes()) } else { got == want.as_bytes() }
    };
    for _ in 0..512 {
        let word = |k: usize| mem::u32(d + k).map(|v| v as usize);
        let (names, dll_name, iat) = (word(0)?, word(12)?, word(16)?);
        if dll_name == 0 {
            return None;
        }
        if dll.is_none_or(|dll| is(base + dll_name, dll, true)) {
            let lookup = if names != 0 { names } else { iat };
            for i in 0..4096 {
                let entry = mem::u64(base + lookup + i * 8)?;
                if entry == 0 {
                    break;
                }
                if entry >> 63 == 0 && is(base + entry as usize + 2, name, false) {
                    return Some(base + iat + i * 8);
                }
            }
        }
        d += 20;
    }
    None
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A module in memory with one import, its list at `at` and the header's word for it `told`.
    fn module(at: usize, told: u32) -> Vec<u8> {
        let mut m = vec![0u8; GAME_IMPORTS + 0x400];
        let mut put = |a: usize, b: &[u8]| m[a..a + b.len()].copy_from_slice(b);
        put(0x3c, &0x78u32.to_le_bytes());
        put(0x78 + 24 + 112 + 8, &told.to_le_bytes());
        for (k, v) in [(0, 0x500u32), (12, 0x600), (16, 0x700)] {
            put(at + k, &v.to_le_bytes());
        }
        put(0x500, &0x800u64.to_le_bytes());
        put(0x508, &0x900u64.to_le_bytes());
        put(0x600, b"Bink2Scarlett.dll\0");
        put(0x802, b"BinkDoFrameAsyncMulti\0");
        put(0x902, b"BinkDoFrame\0");
        m
    }

    #[test]
    fn imports_are_found_also_when_the_runner_emptied_the_header() {
        let m = module(0x400, 0x400);
        let base = m.as_ptr() as usize;
        assert_eq!(import_slot_any(base, "BinkDoFrame"), Some(base + 0x708));
        assert_eq!(import_slot(base, "BINK2scarlett.dll", "BinkDoFrame"), Some(base + 0x708));
        assert_eq!(import_slot(base, "Bink2.dll", "BinkDoFrame"), None);
        // As larp leaves it: the header points at an empty list.
        let m = module(GAME_IMPORTS, 0x1000);
        let base = m.as_ptr() as usize;
        assert_eq!(import_slot_any(base, "BinkDoFrame"), Some(base + 0x708));
        assert_eq!(import_slot_any(base, "BinkClose"), None);
    }
}
