//! The menu (F1 by default) and the manual scene cover.
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering::Relaxed};

use windows_sys::Win32::Foundation::{HWND, LPARAM, LRESULT, POINT, RECT, SIZE, WPARAM};
use windows_sys::Win32::Graphics::Gdi::{
    BeginPaint, BitBlt, ClientToScreen, CreateCompatibleBitmap, CreateCompatibleDC, CreateFontW,
    CreatePen, CreateRoundRectRgn, DrawTextW, DT_LEFT, DT_NOPREFIX, DT_WORDBREAK, CreateSolidBrush, DeleteDC, DeleteObject, EndPaint, FillRect,
    GetTextExtentPoint32W, InvalidateRect, RoundRect, SelectObject, SetBkMode, SetPixelV,
    SetTextColor, SetWindowRgn, TextOutW, HDC, PAINTSTRUCT, PS_SOLID, SRCCOPY, TRANSPARENT,
};
use windows_sys::Win32::System::LibraryLoader::GetModuleHandleW;
use windows_sys::Win32::System::Threading::GetCurrentProcessId;
use windows_sys::Win32::UI::Input::KeyboardAndMouse::{
    GetAsyncKeyState, VK_DOWN, VK_LEFT, VK_RETURN, VK_RIGHT, VK_UP,
};
use windows_sys::Win32::UI::Input::XboxController::{
    XInputGetState, XINPUT_GAMEPAD_A, XINPUT_GAMEPAD_DPAD_DOWN, XINPUT_GAMEPAD_DPAD_LEFT,
    XINPUT_GAMEPAD_DPAD_RIGHT, XINPUT_GAMEPAD_DPAD_UP, XINPUT_GAMEPAD_RIGHT_SHOULDER, XINPUT_STATE,
};
use windows_sys::Win32::UI::WindowsAndMessaging::{
    CreateWindowExW, DefWindowProcW, DispatchMessageW, EnumWindows, GetClientRect,
    GetForegroundWindow, GetWindow, GetWindowLongW, GetWindowThreadProcessId, IsIconic,
    IsWindowVisible, MsgWaitForMultipleObjects, PeekMessageW, RegisterClassW,
    SetLayeredWindowAttributes, SetWindowPos, ShowWindow, TranslateMessage, GWL_EXSTYLE,
    GW_HWNDPREV, HWND_NOTOPMOST, HWND_TOP, HWND_TOPMOST, LWA_ALPHA, MSG, PM_REMOVE, QS_ALLINPUT,
    SWP_NOACTIVATE, SWP_NOZORDER, SWP_SHOWWINDOW, SW_HIDE, WM_PAINT, WNDCLASSW, WS_EX_LAYERED, WS_EX_NOACTIVATE,
    WS_EX_TOOLWINDOW, WS_EX_TOPMOST, WS_EX_TRANSPARENT, WS_POPUP,
};

use crate::settings;

static OPEN: AtomicBool = AtomicBool::new(false);
/// The place in the main screen's items.
static ROW: AtomicUsize = AtomicUsize::new(0);
static OVERLAY: AtomicUsize = AtomicUsize::new(0);
/// Whether the menu was last driven with the pad: the key hints then name the pad's buttons.
static PAD: AtomicBool = AtomicBool::new(false);

pub fn is_open() -> bool {
    OPEN.load(Relaxed)
}

const PAGE: u32 = rgb(0x14, 0x14, 0x15);
const CARD: u32 = rgb(0x19, 0x19, 0x1B);
const RAISED: u32 = rgb(0x23, 0x23, 0x25);
/// The primary text at 8% over the page, and a raised surface's top edge.
const HAIR: u32 = rgb(0x25, 0x25, 0x26);
const SHINE: u32 = rgb(0x30, 0x30, 0x32);
const DOTS: u32 = rgb(0x37, 0x37, 0x39);
const TEXT: u32 = rgb(0xED, 0xED, 0xED);
const SECOND: u32 = rgb(0xA1, 0xA1, 0xA6);
const MUTED: u32 = rgb(0x85, 0x85, 0x8B);
const ACCENT: u32 = rgb(0xE0, 0x38, 0x7F);

// The measures, all on a 4 px grid.
/// The list's width; the explanation panel stands at its right.
const WIDTH: i32 = 520;
const SIDE: i32 = 300;
const FULL: i32 = WIDTH + SIDE;
/// Tall enough for the explanation panel.
const MIN_HEIGHT: i32 = 400;
const HEAD_H: i32 = 48;
const EDGE: i32 = 20;
/// A card: 8 px from the window's edge, 4 px of padding, its rows 12 px further in.
const CARD_X: i32 = 8;
const CARD_W: i32 = WIDTH - 2 * CARD_X;
const ITEM_X: i32 = CARD_X + 4;
const ITEM_W: i32 = CARD_W - 8;

const ROW_H: i32 = 32;
const FOOT_H: i32 = 48;
const MOST_HEIGHT: i32 = 752;

const fn rgb(r: u8, g: u8, b: u8) -> u32 {
    r as u32 | (g as u32) << 8 | (b as u32) << 16
}

fn wide(s: &str) -> Vec<u16> {
    s.encode_utf16().collect()
}

#[derive(Clone, Copy, PartialEq, Debug)]
enum Item {
    Npc,
    /// 0 women, 1 men, 2 scenes and pictures, 3 speech and subtitles.
    Group(usize),
    /// A garment level: 0..8 women, 8..16 men (see `settings::LEVELS`).
    Rule(usize),
    /// An entry of `MEDIA`.
    Media(usize),
    /// The key that opens the menu.
    Key,
    /// Which parts of the mod work.
    Status,
    /// Writes the outfits checked in the last 90 seconds to the log.
    Report,
}
/// How many outfits the last "Report a miss" wrote (shown on its row).
static REPORTED: AtomicUsize = AtomicUsize::new(usize::MAX);
/// Waiting for the new menu key (Enter on "Menu key").
static CAPTURE: AtomicBool = AtomicBool::new(false);
const GROUPS: [&str; 4] = ["Women", "Men", "Scenes & pictures", "Speech & subtitles"];
/// No group open.
const NONE: usize = 4;
/// The garment levels, most covered first: four lengths of tops, three of bottoms, then nudity.
/// Each row asks whether that length may be worn (Allowed / Blocked).
const LEVEL_LABELS: [[&str; 8]; 2] = [
    [
        "Short sleeves (tops, dresses)",
        "Sleeveless, tank tops",
        "Crop tops (bare stomach)",
        "Bra or bikini top only",
        "Knee-length shorts, skirts",
        "Shorts, skirts above the knee",
        "Underwear, bikini bottoms",
        "Full nudity",
    ],
    [
        "Short sleeves (tops)",
        "Sleeveless, tank tops",
        "Crop tops (bare stomach)",
        "Shirtless",
        "Knee-length shorts",
        "Shorts above the knee",
        "Underwear, swim briefs",
        "Full nudity",
    ],
];
const LEVEL_HELP: [&str; 8] = [
    "Any top, shirt or dress whose sleeve ends above the elbow (a T-shirt).\n\nAllowed: short sleeves may be worn.\nBlocked: sleeves must reach below the elbow; everything shorter on top is blocked too.",
    "No sleeves: tank tops, straps, bare shoulders, a low neckline or an open back.\n\nAllowed: sleeveless may be worn (short sleeves too).\nBlocked: tops keep at least short sleeves.",
    "A bare stomach between top and bottom (all layers counted together).\n\nAllowed: crop tops may be worn (sleeveless and short sleeves too).\nBlocked: the stomach stays covered.",
    "Nothing over the chest but a bra or a bikini top.\n\nAllowed: bra or bikini top alone (all longer tops too).\nBlocked: a real top is worn over it.",
    "Shorts, skirts or dresses whose hem touches the knee, even partly.\n\nAllowed: knee length may be worn.\nBlocked: long trousers, long skirts or long dresses only; everything shorter is blocked too.",
    "Hems above the knee that show the thighs: shorts, mini skirts, short dresses.\n\nAllowed: above the knee may be worn (knee length too).\nBlocked: hems reach at least the knee.",
    "Nothing below the waist but underwear or swimwear, or bare buttocks (thong, high-leg).\n\nAllowed: underwear or bikini bottoms alone (all longer too).\nBlocked: shorts or longer are worn over it.",
    "A fully bare chest or intimate area.\n\nBlocked whenever any other row is blocked.",
];
/// Short names of what each body may wear at most, for the group row: tops, then bottoms.
const TOP_REACH: [&str; 5] = ["long sleeves", "short sleeves", "sleeveless", "crop top", "bra"];
const BOTTOM_REACH: [&str; 4] = ["long", "knee", "short", "underwear"];
/// Scenes and speech: (name, setting bit, group, explanation).
const MEDIA: [(&str, usize, usize, &str); 11] = [
    (
        "Videos and pictures",
        settings::MEDIA_SCENES,
        2,
        "Clothing: blurs a cutscene, video or picture while it shows what your Women / Men levels block (e.g. underwear, nudity). Only that picture: a TV or poster on its own, a full-screen video the screen. Sound is not changed.",
    ),
    (
        "Hugs",
        settings::MEDIA_HUGS,
        2,
        "Action: blurs hugs in cutscenes and videos while they last. Sound is not changed.",
    ),
    (
        "Kisses",
        settings::MEDIA_KISSES,
        2,
        "Action: blurs kisses in cutscenes and videos while they last. Sound is not changed.",
    ),
    (
        "Sexual content",
        settings::MEDIA_SEX_SCENES,
        2,
        "Action: blurs sexual acts (making out on a bed, straddling, lap and strip dances) while they last. The scene and the story go on. To silence them too, turn on Sexual sounds.",
    ),
    (
        "Sexual hints",
        settings::MEDIA_SEX_HINTS,
        2,
        "Pictures and videos that hint at sex without showing it: a suggestive slogan, pose, caption or meme, strip-club ads, foot-fetish photos, innuendo emoji. Pictures turn plain grey, videos are blurred for that moment.",
    ),
    (
        "Loading screens",
        settings::MEDIA_LOADING,
        2,
        "Takes a person out of a loading screen's art when what they wear is blocked by your Women / Men levels; the rest of the picture stays.",
    ),
    (
        "Strong profanity",
        settings::MEDIA_PROFANITY,
        3,
        "Strong curse words (f***, s***, b****).",
    ),
    (
        "Mild language",
        settings::MEDIA_MILD,
        3,
        "Mild words and put-downs (damn, hell, crap, stupid, idiot, junkie, scumbag).",
    ),
    (
        "Slurs",
        settings::MEDIA_SLURS,
        3,
        "Racial and other slurs.",
    ),
    (
        "Sexual talk",
        settings::MEDIA_SEX_TALK,
        3,
        "Sexual words and phrases.",
    ),
    (
        "Sexual sounds",
        settings::MEDIA_SEX_SOUNDS,
        3,
        "Mutes moaning and other sexual sounds, and the voices of a sexual scene while it lasts (music and effects go on). Judged by context: pain, effort and laughter stay.",
    ),
];
/// Under every switch that hides pictures: nothing makes the game drop one it has loaded.
const LOADED: &str = "Pictures already loaded stay as they are after a change, on or off: they come back, or go grey, when the game loads them again.";
static EXPANDED: AtomicUsize = AtomicUsize::new(NONE);
/// Level numbers of a body: 0..8 women, 8..16 men.
fn range(g: usize) -> impl ExactSizeIterator<Item = usize> {
    g * 8..g * 8 + 8
}
fn bits_of(f: usize) -> usize {
    settings::LEVELS[f / 8][f % 8]
}
/// The word kinds, switched Off / Mute / Subtitles / Both.
fn is_words(bit: usize) -> bool {
    matches!(bit, settings::MEDIA_PROFANITY | settings::MEDIA_MILD | settings::MEDIA_SLURS | settings::MEDIA_SEX_TALK)
}
fn media_of(g: usize) -> impl Iterator<Item = usize> {
    (0..MEDIA.len()).filter(move |&i| MEDIA[i].2 == g)
}
fn groups() -> Vec<Vec<Item>> {
    let mut rows = vec![vec![Item::Npc]];
    let open = EXPANDED.load(Relaxed);
    for g in 0..GROUPS.len() {
        let mut group = vec![Item::Group(g)];
        if g < 2 && settings::npc() && open == g {
            group.extend(range(g).map(Item::Rule));
        }
        if g >= 2 && open == g {
            group.extend(media_of(g).map(Item::Media));
        }
        rows.push(group);
    }
    rows.push(vec![Item::Key, Item::Status, Item::Report]);
    rows
}
fn items() -> Vec<Item> {
    groups().into_iter().flatten().collect()
}
fn layout() -> (Vec<(Item, RECT)>, Vec<RECT>, i32) {
    let mut places = Vec::new();
    let mut cards = Vec::new();
    let mut y = HEAD_H + 8;
    for group in groups() {
        let top = y;
        y += 4;
        for item in group {
            places.push((
                item,
                RECT {
                    left: ITEM_X,
                    top: y,
                    right: ITEM_X + ITEM_W,
                    bottom: y + ROW_H,
                },
            ));
            y += ROW_H;
        }
        y += 4;
        cards.push(RECT {
            left: CARD_X,
            top,
            right: CARD_X + CARD_W,
            bottom: y,
        });
        y += 8;
    }
    (places, cards, (y + FOOT_H).max(MIN_HEIGHT))
}
fn height() -> i32 {
    layout().2.min(MOST_HEIGHT)
}
fn item_text(item: Item) -> (&'static str, String) {
    let mask = settings::rules();
    let media = settings::media_raw();
    match item {
        Item::Npc => (
            "Clothing filter",
            if mask == 0 { "Off" } else { "On" }.into(),
        ),
        Item::Group(g) => {
            let open = EXPANDED.load(Relaxed) == g && (g >= 2 || mask != 0);
            let sign = if open { "-" } else { "+" };
            let state = if g < 2 {
                // What is worn at most: the allowed levels of each chain, in order.
                let top = (0..4).take_while(|&k| mask & bits_of(g * 8 + k) == 0).count();
                let bottom = (4..7).take_while(|&k| mask & bits_of(g * 8 + k) == 0).count();
                let men_top = if g == 1 && top == 4 { "shirtless" } else { TOP_REACH[top] };
                format!("Top: {men_top} \u{00b7} Bottom: {}    {sign}", BOTTOM_REACH[bottom])
            } else {
                let n = media_of(g)
                    .filter(|&i| media & (MEDIA[i].1 | if is_words(MEDIA[i].1) { MEDIA[i].1 << settings::SUBTITLE_SHIFT } else { 0 }) != 0)
                    .count();
                format!("{n} / {} on    {sign}", media_of(g).count())
            };
            (GROUPS[g], state)
        }
        Item::Rule(f) => (
            LEVEL_LABELS[f / 8][f % 8],
            if mask & bits_of(f) != 0 {
                "Blocked"
            } else {
                "Allowed"
            }
            .into(),
        ),
        Item::Media(i) if is_words(MEDIA[i].1) => (
            MEDIA[i].0,
            ["Off", "Mute", "Text", "Mute + text"][usize::from(settings::word_mode(MEDIA[i].1))].into(),
        ),
        Item::Media(i) => (
            MEDIA[i].0,
            if media & MEDIA[i].1 != 0 { "On" } else { "Off" }.into(),
        ),
        Item::Key => (
            "Menu key",
            if CAPTURE.load(Relaxed) { "Press a key...".into() } else { settings::menu_key_name() },
        ),
        Item::Status => ("Status", crate::parts::short()),
        Item::Report => (
            "Report a miss",
            match REPORTED.load(Relaxed) {
                usize::MAX => "Enter".into(),
                n => format!("{n} saved"),
            },
        ),
    }
}
fn item_help(item: Item) -> String {
    match item {
        Item::Npc => "Dresses every character by the levels you allow: a blocked garment is replaced by the closest allowed one of the same kind (swimwear stays swimwear). Pause hides the screen by hand.".into(),
        Item::Group(g) if g < 2 && !settings::npc() => {
            "Turn on the clothing filter to choose what is allowed.".into()
        }
        Item::Group(g) if g < 2 => format!(
            "What {} may wear. Each row is one length, from the most covered to the least: Allowed means it may be worn.\n\nAllowing a row also allows the longer ones above it; blocking a row also blocks the shorter ones below it.\n\nExample: short sleeves but no tank tops = 'Short sleeves' Allowed, 'Sleeveless' Blocked.\n\nA blocked garment is replaced by the nearest allowed length of the same kind. Changes apply at once, also to characters already on screen.",
            if g == 0 { "women" } else { "men" }
        ),
        Item::Group(2) => "What is blurred in cutscenes, videos, TV screens, posters and loading screens. Clothing follows your Women / Men levels; hugs, kisses and sexual acts have their own switches. Only the picture is blurred, never for words.".into(),
        Item::Group(_) => "Words and sounds in all speech (street, missions, cutscenes). Each kind of word: Mute silences just the word, Subtitles shows it as ****, or both. Nothing here blurs the screen.".into(),
        Item::Rule(f) => LEVEL_HELP[f % 8].into(),
        Item::Key if CAPTURE.load(Relaxed) => "Press the new key now. Escape keeps the old one.".into(),
        Item::Key => "The key that opens and closes this menu. Press Enter, then the new key (Escape cancels); it is saved at once.\n\nPick a key your runner does not use: VODKA keeps F5 to F8, VIctory F2 to F12. On an Xbox pad, RB + D-pad Right always opens the menu.".into(),
        Item::Status => format!("{}\n\nDetails are in content-filter.log.", crate::parts::full()),
        Item::Report => "Saw a character the filter should have changed? Press Enter right away: every outfit checked in the last 90 seconds is written to content-filter.log beside the DLL, so the miss can be found and fixed. Send that file with your report.".into(),
        Item::Media(i) => format!(
            "{}\n\n{}",
            MEDIA[i].3,
            match (MEDIA[i].2, MEDIA[i].1) {
                (_, settings::MEDIA_SEX_SOUNDS) => "Status: active in sexual cutscenes and for the moaning sounds of street and story voices (only those judged sexual by both sound and context).".into(),
                (3, _) => "Mute: silenced in the speech of the city, the story and cutscenes. Text: **** in subtitles and in all other text on screen (phone messages, e-mails, web pages, the social feed, menus).".into(),
                (_, settings::MEDIA_LOADING) => {
                    let (now, all) = crate::loading::layers(settings::rules());
                    format!("Status: active. The table knows {all} figures (a character or a crowd) in {} loading screens; {now} of them show what your Women / Men levels block. The rest of the loading screen stays. A change, on or off, shows when the game loads the screen again.", crate::loading::streams())
                }
                (_, settings::MEDIA_SEX_HINTS) => format!("Status: active on pictures in the world and on the phone, laptop and cards (a hidden picture loads as plain grey). {LOADED}"),
                (_, settings::MEDIA_HUGS | settings::MEDIA_KISSES | settings::MEDIA_SEX_SCENES | settings::MEDIA_SCENES) => {
                    format!("Status: active in story cutscenes (blur) and on posters, billboards and photos in the world (a hidden picture loads as plain grey). {LOADED}\n\nVideos and TV: {} videos have moments that can be hidden. A hidden moment is covered with plain grey in the video itself (only the TV screen in the world, the whole screen for a full-screen video).", crate::video::videos())
                }
                _ => "Status: being mapped; not active yet.".into(),
            }
        ),
    }
}
fn change(item: Item) {
    match item {
        Item::Npc => {
            settings::toggle_npc();
            if EXPANDED.load(Relaxed) < 2 {
                EXPANDED.store(NONE, Relaxed);
            }
        }
        Item::Group(g) => {
            if g >= 2 || settings::npc() {
                EXPANDED.store(if EXPANDED.load(Relaxed) == g { NONE } else { g }, Relaxed);
                if let Some(at) = items().iter().position(|i| *i == Item::Group(g)) {
                    ROW.store(at, Relaxed);
                }
            }
        }
        Item::Rule(f) => {
            settings::toggle_level(f / 8, f % 8);
            if !settings::npc() {
                ROW.store(0, Relaxed);
                EXPANDED.store(NONE, Relaxed);
            }
        }
        Item::Media(i) if is_words(MEDIA[i].1) => settings::cycle_word(MEDIA[i].1),
        Item::Media(i) => settings::toggle_media(MEDIA[i].1),
        Item::Key => CAPTURE.store(true, Relaxed),
        Item::Status => {}
        Item::Report => REPORTED.store(crate::wears::report_miss(), Relaxed),
    }
}

/// What does not work with this runner, for the menu beside the chosen row's help.
fn notices(row: Item) -> Vec<&'static str> {
    let mut notes: Vec<_> = [settings::notice(), crate::pictures::notice(), crate::loading::notice()].into_iter().flatten().collect();
    if notes.is_empty() && row != Item::Status && crate::parts::lacking() {
        notes.push("Some parts do not work: see Status.");
    }
    notes
}
/// Where text sits in the width given to it.
#[derive(Clone, Copy, PartialEq)]
enum At {
    Left,
    Right,
    Middle,
}

/// What the menu is drawn with: the place to draw, and its fonts. Segoe UI throughout; the two
/// names in Bahnschrift, which ships with Windows 10 and later (without it Windows picks its own).
struct Draw {
    dc: HDC,
    name: *mut core::ffi::c_void,
    normal: *mut core::ffi::c_void,
    note: *mut core::ffi::c_void,
    small: *mut core::ffi::c_void,
    key: *mut core::ffi::c_void,
}

impl Draw {
    fn fill(&self, r: RECT, color: u32) {
        // SAFETY: plain drawing on the window's own DC, between BeginPaint and EndPaint.
        unsafe {
            let b = CreateSolidBrush(color);
            FillRect(self.dc, &r, b);
            DeleteObject(b);
        }
    }

    /// A rectangle with round corners, filled, with an edge of one pixel if one is given.
    fn round(&self, r: RECT, radius: i32, color: u32, edge: Option<u32>) {
        // SAFETY: as above; the brush and pen are ours and put back before they are deleted.
        unsafe {
            let (brush, pen) = (
                CreateSolidBrush(color),
                CreatePen(PS_SOLID, 1, edge.unwrap_or(color)),
            );
            let (b0, p0) = (SelectObject(self.dc, brush), SelectObject(self.dc, pen));
            RoundRect(
                self.dc,
                r.left,
                r.top,
                r.right,
                r.bottom,
                radius * 2,
                radius * 2,
            );
            SelectObject(self.dc, b0);
            SelectObject(self.dc, p0);
            DeleteObject(brush);
            DeleteObject(pen);
        }
    }

    fn size(&self, s: &str, font: *mut core::ffi::c_void) -> (i32, i32) {
        let w = wide(s);
        let mut size = SIZE { cx: 0, cy: 0 };
        // SAFETY: as above.
        unsafe {
            SelectObject(self.dc, font);
            GetTextExtentPoint32W(self.dc, w.as_ptr(), w.len() as i32, &mut size);
        }
        (size.cx, size.cy)
    }

    /// Text in the middle of a box's height, at its left, its right or its middle. Returns the
    /// text's width.
    fn text(&self, r: RECT, at: At, s: &str, color: u32, font: *mut core::ffi::c_void) -> i32 {
        let (cx, cy) = self.size(s, font);
        let x = match at {
            At::Left => r.left,
            At::Right => r.right - cx,
            At::Middle => r.left + (r.right - r.left - cx) / 2,
        };
        let w = wide(s);
        // SAFETY: as above.
        unsafe {
            SetTextColor(self.dc, color);
            TextOutW(
                self.dc,
                x,
                r.top + (r.bottom - r.top - cy) / 2,
                w.as_ptr(),
                w.len() as i32,
            );
        }
        cx
    }

    /// Text broken into lines to fit the box's width, from its top left.
    fn wrapped(&self, r: RECT, s: &str, color: u32, font: *mut core::ffi::c_void) {
        let mut w = wide(s);
        let mut r = r;
        // SAFETY: as above; DrawTextW reads `w` and writes nothing back without DT_MODIFYSTRING.
        unsafe {
            SelectObject(self.dc, font);
            SetTextColor(self.dc, color);
            DrawTextW(
                self.dc,
                w.as_mut_ptr(),
                w.len() as i32,
                &mut r,
                DT_LEFT | DT_WORDBREAK | DT_NOPREFIX,
            );
        }
    }

    /// The place chosen: a raised surface with a lighter top edge, and the accent's tick.
    fn chosen(&self, r: RECT) {
        self.round(r, 4, RAISED, None);
        self.fill(
            RECT {
                left: r.left + 3,
                top: r.top,
                right: r.right - 3,
                bottom: r.top + 1,
            },
            SHINE,
        );
        let mid = (r.top + r.bottom) / 2;
        self.fill(
            RECT {
                left: r.left,
                top: mid - 8,
                right: r.left + 2,
                bottom: mid + 8,
            },
            ACCENT,
        );
    }

    fn key_width(&self, label: &str) -> i32 {
        (self.size(label, self.key).0 + 12).max(20)
    }

    /// A keycap with its top left at `x`, `y`. Returns the place after it.
    fn keycap(&self, x: i32, y: i32, label: &str) -> i32 {
        let w = self.key_width(label);
        let r = RECT {
            left: x,
            top: y,
            right: x + w,
            bottom: y + 20,
        };
        self.round(r, 4, RAISED, Some(HAIR));
        self.text(r, At::Middle, label, SECOND, self.key);
        x + w
    }

    /// Keycaps and what they do, from `x` on. Returns the place after it, 16 px further.
    fn hint(&self, x: i32, y: i32, keys: &[&str], what: &str) -> i32 {
        let mut x = x;
        for (n, key) in keys.iter().enumerate() {
            x = self.keycap(x + if n == 0 { 0 } else { 2 }, y, key);
        }
        x += 6;
        x + self.text(
            RECT {
                left: x,
                top: y,
                right: WIDTH,
                bottom: y + 20,
            },
            At::Left,
            what,
            MUTED,
            self.small,
        ) + 16
    }

    /// The same, ending at `right`.
    fn hint_right(&self, right: i32, y: i32, keys: &[&str], what: &str) {
        let width: i32 = keys.iter().map(|k| self.key_width(k)).sum::<i32>()
            + 2 * (keys.len() as i32 - 1)
            + 6
            + self.size(what, self.small).0;
        self.hint(right - width, y, keys, what);
    }

    /// A row: its name at the left, what it is set to at the right, dots between; chosen, with
    /// the steps at either side of what it is set to.
    fn row(&self, r: RECT, name: &str, value: &str, here: bool) {
        if here {
            self.chosen(r);
        }
        let inner = RECT {
            left: r.left + 12,
            top: r.top,
            right: r.right - 12,
            bottom: r.bottom,
        };
        let left = inner.left
            + self.text(
                inner,
                At::Left,
                name,
                if here { TEXT } else { SECOND },
                self.normal,
            );
        let mut right = inner.right;
        if here {
            right -= self.text(
                RECT { right, ..inner },
                At::Right,
                "\u{203A}",
                MUTED,
                self.normal,
            ) + 8;
        }
        right -= self.text(
            RECT { right, ..inner },
            At::Right,
            value,
            if here { TEXT } else { SECOND },
            self.normal,
        );
        if here {
            right -= self.text(
                RECT {
                    right: right - 8,
                    ..inner
                },
                At::Right,
                "\u{2039}",
                MUTED,
                self.normal,
            ) + 8;
        }
        let y = (r.top + r.bottom) / 2 + 4;
        let mut x = left + 12;
        while x < right - 12 {
            // SAFETY: as above.
            unsafe { SetPixelV(self.dc, x, y, DOTS) };
            x += 3;
        }
    }
}

unsafe fn paint(hwnd: HWND) {
    let mut ps: PAINTSTRUCT = unsafe { std::mem::zeroed() };
    let screen = unsafe { BeginPaint(hwnd, &mut ps) };
    // Drawn into a picture of our own and put on the window in one piece. Drawn straight onto the
    // window, each repaint (twice a second, and at every key) showed for a moment with only its
    // ground and cards on it: a slight flicker, seen with the redrawn menu on 2026-12-07.
    let dc = unsafe { CreateCompatibleDC(screen) };
    let picture = unsafe { CreateCompatibleBitmap(screen, FULL, MOST_HEIGHT) };
    let before = unsafe { SelectObject(dc, picture) };
    let font = |face: &str, size: i32, weight: i32| {
        let face = wide(&format!("{face}\0"));
        // SAFETY: a font of our own, deleted at the end of this routine. A height below zero is
        // the size of the letters in pixels.
        unsafe {
            CreateFontW(
                -size,
                0,
                0,
                0,
                weight,
                0,
                0,
                0,
                0,
                0,
                0,
                5,
                0,
                face.as_ptr(),
            )
        }
    };
    let d = Draw {
        dc,
        name: font("Bahnschrift SemiCondensed", 28, 600),
        normal: font("Segoe UI", 14, 400),
        note: font("Segoe UI", 13, 400),
        small: font("Segoe UI", 12, 400),
        key: font("Segoe UI", 11, 400),
    };
    let title = font("Segoe UI", 14, 600);
    unsafe { SetBkMode(dc, TRANSPARENT as i32) };
    let pad = PAD.load(Relaxed);
    let h = height();
    d.fill(
        RECT {
            left: 0,
            top: 0,
            right: FULL,
            bottom: MOST_HEIGHT,
        },
        PAGE,
    );
    d.round(
        RECT {
            left: 0,
            top: 0,
            right: FULL,
            bottom: h,
        },
        16,
        PAGE,
        Some(HAIR),
    );
    d.fill(
        RECT {
            left: 1,
            top: HEAD_H - 1,
            right: FULL - 1,
            bottom: HEAD_H,
        },
        HAIR,
    );
    let head = RECT {
        left: EDGE,
        top: 0,
        right: FULL - EDGE,
        bottom: HEAD_H,
    };

    {
        let (places, cards, _) = layout();
        d.text(head, At::Left, &format!("Content Filter  {}", crate::VERSION), TEXT, title);
        if pad {
            d.hint_right(FULL - EDGE, 14, &["RB", "\u{2192}"], "Close");
        } else {
            d.hint_right(
                FULL - EDGE,
                14,
                &[settings::menu_key_name().as_str()],
                "Close",
            );
        }
        for card in &cards {
            d.round(*card, 8, CARD, None);
        }
        let at = ROW.load(Relaxed).min(places.len() - 1);
        for (n, (item, r)) in places.iter().enumerate() {
            let here = n == at;
            let (name, value) = item_text(*item);
            let mut rect = *r;
            if matches!(item, Item::Rule(_) | Item::Media(_)) {
                rect.left += 18;
            }
            d.row(rect, name, &value, here);
        }
        // The explanation of the chosen row, in a panel at the right.
        let panel = RECT {
            left: WIDTH,
            top: HEAD_H + 8,
            right: FULL - CARD_X,
            bottom: h - 8,
        };
        d.round(panel, 8, CARD, None);
        let (name, _) = item_text(places[at].0);
        let name = match places[at].0 {
            Item::Rule(f) => format!("{}: {name}", GROUPS[f / 8]),
            _ => name.to_string(),
        };
        let inner = RECT {
            left: panel.left + 16,
            top: panel.top + 12,
            right: panel.right - 16,
            bottom: panel.top + 36,
        };
        d.text(inner, At::Left, &name, TEXT, title);
        let notes = notices(places[at].0);
        let notes_h = if notes.is_empty() { 0 } else { 96 };
        d.wrapped(
            RECT {
                top: inner.bottom + 8,
                bottom: panel.bottom - 12 - notes_h,
                ..inner
            },
            &item_help(places[at].0),
            SECOND,
            d.note,
        );
        if !notes.is_empty() {
            d.wrapped(
                RECT {
                    top: panel.bottom - 12 - notes_h,
                    bottom: panel.bottom - 12,
                    ..inner
                },
                &format!("! {}", notes.join("\n! ")),
                ACCENT,
                d.note,
            );
        }
        let top = places.last().map_or(HEAD_H, |p| p.1.bottom) + 4 + 8;
        let y = top + 4;
        let mut x = EDGE;
        x = d.hint(
            x,
            y,
            &if pad {
                vec!["D-pad"]
            } else {
                vec!["\u{2191}", "\u{2193}"]
            },
            "Move",
        );

        d.hint(x, y, &[if pad { "A" } else { "Enter" }], "Change");
    }
    unsafe {
        for f in [d.name, d.normal, d.note, d.small, d.key, title] {
            DeleteObject(f);
        }
        BitBlt(screen, 0, 0, FULL, MOST_HEIGHT, dc, 0, 0, SRCCOPY);
        SelectObject(dc, before);
        DeleteObject(picture);
        DeleteDC(dc);
        EndPaint(hwnd, &ps);
    }
}

unsafe extern "system" fn wndproc(hwnd: HWND, msg: u32, wparam: WPARAM, lparam: LPARAM) -> LRESULT {
    if msg == WM_PAINT {
        unsafe { paint(hwnd) };
        return 0;
    }
    unsafe { DefWindowProcW(hwnd, msg, wparam, lparam) }
}

// Opaque, click-through scene cover. The game keeps receiving input and audio.
pub(crate) static VIDEO_TIME: AtomicUsize = AtomicUsize::new(0);
// One layer over the game: the compositor's acrylic blur under a 90% dark tint, so shapes and
// skin do not show through (only dim colour). Where acrylic is unavailable the cover stays opaque.
const VEIL_TINT: u32 = 0xE6_20_20_20; // ABGR: 90% opaque dark grey
fn effect(hwnd: HWND, blur: bool) {
    #[repr(C)]
    struct Policy {
        state: i32,
        flags: i32,
        color: u32,
        animation: i32,
    }
    #[repr(C)]
    struct Data {
        attr: i32,
        ptr: *mut Policy,
        size: usize,
    }
    type Set = unsafe extern "system" fn(HWND, *mut Data) -> i32;
    unsafe {
        SetLayeredWindowAttributes(hwnd, 0, 255, LWA_ALPHA);
        let module = GetModuleHandleW(wide("user32.dll\0").as_ptr());
        if module.is_null() {
            return;
        }
        let Some(raw) = windows_sys::Win32::System::LibraryLoader::GetProcAddress(
            module,
            b"SetWindowCompositionAttribute\0".as_ptr(),
        ) else {
            return;
        };
        let set: Set = std::mem::transmute(raw);
        let mut policy = Policy {
            // 4: acrylic blur behind, tinted with `color`.
            state: if blur { 4 } else { 0 },
            flags: 0,
            color: if blur { VEIL_TINT } else { 0 },
            animation: 0,
        };
        let mut d = Data {
            attr: 19,
            ptr: &mut policy,
            size: std::mem::size_of::<Policy>(),
        };
        // The window itself stays fully opaque: the tint and blur are the only see-through.
        set(hwnd, &mut d);
    }
}
static COVER: AtomicUsize = AtomicUsize::new(0);
fn new_cover() -> HWND {
    use windows_sys::Win32::Graphics::Gdi::{GetStockObject, BLACK_BRUSH};
    let name = wide("NpcSceneCover\0");
    unsafe {
        let cls = WNDCLASSW {
            lpfnWndProc: Some(DefWindowProcW),
            hInstance: GetModuleHandleW(std::ptr::null()),
            lpszClassName: name.as_ptr(),
            hbrBackground: GetStockObject(BLACK_BRUSH),
            ..std::mem::zeroed()
        };
        RegisterClassW(&cls);
        let handle = CreateWindowExW(
            WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE,
            name.as_ptr(),
            name.as_ptr(),
            WS_POPUP,
            0,
            0,
            1,
            1,
            std::ptr::null_mut(),
            std::ptr::null_mut(),
            cls.hInstance,
            std::ptr::null(),
        );
        if !handle.is_null() {
            SetLayeredWindowAttributes(handle, 0, 255, LWA_ALPHA);
            COVER.store(handle as usize, Relaxed);
        }
        handle
    }
}
/// Whether the cover shows, and whether as a blur. What was chosen by hand goes with the game in
/// front; a cutscene's moment stays hidden for as long as the game can be seen.
fn cover_now(front: bool, covered: bool, chosen: bool, scene: bool) -> (bool, bool) {
    (front && (covered || chosen) || scene, !covered && (chosen || scene))
}
/// Where the cover goes while another window is in front: right above the game's window, so that
/// what lies over the game lies over the cover too. The window to put it behind, and flags.
fn above(game: HWND, cover: HWND) -> (HWND, u32) {
    // SAFETY: questions about windows; one that is gone gives null or 0.
    let topmost = |w: HWND| unsafe { GetWindowLongW(w, GWL_EXSTYLE) } as u32 & WS_EX_TOPMOST != 0;
    let mut over = unsafe { GetWindow(game, GW_HWNDPREV) };
    if over == cover {
        if topmost(cover) == topmost(game) {
            return (std::ptr::null_mut(), SWP_NOZORDER);
        }
        over = unsafe { GetWindow(cover, GW_HWNDPREV) };
    }
    if !over.is_null() && topmost(over) == topmost(game) {
        return (over, 0);
    }
    // The game's window is the first of the always-on-top ones, or of the others.
    let first = if topmost(game) {
        HWND_TOPMOST
    } else if topmost(cover) {
        HWND_NOTOPMOST
    } else {
        HWND_TOP
    };
    (first, 0)
}
/// Whether Windows does not show the window although it is visible: it is on another desktop.
fn cloaked(hwnd: HWND) -> bool {
    type Get = unsafe extern "system" fn(HWND, u32, *mut u32, u32) -> i32;
    // SAFETY: as in `effect`; the attribute (DWMWA_CLOAKED, 14) is one u32.
    unsafe {
        let module = GetModuleHandleW(wide("dwmapi.dll\0").as_ptr());
        if module.is_null() {
            return false;
        }
        let Some(raw) = windows_sys::Win32::System::LibraryLoader::GetProcAddress(module, b"DwmGetWindowAttribute\0".as_ptr()) else {
            return false;
        };
        let get: Get = std::mem::transmute(raw);
        let mut on = 0;
        get(hwnd, 14, &mut on, 4) == 0 && on != 0
    }
}
/// The game's window as it was last in front: minimised, it must not leave the cover to another
/// window of the process.
static GAME: AtomicUsize = AtomicUsize::new(0);
fn position_cover(cover: HWND, active: bool, front: bool) -> bool {
    if cover.is_null() {
        return false;
    }
    unsafe {
        let known = GAME.load(Relaxed) as HWND;
        if active && IsIconic(known) == 0 {
            let game = if front || known.is_null() { game_window() } else { known };
            let mut rect: RECT = std::mem::zeroed();
            let mut origin = POINT { x: 0, y: 0 };
            if !game.is_null()
                && IsWindowVisible(game) != 0
                && (front || !cloaked(game))
                && GetClientRect(game, &mut rect) != 0
                && rect.right > 0
                && rect.bottom > 0
                && ClientToScreen(game, &mut origin) != 0
            {
                let (behind, flags) = if front { (HWND_TOPMOST, 0) } else { above(game, cover) };
                return SetWindowPos(
                    cover,
                    behind,
                    origin.x,
                    origin.y,
                    rect.right,
                    rect.bottom,
                    SWP_NOACTIVATE | SWP_SHOWWINDOW | flags,
                ) != 0;
            }
        }
        ShowWindow(cover, SW_HIDE);
    }
    false
}
fn game_window() -> HWND {
    struct Find {
        pid: u32,
        ours: usize,
        best: HWND,
        area: i64,
    }
    unsafe extern "system" fn each(hwnd: HWND, lparam: LPARAM) -> i32 {
        let f = unsafe { &mut *(lparam as *mut Find) };
        let mut pid = 0;
        unsafe { GetWindowThreadProcessId(hwnd, &mut pid) };
        if pid == f.pid
            && hwnd as usize != f.ours
            && hwnd as usize != COVER.load(Relaxed)
            && unsafe { IsWindowVisible(hwnd) } != 0
        {
            let mut r: RECT = unsafe { std::mem::zeroed() };
            unsafe { GetClientRect(hwnd, &mut r) };
            let area = i64::from(r.right - r.left) * i64::from(r.bottom - r.top);
            if area > f.area {
                f.area = area;
                f.best = hwnd;
            }
        }
        1
    }
    let mut f = Find {
        pid: unsafe { GetCurrentProcessId() },
        ours: OVERLAY.load(Relaxed),
        best: std::ptr::null_mut(),
        area: 0,
    };
    unsafe { EnumWindows(Some(each), &mut f as *mut Find as LPARAM) };
    f.best
}

fn foreground_is_ours() -> bool {
    let w = unsafe { GetForegroundWindow() };
    if w.is_null() {
        return false;
    }
    let mut pid = 0;
    unsafe { GetWindowThreadProcessId(w, &mut pid) };
    pid == unsafe { GetCurrentProcessId() }
}

/// The menu's thread: makes the window, then every 16 ms reads the keys and the pad.
pub fn run() {
    let class = wide("ContentFilterMenu\0");
    let wc = WNDCLASSW {
        lpfnWndProc: Some(wndproc),
        hInstance: unsafe { GetModuleHandleW(std::ptr::null()) },
        lpszClassName: class.as_ptr(),
        ..unsafe { std::mem::zeroed() }
    };
    unsafe { RegisterClassW(&wc) };
    let title = wide("Content Filter\0");
    let hwnd = unsafe {
        CreateWindowExW(
            WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE,
            class.as_ptr(),
            title.as_ptr(),
            WS_POPUP,
            0,
            0,
            FULL,
            MOST_HEIGHT,
            std::ptr::null_mut(),
            std::ptr::null_mut(),
            wc.hInstance,
            std::ptr::null(),
        )
    };
    if hwnd.is_null() {
        crate::log("menu: its window could not be made");
        return;
    }
    OVERLAY.store(hwnd as usize, Relaxed);
    unsafe { SetLayeredWindowAttributes(hwnd, 0, 242, LWA_ALPHA) };
    crate::log(&format!(
        "menu ready: {} (or RB + D-pad Right on an Xbox pad) opens it",
        settings::menu_key_name()
    ));

    let mut keys_before = [false; 6];
    let mut cap_before = [false; 256];
    let mut capturing = false;
    let mut capture_frames = 0u32;
    // The cover is only created on first use.
    let mut cover = std::ptr::null_mut::<core::ffi::c_void>();
    let mut cover_key = false;
    let mut covered = false;
    let (mut manual, mut automatic, mut prev_manual, mut prev_auto, mut prev_effect) =
        (false, false, false, false, false);
    let mut visible_cover = false;
    let mut prev_front = false;
    let mut prev_scene = false;
    // How long Up or Down (key or D-pad) has been held, in frames: a held one moves on.
    let mut held: [u32; 2] = [0, 0];
    let mut pad_before: u16 = 0;
    let mut shown = false;
    let mut frame = 0u64;
    // The height the window's round corners were last cut for.
    let mut cut_for = 0;
    loop {
        frame += 1;
        let mut msg: MSG = unsafe { std::mem::zeroed() };
        while unsafe { PeekMessageW(&mut msg, std::ptr::null_mut(), 0, 0, PM_REMOVE) } != 0 {
            unsafe {
                TranslateMessage(&msg);
                DispatchMessageW(&msg);
            }
        }
        let front = foreground_is_ours();
        // The keyboard: edges of F5, the arrows and Enter (our own reads, not the hidden ones).
        let vks = [
            settings::menu_key(),
            VK_UP,
            VK_DOWN,
            VK_LEFT,
            VK_RIGHT,
            VK_RETURN,
        ];
        let mut pressed = [false; 6];
        for (i, vk) in vks.iter().enumerate() {
            let down = unsafe { GetAsyncKeyState(i32::from(*vk)) } as u16 & 0x8000 != 0;
            pressed[i] = front && down && !keys_before[i];
            keys_before[i] = down;
        }
        // The first Xbox pad that answers.
        let mut pad: u16 = 0;
        for user in 0..4 {
            let mut st: XINPUT_STATE = unsafe { std::mem::zeroed() };
            if unsafe { XInputGetState(user, &mut st) } == 0 {
                pad = st.Gamepad.wButtons;
                break;
            }
        }
        let pad_new = pad & !pad_before;
        pad_before = pad;
        let pad_on = |b: u16| front && pad_new & b != 0;
        // Up and Down held: after a third of a second, one step every third frame.
        let up_down = [
            unsafe { GetAsyncKeyState(i32::from(VK_UP)) } as u16 & 0x8000 != 0
                || pad & XINPUT_GAMEPAD_DPAD_UP != 0,
            unsafe { GetAsyncKeyState(i32::from(VK_DOWN)) } as u16 & 0x8000 != 0
                || pad & XINPUT_GAMEPAD_DPAD_DOWN != 0,
        ];
        let mut again = [false; 2];
        for i in 0..2 {
            held[i] = if front && up_down[i] { held[i] + 1 } else { 0 };
            again[i] = held[i] > 20 && held[i] % 3 == 0;
        }
        // Pause/Break or Ctrl+End, independent of NPC filtering and the F5 menu.
        let down = |key| (unsafe { GetAsyncKeyState(key) } as u16 & 0x8000) != 0;
        let cover_down = (settings::menu_key() != 0x13 && down(0x13)) || (down(0x11) && down(0x23));
        let home = down(0x11) && down(0x24);
        let ins = down(0x11) && down(0x2d);
        if front && home && !prev_manual {
            manual = !manual;
            covered = false;
        }
        if front && ins && !prev_auto {
            automatic = !automatic;
            crate::log(&format!("Video blur mode {automatic}"));
        }
        prev_manual = home;
        prev_auto = ins;
        if front && cover_down && !cover_key {
            covered = !covered;
            manual = false;
        }
        cover_key = cover_down;
        let auto = automatic && crate::wears::playing();
        crate::speech::turn();
        let scene = crate::speech::scene_blur();
        if scene != prev_scene {
            crate::log(&format!("scene blur {} (info {:#x})", if scene { "on" } else { "off" }, crate::speech::scene_info()));
            prev_scene = scene;
        }
        let (active, blur) = cover_now(front, covered, manual || auto, scene);
        // Made as soon as a scene of the table is there: showing it is then all that is left.
        if (active || crate::scenes::near()) && cover.is_null() {
            cover = new_cover();
        }
        if !cover.is_null() && prev_effect != blur {
            effect(cover, blur);
            prev_effect = blur;
        }
        if active != visible_cover || (visible_cover && (frame % 8 == 0 || front != prev_front)) {
            let _spent = crate::spent::on(crate::spent::COVER);
            visible_cover = position_cover(cover, active, front);
        }
        crate::spent::cover(visible_cover && scene);
        prev_front = front;
        if front && frame % 64 == 0 {
            GAME.store(game_window() as usize, Relaxed);
        }
        let pad_toggle = front
            && pad & XINPUT_GAMEPAD_RIGHT_SHOULDER != 0
            && pad_new & XINPUT_GAMEPAD_DPAD_RIGHT != 0;
        // Waiting for a new menu key: the first key that goes down now is it (Escape cancels,
        // ten seconds give up). Nothing else in the menu moves meanwhile.
        if CAPTURE.load(Relaxed) {
            if !capturing {
                capturing = true;
                capture_frames = 0;
                for vk in 0..256 {
                    cap_before[vk] = unsafe { GetAsyncKeyState(vk as i32) } as u16 & 0x8000 != 0;
                }
            }
            capture_frames += 1;
            let mut done = !OPEN.load(Relaxed) || !front || capture_frames > 600;
            for vk in 0x08..0xFFusize {
                let down = unsafe { GetAsyncKeyState(vk as i32) } as u16 & 0x8000 != 0;
                if down && !cap_before[vk] && !done {
                    if vk == 0x1B {
                        done = true;
                    } else if settings::set_menu_key(vk as u16) {
                        crate::log(&format!("menu key changed to {}", settings::menu_key_name()));
                        // Held now: it must not close the menu as it is let go and pressed.
                        keys_before[0] = true;
                        done = true;
                    }
                }
                cap_before[vk] = down;
            }
            if done {
                CAPTURE.store(false, Relaxed);
                capturing = false;
            }
            unsafe { InvalidateRect(hwnd, std::ptr::null(), 0) };
            unsafe { MsgWaitForMultipleObjects(0, std::ptr::null(), 0, 16, QS_ALLINPUT) };
            continue;
        }
        let toggle = pressed[0] || pad_toggle;
        let mut dirty = false;
        // The hints name the keys of what was used last.
        let by_pad = front && pad_new != 0;
        let by_keys = pressed.iter().any(|p| *p);
        if (by_pad || by_keys) && PAD.swap(by_pad, Relaxed) != by_pad {
            dirty = true;
        }
        if toggle {
            let open = !OPEN.load(Relaxed);
            OPEN.store(open, Relaxed);
            dirty = true;
        } else if OPEN.load(Relaxed) {
            let list = items();
            let row = ROW.load(Relaxed).min(list.len() - 1);
            let item = list[row];
            if pressed[1] || pad_on(XINPUT_GAMEPAD_DPAD_UP) || again[0] {
                ROW.store((row + list.len() - 1) % list.len(), Relaxed);
                dirty = true;
            }
            if pressed[2] || pad_on(XINPUT_GAMEPAD_DPAD_DOWN) || again[1] {
                ROW.store((row + 1) % list.len(), Relaxed);
                dirty = true;
            }
            if pressed[3]
                || pressed[4]
                || pressed[5]
                || pad_on(XINPUT_GAMEPAD_DPAD_LEFT)
                || pad_on(XINPUT_GAMEPAD_DPAD_RIGHT)
                || pad_on(XINPUT_GAMEPAD_A)
            {
                change(item);
                dirty = true;
            }
        }
        // Shown while open and the game is in front; placed over the game window's top left.
        let want = OPEN.load(Relaxed) && front;
        if want {
            let game = game_window();
            let mut p = POINT { x: 40, y: 40 };
            if !game.is_null() {
                unsafe { ClientToScreen(game, &mut p) };
            }
            let h = height();
            if h != cut_for {
                // The window's own shape: round corners, for the height it has now. The region
                // is the window's from here on.
                unsafe {
                    SetWindowRgn(hwnd, CreateRoundRectRgn(0, 0, FULL + 1, h + 1, 32, 32), 1)
                };
                cut_for = h;
                dirty = true;
            }
            unsafe {
                SetWindowPos(
                    hwnd,
                    HWND_TOPMOST,
                    p.x,
                    p.y,
                    FULL,
                    h,
                    SWP_NOACTIVATE | SWP_SHOWWINDOW,
                )
            };
            // Also twice a second: what is known of a character (its looks, whether it can be
            // worn) comes in from the game's thread after the choice.
            if dirty || !shown || frame % 30 == 0 {
                unsafe { InvalidateRect(hwnd, std::ptr::null(), 0) };
            }
        } else if shown {
            unsafe { ShowWindow(hwnd, SW_HIDE) };
        }
        shown = want;
        // Wake early for window messages.
        unsafe { MsgWaitForMultipleObjects(0, std::ptr::null(), 0, 16, QS_ALLINPUT) };
    }
}

#[cfg(test)]
#[test]
fn a_hidden_moment_stays_covered_behind_another_window() {
    for (covered, chosen, scene) in (0..8).map(|b| (b & 1 != 0, b & 2 != 0, b & 4 != 0)) {
        // In front: as it always was.
        assert_eq!(cover_now(true, covered, chosen, scene), (covered || chosen || scene, !covered && (chosen || scene)));
        // Behind: for the cutscene only.
        assert_eq!(cover_now(false, covered, chosen, scene).0, scene);
    }
    assert_eq!(cover_now(false, false, false, true), (true, true));
}
#[cfg(test)]
#[test]
fn the_menus_numbers_are_the_tables() {
    let help = |bit| item_help(Item::Media(MEDIA.iter().position(|m| m.1 == bit).unwrap()));
    let numbers = |text: &str| -> Vec<usize> {
        text.split(|c: char| !c.is_ascii_digit()).filter_map(|n| n.parse().ok()).collect()
    };
    let (screens, videos) = (crate::loading::streams(), crate::video::videos());
    let layers = crate::loading::all_levels();
    settings::test_rules(Some(0x3010ea));
    let now = layers.iter().filter(|&&lv| crate::loading::hides(lv, settings::MEDIA_LOADING, 0x3010ea)).count();
    assert!(0 < now && now < layers.len());
    assert_eq!(numbers(&help(settings::MEDIA_LOADING)), [layers.len(), screens, now]);
    settings::test_rules(Some(0));
    assert_eq!(numbers(&help(settings::MEDIA_LOADING)), [layers.len(), screens, 0]);
    settings::test_rules(None);
    for bit in [settings::MEDIA_SCENES, settings::MEDIA_HUGS, settings::MEDIA_KISSES, settings::MEDIA_SEX_SCENES] {
        assert_eq!(numbers(&help(bit)), [videos]);
        assert!(help(bit).contains(LOADED));
    }
    assert!(help(settings::MEDIA_SEX_HINTS).contains(LOADED));
    // No other row gives a number of its own.
    for i in media_of(3).chain([MEDIA.iter().position(|m| m.1 == settings::MEDIA_SEX_HINTS).unwrap()]) {
        assert!(numbers(&item_help(Item::Media(i))).is_empty(), "{}", MEDIA[i].0);
    }
}
/// With windows of our own that are never shown.
#[cfg(test)]
#[test]
fn the_cover_goes_right_above_the_game() {
    use windows_sys::Win32::UI::WindowsAndMessaging::{DestroyWindow, GetClassNameW, HWND_BOTTOM, SWP_NOMOVE, SWP_NOSIZE};
    let name = wide("ContentFilterTest\0");
    let make = |style| unsafe {
        let cls = WNDCLASSW { lpfnWndProc: Some(DefWindowProcW), lpszClassName: name.as_ptr(), ..std::mem::zeroed() };
        RegisterClassW(&cls);
        let null = std::ptr::null_mut();
        CreateWindowExW(style | WS_EX_NOACTIVATE, name.as_ptr(), name.as_ptr(), WS_POPUP, 0, 0, 1, 1, null, null, null, std::ptr::null())
    };
    let put = |w, after, flags| unsafe { SetWindowPos(w, after, 0, 0, 0, 0, SWP_NOACTIVATE | SWP_NOMOVE | SWP_NOSIZE | flags) };
    let over = |w| unsafe { GetWindow(w, GW_HWNDPREV) };
    let topmost = |w| unsafe { GetWindowLongW(w, GWL_EXSTYLE) } as u32 & WS_EX_TOPMOST != 0;
    let (game, other, cover) = (make(0), make(0), make(WS_EX_TOPMOST));
    assert!(!game.is_null() && !other.is_null() && topmost(cover));
    // Somewhere above it: Windows keeps small windows of its own beside each one.
    let higher = |w, than| {
        let mut at = over(than);
        while !at.is_null() && at != w {
            at = over(at);
        }
        at == w
    };
    // For a failure: every window down to the lowest of ours, as they lie then.
    let order = || {
        unsafe extern "system" fn each(w: HWND, all: LPARAM) -> i32 {
            unsafe { (*(all as *mut Vec<HWND>)).push(w) };
            1
        }
        let mut all: Vec<HWND> = Vec::new();
        unsafe { EnumWindows(Some(each), &mut all as *mut Vec<HWND> as LPARAM) };
        let ours = [(game, "GAME"), (other, "OTHER"), (cover, "COVER")];
        let end = all.iter().rposition(|w| ours.iter().any(|o| o.0 == *w)).map_or(0, |n| n + 1);
        let mut lines = String::from("the windows, highest first:");
        for &w in &all[..end] {
            let mut class = [0u16; 64];
            let n = unsafe { GetClassNameW(w, class.as_mut_ptr(), 64) }.max(0) as usize;
            let class = String::from_utf16_lossy(&class[..n]);
            let name = ours.iter().find(|o| o.0 == w).map_or(class.as_str(), |o| o.1);
            let (top, shown) = (topmost(w), unsafe { IsWindowVisible(w) } != 0);
            lines.push_str(&format!("\n  {name}{}{}", if top { ", on top" } else { "" }, if shown { ", visible" } else { "" }));
        }
        lines
    };
    // Another program's windows may move in between (a game that is always on top): a few tries,
    // a moment apart.
    let settle = |ready: &dyn Fn(), good: &dyn Fn() -> bool| {
        (0..60).any(|i| {
            std::thread::sleep(std::time::Duration::from_millis(i.min(8)));
            ready();
            let (behind, flags) = above(game, cover);
            put(cover, behind, flags);
            good()
        })
    };
    // Another window over the game: it is over the cover too, which is no longer always on top.
    let below = || {
        put(other, HWND_BOTTOM, 0);
        put(game, other, 0);
        put(cover, HWND_TOPMOST, 0);
    };
    assert!(settle(&below, &|| over(game) == cover && higher(other, cover) && !topmost(cover)), "behind another window; {}", order());
    // Right already: nothing moves.
    assert!(settle(&|| (), &|| above(game, cover).1 == SWP_NOZORDER && higher(other, cover)), "left where it was; {}", order());
    // The game raised over both.
    assert!(settle(&|| { put(game, HWND_TOP, 0); }, &|| over(game) == cover && !topmost(cover)), "the game raised; {}", order());
    // The game first of all but the always-on-top windows, the cover one of those.
    let first = || {
        put(game, HWND_TOPMOST, 0);
        put(game, HWND_NOTOPMOST, 0);
        put(cover, HWND_TOPMOST, 0);
    };
    assert!(settle(&first, &|| over(game) == cover && !topmost(cover)), "the game first of the others; {}", order());
    // A game that is always on top itself. Windows does not always let a program in the background
    // be that: then the two are still together, the cover first.
    assert!(settle(&|| { put(game, HWND_TOPMOST, 0); }, &|| over(game) == cover && topmost(cover) == topmost(game)), "a game always on top; {}", order());
    for w in [cover, other, game] {
        unsafe { DestroyWindow(w) };
    }
}
#[cfg(test)]
#[test]
#[ignore = "isolated disk and menu test"]
fn menu_roundtrip() {
    let dir = std::env::current_dir()
        .unwrap()
        .join("target")
        .join(format!("prefs-{}", std::process::id()));
    std::fs::create_dir_all(&dir).unwrap();
    crate::SELF_PATH.set(dir.join("test.dll")).unwrap();
    let ini = settings::file().unwrap();
    std::fs::write(
        ini.with_file_name("protagonist-swap.ini"),
        "mod = on\nnpc_clothing = off\njason = cal\nlucia = mandy\nswap_places = on\n",
    )
    .unwrap();
    settings::reload();
    assert!(!settings::npc());
    assert_eq!(
        items(),
        [Item::Npc, Item::Group(0), Item::Group(1), Item::Group(2), Item::Group(3), Item::Key, Item::Status, Item::Report]
    );
    change(Item::Npc);
    let clean = std::fs::read_to_string(&ini).unwrap();
    assert!(!["jason", "lucia", "swap_places", "cal"]
        .iter()
        .any(|s| clean.contains(s)));
    assert_eq!(settings::rules(), settings::ALL_RULES);
    change(Item::Group(0));
    assert!(items().contains(&Item::Rule(7)));
    assert!(!items().contains(&Item::Rule(8)));
    assert!(layout().2 <= MOST_HEIGHT);
    // Women: knee-length shorts, then tank tops (short sleeves come with them).
    change(Item::Rule(4));
    change(Item::Rule(1));
    change(Item::Group(1));
    assert_eq!(items()[ROW.load(Relaxed)], Item::Group(1));
    assert!(items().contains(&Item::Rule(12)));
    // Men: underwear allowed (shorts and knee-length come with it), then shorts blocked again
    // (underwear goes with it).
    change(Item::Rule(14));
    change(Item::Rule(13));
    let w = settings::LEVELS[0];
    let m = settings::LEVELS[1];
    let expected = settings::ALL_RULES & !(w[0] | w[1] | w[4] | m[4]);
    assert_eq!(settings::rules(), expected);
    change(Item::Group(3));
    assert!(items().contains(&Item::Media(6)) && !items().contains(&Item::Media(0)));
    change(Item::Media(6));
    assert!(std::fs::read_to_string(&ini).unwrap().contains("mute_profanity = off"));
    change(Item::Media(6));
    assert!(std::fs::read_to_string(&ini).unwrap().contains("mute_profanity = on"));
    let saved = std::fs::read(&ini).unwrap();
    change(Item::Npc);
    assert_eq!(settings::rules(), 0);
    settings::reload();
    assert!(!settings::npc());
    std::fs::write(&ini, &saved).unwrap();
    settings::reload();
    assert!(!settings::npc());
    settings::reload_at(std::time::Instant::now() + std::time::Duration::from_secs(2));
    assert_eq!(settings::rules(), expected);
    assert_eq!(item_text(Item::Rule(0)).1, "Allowed");
    assert_eq!(item_text(Item::Rule(2)).1, "Blocked");
    assert_eq!(item_text(Item::Rule(12)).1, "Allowed");
    assert_eq!(item_text(Item::Rule(13)).1, "Blocked");
}
