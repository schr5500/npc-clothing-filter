//! Saved clothing preferences. Unknown keys, including old swaps, are ignored.
use std::{
    io::ErrorKind::NotFound,
    path::{Path, PathBuf},
    sync::{
        atomic::{AtomicBool, AtomicUsize, Ordering::Relaxed},
        Mutex,
    },
    time::{Duration, Instant},
};
/// Alpha 2.2: the key that opens and closes the menu (`menu_key` in the file: F1 to F12, or a
/// Windows virtual-key code like 0x77). F1 unless the file says otherwise: it is the one key no
/// runner uses (VODKA keeps F5 to F8, VIctory F2 to F12).
const DEFAULT_KEY: u16 = 0x70;
static MENU_KEY: std::sync::atomic::AtomicU16 = std::sync::atomic::AtomicU16::new(DEFAULT_KEY);
/// 2: the menu moved from F5 to F1. A file from before keeps its own key unless it is F5.
const UI_VERSION: u32 = 2;

pub fn menu_key() -> u16 {
    MENU_KEY.load(Relaxed)
}

/// Named keys besides F1-F12, A-Z, 0-9 and Numpad0-9.
const KEY_NAMES: [(u16, &str); 13] = [
    (0x2D, "Insert"),
    (0x2E, "Delete"),
    (0x24, "Home"),
    (0x23, "End"),
    (0x21, "PageUp"),
    (0x22, "PageDown"),
    (0x13, "Pause"),
    (0x91, "ScrollLock"),
    (0x09, "Tab"),
    (0x08, "Backspace"),
    (0xC0, "Tilde"),
    (0x6A, "NumpadMultiply"),
    (0x6D, "NumpadMinus"),
];

/// A key's name for the menu and the file: "F8", "Insert", "M", "Numpad5", or the code as "0x77".
pub fn key_name(k: u16) -> String {
    match k {
        0x70..=0x7B => format!("F{}", k - 0x6F),
        0x41..=0x5A | 0x30..=0x39 => (k as u8 as char).to_string(),
        0x60..=0x69 => format!("Numpad{}", k - 0x60),
        _ => KEY_NAMES
            .iter()
            .find(|n| n.0 == k)
            .map_or_else(|| format!("{k:#04x}"), |n| n.1.to_string()),
    }
}

pub fn menu_key_name() -> String {
    key_name(menu_key())
}

/// Whether a key may open the menu: not the keys the menu itself uses (arrows, Enter, Escape),
/// not mouse buttons, Shift, Ctrl, Alt or the Windows keys.
pub fn key_allowed(k: u16) -> bool {
    (0x08..=0xFE).contains(&k)
        && !matches!(k, 0x0D | 0x1B | 0x25..=0x28 | 0x10..=0x12 | 0xA0..=0xA5 | 0x5B | 0x5C)
}

fn parse_menu_key(v: &str) -> Option<u16> {
    let v = v.trim();
    let k = if let Some(hex) = v.strip_prefix("0x").or_else(|| v.strip_prefix("0X")) {
        u16::from_str_radix(hex, 16).ok()?
    } else {
        (0x08..=0xFEu16).find(|k| key_name(*k).eq_ignore_ascii_case(v))?
    };
    key_allowed(k).then_some(k)
}

static STORY: AtomicBool = AtomicBool::new(true);
/// Stage 2: scenes, pictures, speech and subtitles, as bits (one `key = on|off` line each in the
/// file). Subtitles follow the speech choices.
pub const MEDIA_SCENES: usize = 1;
pub const MEDIA_HUGS: usize = 2;
pub const MEDIA_KISSES: usize = 4;
pub const MEDIA_SEX_SCENES: usize = 8;
pub const MEDIA_LOADING: usize = 16;
pub const MEDIA_PROFANITY: usize = 32;
pub const MEDIA_MILD: usize = 64;
pub const MEDIA_SLURS: usize = 128;
pub const MEDIA_SEX_TALK: usize = 256;
pub const MEDIA_SEX_SOUNDS: usize = 512;
/// Pictures that hint at sex without showing it: a suggestive slogan, pose or caption, strip-club ads, foot-fetish photos, innuendo emoji.
pub const MEDIA_SEX_HINTS: usize = 1 << 14;
/// Subtitles: each word kind's `****` switch is its speech bit shifted by this.
pub const SUBTITLE_SHIFT: u32 = 5;
pub const SUB_PROFANITY: usize = MEDIA_PROFANITY << SUBTITLE_SHIFT;
pub const SUB_MILD: usize = MEDIA_MILD << SUBTITLE_SHIFT;
pub const SUB_SLURS: usize = MEDIA_SLURS << SUBTITLE_SHIFT;
pub const SUB_SEX_TALK: usize = MEDIA_SEX_TALK << SUBTITLE_SHIFT;
const MEDIA_KEYS: [(&str, usize); 15] = [
    ("scene_pictures", MEDIA_SCENES),
    ("scene_hugs", MEDIA_HUGS),
    ("scene_kisses", MEDIA_KISSES),
    ("scene_sexual", MEDIA_SEX_SCENES),
    ("scene_sexual_hints", MEDIA_SEX_HINTS),
    ("loading_screens", MEDIA_LOADING),
    ("mute_profanity", MEDIA_PROFANITY),
    ("mute_mild", MEDIA_MILD),
    ("mute_slurs", MEDIA_SLURS),
    ("mute_sexual_talk", MEDIA_SEX_TALK),
    ("mute_sexual_sounds", MEDIA_SEX_SOUNDS),
    ("subtitles_profanity", SUB_PROFANITY),
    ("subtitles_mild", SUB_MILD),
    ("subtitles_slurs", SUB_SLURS),
    ("subtitles_sexual_talk", SUB_SEX_TALK),
];
/// All but hugs and mild language; subtitles follow speech.
static MEDIA: AtomicUsize = AtomicUsize::new(0x3bd | MEDIA_SEX_HINTS | SUB_PROFANITY | SUB_SLURS | SUB_SEX_TALK);
/// A word kind (its speech bit): 0 off, 1 muted, 2 subtitles, 3 both.
pub fn word_mode(bit: usize) -> u8 {
    let m = media_raw();
    u8::from(m & bit != 0) | u8::from(m & bit << SUBTITLE_SHIFT != 0) << 1
}
/// Off -> Mute -> Subtitles -> Both -> Off.
pub fn cycle_word(bit: usize) {
    let mut disk = FILE.lock().unwrap_or_else(|e| e.into_inner());
    let next = (word_mode(bit) + 1) % 4;
    let both = bit | bit << SUBTITLE_SHIFT;
    let new = (if next & 1 != 0 { bit } else { 0 }) | (if next & 2 != 0 { bit << SUBTITLE_SHIFT } else { 0 });
    MEDIA.store(MEDIA.load(Relaxed) & !both | new, Relaxed);
    save(&mut disk);
}
pub fn media() -> usize {
    if restore() {
        0
    } else {
        MEDIA.load(Relaxed)
    }
}
pub fn media_raw() -> usize {
    MEDIA.load(Relaxed)
}
/// A new key for the menu, saved at once. Refused (false) for a key that may not open it.
pub fn set_menu_key(k: u16) -> bool {
    if !key_allowed(k) {
        return false;
    }
    let mut disk = FILE.lock().unwrap_or_else(|e| e.into_inner());
    MENU_KEY.store(k, Relaxed);
    save(&mut disk);
    true
}
pub fn toggle_media(bit: usize) {
    let mut disk = FILE.lock().unwrap_or_else(|e| e.into_inner());
    MEDIA.fetch_xor(bit, Relaxed);
    save(&mut disk);
}
pub fn story() -> bool {
    STORY.load(Relaxed)
}
pub const ALL_RULES: usize = 0x7f_ffff;
/// Women: short sleeves allowed, everything from tank tops and knee-length shorts up blocked.
/// Men: everything but nudity allowed.
pub const BASE_RULES: usize = 0x30_70ef;
/// The garment levels each body is asked about, as saved bits (region bits of the outfit check;
/// bits 20-22 are the underwear levels). The top chain is 0..4, the bottom chain 4..7, then
/// nudity. Allowing a level allows the lighter ones of its chain; blocking one blocks the more
/// revealing ones and nudity.
pub const LEVELS: [[usize; 8]; 2] = [
    [
        1 << 4,
        1 | 1 << 13 | 1 << 14,
        1 << 1,
        1 << 20,
        1 << 2,
        1 << 3,
        1 << 5 | 1 << 21,
        1 << 6 | 1 << 7,
    ],
    [
        1 << 15,
        1 << 8 | 1 << 17 | 1 << 19,
        1 << 18,
        1 << 16,
        1 << 9,
        1 << 10,
        1 << 11 | 1 << 22,
        1 << 12,
    ],
];
const CHAINS: [std::ops::Range<usize>; 3] = [0..4, 4..7, 7..8];
fn chain_of(k: usize) -> std::ops::Range<usize> {
    CHAINS.iter().find(|c| c.contains(&k)).cloned().unwrap_or(7..8)
}
/// A mask in level form: in each chain, the first level with any bit blocked and all after it
/// blocked whole, those before allowed; nudity blocked when anything is.
pub fn normalized(mask: usize) -> usize {
    let mut out = 0;
    for levels in LEVELS {
        let mut any = false;
        for c in &CHAINS[..2] {
            if let Some(first) = c.clone().find(|&k| mask & levels[k] != 0) {
                any = true;
                for k in first..c.end {
                    out |= levels[k];
                }
            }
        }
        if any || mask & levels[7] != 0 {
            out |= levels[7];
        }
    }
    out
}
/// One level of a body (0 women, 1 men), switched as described at [`LEVELS`].
pub fn toggle_level(sex: usize, k: usize) {
    let mut disk = FILE.lock().unwrap_or_else(|e| e.into_inner());
    if !npc() || sex > 1 || k > 7 {
        return;
    }
    let levels = LEVELS[sex];
    let c = chain_of(k);
    let mut mask = rules();
    if mask & levels[k] != 0 {
        let allow = if k == 7 { 0..8 } else { c.start..k + 1 };
        for j in allow {
            mask &= !levels[j];
        }
    } else {
        for j in k..c.end {
            mask |= levels[j];
        }
        mask |= levels[7];
    }
    if mask != 0 {
        BLOCK.store(mask, Relaxed);
        KEPT.store(mask, Relaxed);
        save(&mut disk);
    }
}
static BLOCK: AtomicUsize = AtomicUsize::new(BASE_RULES);
/// The categories last chosen. Kept (and saved) while the filter is off, so
/// turning it on again restores them instead of blocking everything.
static KEPT: AtomicUsize = AtomicUsize::new(ALL_RULES);
#[cfg(test)]
thread_local! {static TEST_RULES:std::cell::Cell<Option<usize>>=const{std::cell::Cell::new(None)};}
#[cfg(test)]
pub(crate) fn test_rules(m: Option<usize>) {
    TEST_RULES.with(|r| r.set(m));
}
pub fn rules() -> usize {
    #[cfg(test)]
    if let Some(m) = TEST_RULES.with(|r| r.get()) {
        return m;
    }
    BLOCK.load(Relaxed)
}
pub fn npc() -> bool {
    rules() != 0
}
pub fn toggle_npc() {
    let mut disk = FILE.lock().unwrap_or_else(|e| e.into_inner());
    if npc() {
        KEPT.store(rules(), Relaxed);
        BLOCK.store(0, Relaxed);
    } else {
        BLOCK.store(restored(KEPT.load(Relaxed)), Relaxed);
    }
    save(&mut disk);
}
fn read_rules(text: &str) -> usize {
    let mut legacy = true;
    let mut current = false;
    let mut levels = false;
    let mut enabled = false;
    let mut mask = ALL_RULES;
    for line in text.lines() {
        if let Some((k, v)) = line.split(';').next().unwrap_or("").split_once('=') {
            let v = v.trim();
            match k.trim().to_ascii_lowercase().as_str() {
                "npc_clothing" => enabled = v.eq_ignore_ascii_case("on") || v == "1",
                "coverage_version" => {
                    legacy = v != "2";
                    current = v == "3" || v == "4";
                    levels = v == "4";
                }
                "blocked_categories" => {
                    mask = usize::from_str_radix(v, 16).unwrap_or(ALL_RULES) & ALL_RULES
                }
                _ => {}
            }
        }
    }
    if enabled {
        if levels {
            return mask;
        }
        if current {
            return normalized(mask);
        }
        if mask >= 0x7fff || legacy && mask == 0x1fff {
            return ALL_RULES;
        }
        let mask = mask & 0xfffff;
        let mut new = mask & (1 | 2 | 4 | 256 | 512 | 4096 | 8192 | 16384);
        if mask & 64 != 0 {
            new |= 128 | 64;
        }
        if mask & 32 != 0 {
            new |= 32 | 8;
        }
        if mask & 8 != 0 {
            new |= 8 | 2;
        }
        if mask & 16 != 0 {
            new |= 4 | 8;
        }
        if mask & 128 != 0 {
            new |= 4 | 2;
        }
        if mask & 0xc00 != 0 {
            new |= 1024 | 2048;
        }
        normalized(new)
    } else {
        0
    }
}
fn restored(kept: usize) -> usize {
    if kept & ALL_RULES == 0 {
        ALL_RULES
    } else {
        kept & ALL_RULES
    }
}
/// The categories saved in the file, on or off (current format only).
fn saved_categories(text: &str) -> Option<usize> {
    let mut current = false;
    let mut mask = None;
    for line in text.lines() {
        if let Some((k, v)) = line.split(';').next().unwrap_or("").split_once('=') {
            match k.trim().to_ascii_lowercase().as_str() {
                "coverage_version" => current = matches!(v.trim(), "3" | "4"),
                "blocked_categories" => {
                    mask = usize::from_str_radix(v.trim(), 16).ok().map(|m| m & ALL_RULES)
                }
                _ => {}
            }
        }
    }
    mask.filter(|m| current && *m != 0).map(normalized)
}
/// While off, the file keeps the last chosen categories; older builds read it as off.
fn rule_text(mask: usize, kept: usize) -> String {
    format!(
        "npc_clothing = {}\r\nblocked_categories = {:04x}\r\ncoverage_version = 4",
        if mask == 0 { "off" } else { "on" },
        if mask == 0 { kept & ALL_RULES } else { mask }
    )
}
#[test]
fn saved_preferences() {
    assert_eq!(
        read_rules("npc_clothing = on\nblocked_categories = 1fff"),
        ALL_RULES
    );
    assert_eq!(
        read_rules("npc_clothing = on\nblocked_categories = 10ec"),
        normalized(0x10ee)
    );
    assert_eq!(
        read_rules("npc_clothing = on\nblocked_categories = 50fe\ncoverage_version = 2"),
        normalized(0x50ee)
    );
    for mask in (0..=ALL_RULES).step_by(4099).chain([ALL_RULES, BASE_RULES]) {
        assert_eq!(read_rules(&rule_text(mask, 0x1234)), mask);
    }
    // Off keeps the chosen categories; turning on restores them.
    let off = rule_text(0, 0x50ee);
    assert_eq!(read_rules(&off), 0);
    assert_eq!(saved_categories(&off), Some(normalized(0x50ee)));
    assert_eq!(saved_categories(&rule_text(0x70ea, 0)), Some(normalized(0x70ea)));
    assert_eq!(saved_categories("npc_clothing = off\nblocked_categories = 1fff"), None);
    assert_eq!(restored(0), ALL_RULES);
    assert_eq!(restored(0x50ee), 0x50ee);
    assert_eq!(read_rules("npc_clothing = on"), ALL_RULES);
    assert_eq!(
        read_rules("npc_clothing = off\nblocked_categories = 1fff"),
        0
    );
}
#[test]
fn levels_form_a_ladder() {
    assert_eq!(normalized(ALL_RULES), ALL_RULES);
    assert_eq!(normalized(BASE_RULES), BASE_RULES);
    // The 1.7.3 mask 70ea: short sleeves and knee-length shorts allowed for women, shorts and
    // everything above them blocked; men only nudity.
    let m = read_rules("npc_clothing = on\nblocked_categories = 70ea\ncoverage_version = 3");
    let w = LEVELS[0];
    let allowed = |k: usize| m & w[k] == 0;
    assert!(allowed(0) && !allowed(1) && !allowed(2) && !allowed(3));
    assert!(allowed(4) && !allowed(5) && !allowed(6) && !allowed(7));
    assert!((0..7).all(|k| m & LEVELS[1][k] == 0) && m & LEVELS[1][7] != 0);
    for levels in LEVELS {
        let all = levels.iter().fold(0, |a, b| a | b);
        for (i, x) in levels.iter().enumerate() {
            for y in &levels[i + 1..] {
                assert_eq!(x & y, 0, "levels share no bit");
            }
        }
        assert_eq!(all & !ALL_RULES, 0);
    }
    assert_eq!(LEVELS[0].iter().chain(&LEVELS[1]).fold(0, |a, b| a | b), ALL_RULES);
}
static RESTORE: AtomicBool = AtomicBool::new(false);
pub fn restore() -> bool {
    RESTORE.load(Relaxed)
}
pub fn file() -> Option<PathBuf> {
    crate::SELF_PATH
        .get()
        .map(|p| p.with_file_name("content-filter.ini"))
}

/// All that the file holds.
#[derive(Clone, Copy, PartialEq, Debug)]
struct Values {
    rules: usize,
    kept: usize,
    media: usize,
    story: bool,
    restore: bool,
    key: u16,
}
impl Values {
    fn now() -> Self {
        Values { rules: rules(), kept: KEPT.load(Relaxed), media: media_raw(), story: story(), restore: restore(), key: menu_key() }
    }
    fn apply(self) {
        BLOCK.store(self.rules, Relaxed);
        KEPT.store(self.kept, Relaxed);
        MEDIA.store(self.media, Relaxed);
        STORY.store(self.story, Relaxed);
        RESTORE.store(self.restore, Relaxed);
        MENU_KEY.store(self.key, Relaxed);
    }
    fn text(self) -> String {
        let on = |b| if b { "on" } else { "off" };
        let media: String = MEDIA_KEYS.iter().map(|(k, b)| format!("{k} = {}\r\n", on(self.media & b != 0))).collect();
        format!(
            "; Content Filter | Pause toggles scene cover.\r\nmod = {}\r\n{}\r\nstory_outfits = {}\r\n{media}menu_key = {}\r\nui_version = {UI_VERSION}\r\n",
            on(!self.restore),
            rule_text(self.rules, self.kept),
            on(self.story),
            key_name(self.key)
        )
    }
    fn summary(self) -> String {
        format!(
            "settings: {} categories={:04x} story={} media={:x} key={}",
            if self.restore { "disabled" } else { "active" },
            self.rules,
            self.story,
            self.media,
            key_name(self.key)
        )
    }
}

/// The `key = value` pairs of a file, in lower case.
fn pairs(text: &str) -> impl Iterator<Item = (String, String)> + '_ {
    text.lines().filter_map(|line| {
        let (k, v) = line.split(';').next()?.split_once('=')?;
        Some((k.trim().to_ascii_lowercase(), v.trim().to_ascii_lowercase()))
    })
}
/// Whether all of the file is there: what decides the clothing, and `ui_version`, which is
/// written last. An empty file or one cut short is not.
fn whole(text: &str) -> bool {
    ["npc_clothing", "blocked_categories", "coverage_version", "ui_version"]
        .iter()
        .all(|key| pairs(text).any(|(k, v)| k == *key && !v.is_empty()))
}
/// Whether the file has every key this version writes.
fn complete(text: &str, v: Values) -> bool {
    pairs(&v.text()).all(|(key, _)| pairs(text).any(|(k, _)| k == key))
}
/// What a file says; a key it lacks stays as it is `now`.
fn parse(text: &str, now: Values) -> Values {
    let mut new = now;
    let mut ui_version = 0;
    let mut media_seen = false;
    new.rules = read_rules(text);
    if let Some(m) = Some(new.rules).filter(|m| *m != 0).or_else(|| saved_categories(text)) {
        new.kept = m;
    }
    for (k, v) in pairs(text) {
        let on = matches!(v.as_str(), "on" | "1");
        match k.as_str() {
            "story_outfits" => new.story = on,
            "mod" => new.restore = matches!(v.as_str(), "off" | "0"),
            "menu_key" => new.key = parse_menu_key(&v).unwrap_or(DEFAULT_KEY),
            "ui_version" => ui_version = v.parse().unwrap_or(0),
            k => {
                if let Some((_, bit)) = MEDIA_KEYS.iter().find(|(n, _)| *n == k) {
                    new.media = if on { new.media | bit } else { new.media & !bit };
                    media_seen = true;
                }
            }
        }
    }
    // Files from before the subtitle switches: subtitles followed speech.
    if media_seen && !text.contains("subtitles_") {
        let speech = new.media & (MEDIA_PROFANITY | MEDIA_MILD | MEDIA_SLURS | MEDIA_SEX_TALK);
        new.media |= speech << SUBTITLE_SHIFT;
    }
    if ui_version < UI_VERSION && new.key == 0x74 {
        new.key = DEFAULT_KEY;
    }
    new
}

/// An editor may empty a file before it writes it: a change counts once two reads this far
/// apart gave the same.
const STEADY: Duration = Duration::from_secs(1);

/// The file as it was last read or written.
struct Disk {
    /// None: there is no file.
    text: Option<String>,
    /// Since when it is so; None before the first read.
    since: Option<Instant>,
    /// Its values are in use, or it was written.
    taken: bool,
    /// Missing keys were added in this run.
    completed: bool,
    /// Empty, cut short or not readable: neither used nor written over.
    broken: bool,
    /// The last text whose values were in use. The same one again, after a moment in which the
    /// file could not be read, is nothing new: what the menu changed meanwhile stays, and is saved.
    known: Option<String>,
}
static FILE: Mutex<Disk> = Mutex::new(Disk::new());
static BROKEN: AtomicBool = AtomicBool::new(false);

/// None: no file. One that cannot be read counts as an empty one.
fn look(path: &Path) -> Option<String> {
    match std::fs::read_to_string(path) {
        Err(e) if e.kind() == NotFound => None,
        other => Some(other.unwrap_or_default()),
    }
}

impl Disk {
    const fn new() -> Self {
        Disk { text: None, since: None, taken: false, completed: false, broken: false, known: None }
    }
    /// The values to use from now on, if the file gives any.
    fn read(&mut self, path: &Path, at: Instant, now: Values) -> Option<Values> {
        let text = look(path);
        let first = self.since.is_none();
        if first || text != self.text {
            (self.text, self.since, self.taken) = (text, Some(at), false);
        }
        let steady = self.since.is_some_and(|t| at.duration_since(t) >= STEADY);
        if !first && !steady {
            return None;
        }
        let Some(text) = self.text.as_deref() else {
            self.broken = false;
            if self.taken {
                return None;
            }
            // The settings of a version up to 1.7 are taken over.
            let old = look(&path.with_file_name("protagonist-swap.ini"))
                .filter(|t| first && pairs(t).any(|(k, _)| k == "npc_clothing"));
            let new = old.map_or(now, |t| parse(&t, now));
            self.write(path, new);
            self.taken = true;
            return Some(new);
        };
        self.broken = !whole(text);
        if self.broken {
            return None;
        }
        let again = !self.taken && self.known.as_deref() == Some(text);
        let new = if self.taken || again { now } else { parse(text, now) };
        let unsaved = again && parse(text, now) != now;
        self.taken = true;
        self.known = self.text.clone();
        if unsaved {
            self.write(path, new);
            return Some(new);
        }
        let Some(text) = self.text.as_deref() else { return Some(new) };
        if steady && !self.completed && !complete(text, new) {
            self.completed = true;
            self.write(path, new);
        }
        Some(new)
    }
    fn write(&mut self, path: &Path, v: Values) {
        if look(path).is_some_and(|t| !whole(&t)) {
            return;
        }
        let text = v.text();
        let tmp = path.with_extension("ini.new");
        match std::fs::write(&tmp, &text).and_then(|_| std::fs::rename(&tmp, path)) {
            Ok(()) => (self.known, self.text, self.taken) = (Some(text.clone()), Some(text), true),
            Err(err) => {
                let _ = std::fs::remove_file(&tmp);
                crate::log(&format!("Could not save the settings: {err}"));
            }
        }
    }
}

/// Called once a second.
pub fn reload() -> Option<String> {
    reload_at(Instant::now())
}
pub(crate) fn reload_at(at: Instant) -> Option<String> {
    let mut disk = FILE.lock().unwrap_or_else(|e| e.into_inner());
    let path = file()?;
    let before = Values::now();
    if let Some(new) = disk.read(&path, at, before) {
        new.apply();
    }
    if BROKEN.swap(disk.broken, Relaxed) != disk.broken && disk.broken {
        crate::log("settings: content-filter.ini is empty, cut short or not readable: it is neither used nor written over");
    }
    let after = Values::now();
    (after != before).then(|| after.summary())
}
fn save(disk: &mut Disk) {
    if let Some(path) = file() {
        disk.write(&path, Values::now());
    }
}
/// A line for the menu while the file cannot be used.
pub(crate) fn notice() -> Option<&'static str> {
    BROKEN
        .load(Relaxed)
        .then_some("Settings are not saved: content-filter.ini is empty, cut short or not readable. Delete it and a new one is written.")
}
#[cfg(test)]
mod file_tests {
    use super::*;

    const NOW: Values = Values {
        rules: BASE_RULES,
        kept: BASE_RULES,
        media: MEDIA_KISSES | MEDIA_MILD | SUB_SLURS,
        story: false,
        restore: false,
        key: 0x77,
    };
    /// A folder of its own with a settings file, and seconds to pass.
    struct Try {
        dir: PathBuf,
        ini: PathBuf,
        disk: Disk,
        start: Instant,
    }
    impl Try {
        fn new(name: &str) -> Self {
            let dir = std::env::temp_dir().join(format!("content-filter-{name}-{}", std::process::id()));
            std::fs::create_dir_all(&dir).unwrap();
            Try { ini: dir.join("content-filter.ini"), dir, disk: Disk::new(), start: Instant::now() }
        }
        fn put(&self, text: &str) {
            std::fs::write(&self.ini, text).unwrap();
        }
        fn held(&self) -> String {
            std::fs::read_to_string(&self.ini).unwrap()
        }
        fn read(&mut self, second: u64, now: Values) -> Option<Values> {
            self.disk.read(&self.ini, self.start + Duration::from_secs(second), now)
        }
    }
    impl Drop for Try {
        fn drop(&mut self) {
            let _ = std::fs::remove_dir_all(&self.dir);
        }
    }

    #[test]
    fn what_is_written_is_read_back() {
        for v in [NOW, Values { rules: 0, media: 0, story: true, restore: true, key: 0x2D, ..NOW }] {
            assert_eq!(parse(&v.text(), Values { rules: 1, kept: 1, media: 0x7fff, story: !v.story, restore: !v.restore, key: 0x41 }), v);
            assert!(whole(&v.text()) && complete(&v.text(), NOW));
        }
    }

    /// Every way to cut the file short, the empty one too: nothing is taken and nothing written.
    #[test]
    fn a_file_cut_short_is_neither_used_nor_written_over() {
        let full = NOW.text();
        let end = full.rfind("= 2").unwrap() + 2;
        let mut t = Try::new("cut");
        let other = Values { rules: ALL_RULES, media: 0, ..NOW };
        for (i, n) in (0..=end).step_by(7).chain([end]).enumerate() {
            let at = 10 * i as u64;
            t.put(&full[..n]);
            for s in 0..4 {
                assert_eq!(t.read(at + s, other), None, "cut at {n}");
            }
            assert!(t.disk.broken);
            // A choice made in the menu meanwhile.
            t.disk.write(&t.ini.clone(), other);
            assert_eq!(t.held(), full[..n]);
        }
        // Whole again: used at the second equal read.
        t.put(&full);
        assert_eq!(t.read(9000, other), None);
        assert_eq!(t.read(9001, other), Some(NOW));
        assert!(!t.disk.broken);
        // Not text at all.
        std::fs::write(&t.ini, [0xff, 0xfe, b'm', 0]).unwrap();
        assert_eq!((t.read(9002, NOW), t.read(9003, NOW)), (None, None));
        t.disk.write(&t.ini.clone(), NOW);
        assert_eq!(std::fs::read(&t.ini).unwrap(), [0xff, 0xfe, b'm', 0]);
        // Deleted: a new one from what is in use.
        std::fs::remove_file(&t.ini).unwrap();
        assert_eq!(t.read(9004, other), None);
        assert!(!t.ini.exists());
        assert_eq!(t.read(9005, other), Some(other));
        assert_eq!(t.held(), other.text());
    }

    /// The file is emptied and written by an editor while the mod looks.
    #[test]
    fn a_file_being_written_changes_nothing() {
        let mut t = Try::new("edit");
        t.put(&NOW.text());
        assert_eq!(t.read(0, Values { rules: 0, ..NOW }), Some(NOW));
        t.put("");
        assert_eq!(t.read(1, NOW), None);
        let edited = Values { rules: 0, restore: true, ..NOW };
        t.put(&edited.text());
        assert_eq!(t.read(2, NOW), None);
        assert_eq!(t.read(3, NOW), Some(edited));
        assert!(!t.disk.broken);
        // Taken once: what the menu changes later is not undone by the same text.
        let menu = Values { media: 0, ..edited };
        assert_eq!(t.read(4, menu), Some(menu));
    }

    /// Another program holds the file for one read, and a menu choice is made just then.
    #[test]
    fn a_choice_made_while_the_file_is_locked_stays() {
        use std::os::windows::fs::OpenOptionsExt;
        let mut t = Try::new("lock");
        t.put(&NOW.text());
        assert_eq!(t.read(0, NOW), Some(NOW));
        let held = std::fs::OpenOptions::new().read(true).share_mode(0).open(&t.ini).unwrap();
        assert_eq!(t.read(1, NOW), None);
        let menu = Values { media: NOW.media ^ 5, ..NOW };
        t.disk.write(&t.ini.clone(), menu);
        drop(held);
        assert_eq!(t.read(2, menu), None);
        assert_eq!(t.read(3, menu), Some(menu));
        assert_eq!(t.held(), menu.text());
        assert_eq!(t.read(4, menu), Some(menu));
    }

    #[test]
    fn a_missing_key_is_added_once() {
        let mut t = Try::new("key");
        let lacking = NOW.text().replace("scene_sexual_hints = off\r\n", "") + "own = note\r\n";
        t.put(&lacking);
        let on = Values { media: MEDIA_SEX_HINTS, ..NOW };
        let want = Values { media: NOW.media | MEDIA_SEX_HINTS, ..NOW };
        // Used at once, written only after a second equal read.
        assert_eq!(t.read(0, on), Some(want));
        assert_eq!(t.held(), lacking);
        assert_eq!(t.read(1, want), Some(want));
        assert_eq!(t.held(), want.text());
        // Lacking again in the same run: used, left as it is.
        t.put(&lacking);
        for s in 2..6 {
            t.read(s, want);
        }
        assert_eq!(t.held(), lacking);
        // A file with every key is never written, whatever else it holds.
        let mut t = Try::new("full");
        let own = format!("{}own = note\r\n", NOW.text());
        t.put(&own);
        for s in 0..4 {
            assert_eq!(t.read(s, NOW), Some(NOW));
        }
        assert_eq!(t.held(), own);
    }

    #[test]
    fn a_file_that_cannot_be_written_is_tried_once() {
        let mut t = Try::new("locked");
        let lacking = NOW.text().replace("scene_sexual_hints = off\r\n", "");
        t.put(&lacking);
        // The new file cannot be made while a folder has its name.
        let tmp = t.ini.with_extension("ini.new");
        std::fs::create_dir(&tmp).unwrap();
        assert_eq!((t.read(0, NOW), t.read(1, NOW)), (Some(NOW), Some(NOW)));
        assert!(t.disk.completed);
        std::fs::remove_dir(&tmp).unwrap();
        assert_eq!(t.read(2, NOW), Some(NOW));
        assert_eq!(t.held(), lacking);
    }

    #[test]
    fn settings_of_the_old_name_are_taken_over() {
        let mut t = Try::new("old");
        let old = t.ini.with_file_name("protagonist-swap.ini");
        let text = "mod = on\r\nnpc_clothing = on\r\nblocked_categories = 70ea\r\ncoverage_version = 3\r\nmenu_key = F5\r\nui_version = 1\r\n";
        std::fs::write(&old, text).unwrap();
        let rules = normalized(0x70ea);
        let want = Values { rules, kept: rules, key: DEFAULT_KEY, ..NOW };
        assert_eq!(t.read(0, NOW), Some(want));
        assert_eq!(t.held(), want.text());
        // Deleted during the run: the old file does not come back.
        std::fs::remove_file(&t.ini).unwrap();
        assert_eq!((t.read(1, NOW), t.read(2, NOW)), (None, Some(NOW)));
        assert_eq!(std::fs::read_to_string(&old).unwrap(), text);
        // Nothing to take over: what is in use.
        let mut t = Try::new("none");
        std::fs::write(t.ini.with_file_name("protagonist-swap.ini"), "").unwrap();
        assert_eq!(t.read(0, NOW), Some(NOW));
        assert_eq!(t.held(), NOW.text());
    }
}
#[cfg(test)]
#[test]
fn word_kinds_cycle_mute_subtitles_both() {
    let before = MEDIA.load(Relaxed);
    MEDIA.store(0, Relaxed);
    let modes: Vec<u8> = (0..5)
        .map(|_| {
            let m = word_mode(MEDIA_MILD);
            cycle_word(MEDIA_MILD);
            m
        })
        .collect();
    assert_eq!(modes, [0, 1, 2, 3, 0]);
    assert_eq!(MEDIA.load(Relaxed), MEDIA_MILD); // five steps from Off: Mute
    cycle_word(MEDIA_MILD); // Subtitles only
    assert_eq!(MEDIA.load(Relaxed), SUB_MILD);
    MEDIA.store(before, Relaxed);
}
