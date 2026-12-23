//! Every media switch against every clothing setting the menu can make: each switch hides
//! its own and nothing else, switches add up, a stricter setting never shows more, and
//! every catalogued entry is hidden by some setting.

use crate::settings::{self, LEVELS};
use std::collections::BTreeSet;

/// Every setting the menu can make: any choice of levels, as the menu completes it.
fn all_settings() -> Vec<usize> {
    let set: BTreeSet<usize> = (0..1usize << 16)
        .map(|b| {
            let mut m = 0;
            for k in 0..8 {
                if b >> k & 1 != 0 {
                    m |= LEVELS[0][k];
                }
                if b >> (8 + k) & 1 != 0 {
                    m |= LEVELS[1][k];
                }
            }
            settings::normalized(m)
        })
        .collect();
    set.into_iter().collect()
}

/// Whether a setting blocks one of the levels an entry shows.
fn shows_blocked(info: u64, rules: usize) -> bool {
    (0..2).any(|sex| (0..8).any(|k| info >> (8 + 8 * sex) & 1 << k != 0 && rules & LEVELS[sex][k] != 0))
}

const PICTURE_SWITCHES: [usize; 5] =
    [settings::MEDIA_SCENES, settings::MEDIA_HUGS, settings::MEDIA_KISSES, settings::MEDIA_SEX_SCENES, settings::MEDIA_SEX_HINTS];
const OTHERS: usize = settings::MEDIA_LOADING
    | settings::MEDIA_PROFANITY
    | settings::MEDIA_MILD
    | settings::MEDIA_SLURS
    | settings::MEDIA_SEX_TALK
    | settings::MEDIA_SEX_SOUNDS
    | settings::SUB_PROFANITY
    | settings::SUB_MILD
    | settings::SUB_SLURS
    | settings::SUB_SEX_TALK;

#[test]
fn every_setting_the_menu_makes() {
    let all = all_settings();
    // Per body: the first blocked top level (4 or none) by the first blocked bottom level
    // (3 or none) with nudity, but not both none (19); nudity alone (1); nothing (1).
    assert_eq!(all.len(), 21 * 21);
    assert!(all.contains(&0) && all.contains(&settings::ALL_RULES));
}

#[test]
fn videos_pictures_and_scenes_hide_only_their_own() {
    let all = all_settings();
    for (name, infos) in [
        ("videos", crate::video::all_infos()),
        ("pictures", crate::pictures::all_infos()),
        ("scenes", crate::scenes::infos()),
        ("scenes by sound", crate::speech::scene_infos()),
    ] {
        assert!(!infos.is_empty(), "{name}: no table");
        // The words on a picture have their own test below.
        let kinds: BTreeSet<u64> = infos.iter().map(|i| if name == "pictures" { i & !0xf0 } else { *i }).filter(|&i| i != 0).collect();
        let mut never = 0;
        for &info in &kinds {
            let cats = info & 0xff;
            for &rules in &all {
                let hides = |media| crate::speech::hides(info, media, rules);
                // Switched off, or only switches of other things: nothing is hidden.
                assert!(!hides(0) && !hides(OTHERS), "{name} {info:x} {rules:x}");
                let alone = [
                    shows_blocked(info, rules),
                    cats & 1 != 0,
                    cats & 2 != 0,
                    cats & 4 != 0,
                    cats & 8 != 0,
                ];
                for (s, &m) in PICTURE_SWITCHES.iter().enumerate() {
                    assert_eq!(hides(m), alone[s], "{name} {info:x} {rules:x} switch {m}");
                }
                // Together: what any of them hides, no more.
                for set in 0..32usize {
                    let media = (0..5).filter(|s| set >> s & 1 != 0).fold(0, |m, s| m | PICTURE_SWITCHES[s]);
                    let want = (0..5).any(|s| set >> s & 1 != 0 && alone[s]);
                    assert_eq!(hides(media), want, "{name} {info:x} {rules:x} media {media:x}");
                    assert_eq!(hides(media | OTHERS), want);
                }
            }
            // Something can hide it: else it was catalogued for nothing.
            never += usize::from(!crate::speech::hides(info, 0xf | settings::MEDIA_SEX_HINTS, settings::ALL_RULES));
        }
        assert_eq!(never, 0, "{name}: entries no setting hides");
        // A stricter setting never shows more.
        for (a, &ra) in all.iter().enumerate() {
            for &rb in &all[a + 1..] {
                if ra & rb == ra {
                    assert!(kinds.iter().all(|&i| !shows_blocked(i, ra) || shows_blocked(i, rb)));
                }
            }
        }
    }
}

/// Words on a print follow the switches for words on screen, whatever else the picture shows.
#[test]
fn words_on_pictures_follow_the_screen_text_switches() {
    let infos: BTreeSet<u64> = crate::pictures::all_infos().into_iter().filter(|i| i & 0xf0 != 0).collect();
    let switches = [settings::SUB_PROFANITY, settings::SUB_SLURS, settings::SUB_MILD, settings::SUB_SEX_TALK];
    for (b, &m) in switches.iter().enumerate() {
        println!("word switch {b}: {} kinds of picture", infos.iter().filter(|&&i| i >> (4 + b) & 1 != 0).count());
        for &i in &infos {
            assert_eq!(crate::pictures::hides(i as u32, m, settings::ALL_RULES), i >> (4 + b) & 1 != 0, "{i:x}");
            // Never by the speech switches, nor by the picture switches for a picture of words only.
            assert!(!crate::pictures::hides(i as u32, m >> settings::SUBTITLE_SHIFT, settings::ALL_RULES));
        }
    }
    let every = PICTURE_SWITCHES.iter().fold(0, |a, b| a | b);
    let only: Vec<_> = infos.iter().filter(|&&i| i & !0xf0 == 0).collect();
    assert!(!only.is_empty() && only.iter().all(|&&i| !crate::pictures::hides(i as u32, every, settings::ALL_RULES)));
}

#[test]
fn loading_screens_follow_their_switch_and_the_levels() {
    let all = all_settings();
    let levels: BTreeSet<u32> = crate::loading::all_levels().into_iter().collect();
    assert!(!levels.is_empty());
    for &lv in &levels {
        assert!(crate::loading::hides(lv, settings::MEDIA_LOADING, settings::ALL_RULES), "{lv:x}");
        for &rules in &all {
            let want = shows_blocked(u64::from(lv), rules);
            assert!(!crate::loading::hides(lv, settings::MEDIA_HUGS | settings::MEDIA_SCENES | OTHERS & !settings::MEDIA_LOADING, rules));
            assert_eq!(crate::loading::hides(lv, settings::MEDIA_LOADING, rules), want, "{lv:x} {rules:x}");
        }
    }
}

#[test]
fn each_sound_switch_mutes_its_own() {
    let switches = [
        (settings::MEDIA_PROFANITY, 1u32),
        (settings::MEDIA_SLURS, 2),
        (settings::MEDIA_MILD, 4),
        (settings::MEDIA_SEX_TALK, 8),
        (settings::MEDIA_SEX_SOUNDS, 16),
    ];
    let bits = crate::speech::mute_bits();
    assert!(!bits.is_empty());
    for (m, b) in switches {
        assert_eq!(crate::speech::mutes(m), b);
        // The subtitle switches and the picture switches mute nothing.
        assert_eq!(crate::speech::mutes(m << settings::SUBTITLE_SHIFT), 0);
        let n = bits.iter().filter(|&&x| x & b != 0).count();
        println!("sound switch {m}: {n} lines");
        assert!(n > 0, "switch {m} mutes no line");
    }
    assert_eq!(crate::speech::mutes(0x1f), 0);
    // Every line is muted by some switch.
    assert!(bits.iter().all(|&x| x & 31 != 0));
}

#[test]
fn each_subtitle_switch_stars_its_own_words() {
    let switches = [
        (settings::SUB_PROFANITY, 1u8),
        (settings::SUB_SLURS, 2),
        (settings::SUB_MILD, 4),
        (settings::SUB_SEX_TALK, 8),
    ];
    for (m, b) in switches {
        assert_eq!(crate::media::subtitle_bits(m), b);
        assert_eq!(crate::media::subtitle_bits(m >> settings::SUBTITLE_SHIFT), 0);
    }
    // Each listed word, alone in a line: starred by its own switches, kept by the others.
    let (mut own, mut kept, mut other) = (0, Vec::new(), Vec::new());
    for &(w, bits) in crate::words::WORDS {
        if w.contains(' ') || bits & 15 == 0 {
            continue;
        }
        let line = format!("you {w} there.");
        let run = |b: u8| {
            let mut t = line.clone().into_bytes();
            crate::media::censor(&mut t, b) > 0
        };
        if run(bits & 15) {
            own += 1;
        } else {
            kept.push(w);
        }
        // "god-damn" under the mild words' switch: its own "damn" is starred.
        let parts = w.split('-').filter(|p| *p != w).fold(0u8, |b, p| {
            b | crate::words::WORDS.binary_search_by(|(x, _)| (*x).cmp(p)).map_or(0, |i| crate::words::WORDS[i].1)
        });
        if run(15 & !bits & !parts) {
            other.push(w);
        }
    }
    println!("starred by their own switch: {own}; kept: {} {:?}; by another: {} {:?}", kept.len(), &kept[..kept.len().min(20)], other.len(), &other[..other.len().min(20)]);
    assert!(other.is_empty(), "words starred by a switch that is not theirs: {other:?}");
}

/// What each media check costs per call (run with --ignored --nocapture).
#[test]
#[ignore]
fn media_time() {
    use std::time::Instant;
    let line = "Well you know what, I don't care about any of that, just get in the damn car and let's go before they find us here.";
    let n = 20_000;
    let t = Instant::now();
    for _ in 0..n {
        let mut b = line.as_bytes().to_vec();
        std::hint::black_box(crate::media::censor(&mut b, 15));
    }
    println!("caption check: {:.2} us", t.elapsed().as_secs_f64() * 1e6 / f64::from(n));
    let keys: Vec<u64> = (0..n).map(|i| u64::from(i as u32).wrapping_mul(0x9e37_79b9_7f4a_7c15)).collect();
    let t = Instant::now();
    for &k in &keys {
        std::hint::black_box(crate::pictures::find(k & 0xff_ffff_ffff_ffff));
        std::hint::black_box(crate::speech::find(k));
        std::hint::black_box(crate::speech::scene_find(k));
        std::hint::black_box(crate::video::info_at(k as u32, 100));
    }
    println!("picture + line + scene + video lookups: {:.3} us", t.elapsed().as_secs_f64() * 1e6 / f64::from(n));
    let all = all_settings();
    let t = Instant::now();
    let mut h = 0;
    for &r in &all {
        for i in crate::pictures::all_infos() {
            h += usize::from(crate::speech::hides(i, 0xf, r));
        }
    }
    println!("hide decision: {:.4} us ({h})", t.elapsed().as_secs_f64() * 1e6 / (all.len() * 6600) as f64);
}

/// The same art in several files (near and far copies, colour variants, posters again on a sheet)
/// is hidden together or not at all. Each line of the fixture is one piece of art: one chunk key
/// per file it is in.
#[test]
fn the_same_art_has_the_same_tags_in_every_file() {
    let groups = include_str!("../fixtures/same_art.txt");
    let mut files = 0;
    for line in groups.lines() {
        let infos: BTreeSet<Option<u32>> = line
            .split(' ')
            .map(|k| crate::pictures::find(u64::from_str_radix(k, 16).unwrap()).map(|i| i & 0xff_ffff))
            .collect();
        assert_eq!(infos.len(), 1, "{line}: {infos:x?}");
        assert!(infos.iter().all(Option::is_some), "{line}");
        files += line.split(' ').count();
    }
    assert!(files > 1000, "{files}");
}
