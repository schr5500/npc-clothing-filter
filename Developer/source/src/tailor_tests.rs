#[cfg(test)]
mod game_code {
    use super::*;
    #[test]
    #[ignore = "requires local game"]
    fn iterator_sites() {
        let b = std::fs::read("../../../../game/game_scarlett_master.exe").unwrap();
        let p = word(&b, 60) as usize;
        let s = p + 24 + (word(&b, p + 20) & 65535) as usize;
        for (addr, bytes) in [
            (ENTER, BEGIN_BYTES),
            (
                super::super::super::REQUEST,
                super::super::super::REQUEST_CODE.as_slice(),
            ),
            // The call for a frame.
            (super::super::super::FRAME_SITE, &[0xe8, 0x43, 0xfd, 0xff, 0xff]),
            (RESOLVE, PROLOGUE.as_slice()),
            (rules::KIND_OF, &rules::KIND_OF_CODE),
            (finish::CHECK, &finish::CHECK_CODE),
            (finish::WAYS, &finish::WAYS_CODE),
            // The check that follows: it takes the kind from that routine, else the category.
            (0x2791d1e, &[0xe8, 0x6d, 0x77, 0x6b, 1]),
            (0x2791d2d, &[0x8b, 0x85, 0xc8, 0x5f, 0, 0, 0x85, 0xc9, 0x41, 0x0f, 0x44, 0xcf]),
            (0x27757fe, &[0xe8, 0x1d, 0x10, 0, 0]),
            (0x277571b, &[0x4c, 0x8d, 0xac, 0x24, 0, 1, 0, 0]),
            (0x27769f9, &[0xe8, 0xc2, 0xfb, 0xff, 0xff]),
            (LEAVE, END_BYTES),
            (super::super::RETURN, super::super::RETURN_BYTES),
            (ENTER - 4, &[0x4d, 0x8b, 0x7f, 0x40]),
            (0x2776984, &[0x89, 0x6f, 0x30, 0x44, 0x89, 0x6f, 0x34]),
            (LEAVE - 6, &[0x75, 0xa1, 0xeb, 2, 0x31, 0xf6]),
        ]
        .into_iter()
        .chain(stock::CODE)
        .chain([stock::RECORD_CODE])
        {
            let i = addr - word(&b, s + 12) as usize + word(&b, s + 20) as usize;
            assert_eq!(&b[i..i + bytes.len()], bytes);
        }
    }
}

#[cfg(test)]
mod commit_tests {
    use super::*;
    thread_local! { static LOADED_ONLY: Cell<Option<fn(u32) -> bool>> = const { Cell::new(None) }; }
    unsafe extern "C" fn resolver(
        ptr: *mut Context,
        _: u32,
        item: u32,
        lib: u32,
        set: u32,
        _flag: u8,
        _: u64,
    ) -> u8 {
        if LOADED_ONLY.get().is_some_and(|f| !f(item)) {
            return 0;
        }
        let c = unsafe { &mut *ptr };
        let i = c.items.len as usize;
        let row = unsafe { &mut *(c.items.ptr as *mut Item).add(i) };
        let node = unsafe { &mut *(c.tree.ptr as *mut Node).add(c.tree.len as usize) };
        row[..4].copy_from_slice(&item.to_le_bytes());
        row[4..8].copy_from_slice(&lib.to_le_bytes());
        row[8..12].copy_from_slice(&lib.to_le_bytes());
        row[12..16].copy_from_slice(&rules::kind(item, COMMON).to_le_bytes());
        row[16..20].copy_from_slice(&set.to_le_bytes());
        node[0] = 4;
        node[3] = i as u8;
        node[4..].copy_from_slice(&item.to_le_bytes());
        c.items.len += 1;
        c.tree.len += 1;
        1
    }
    fn women(f: impl Fn(&catalog::Garment) -> bool) -> catalog::Garment {
        include_bytes!("garments.bin")
            .chunks_exact(32)
            .filter_map(|r| catalog::garment(word(r, 0)))
            .find(|g| g.measured_for(1) && part((g.item, COMMON)) == g.slot && f(g))
            .expect("garment")
    }
    /// Builds a resolved list of `pieces` (owner `set`) and runs the decision on it.
    /// These tests share the crowd and what was given: one at a time.
    use stock::alone;
    fn run(set: u32, pieces: &[u32], mask: usize) -> (Option<Outcome>, Vec<u32>) {
        run_as(1, 0, set, pieces, mask)
    }
    fn run_as(kind: u8, filing: u32, set: u32, pieces: &[u32], mask: usize) -> (Option<Outcome>, Vec<u32>) {
        let pieces: Vec<_> = pieces.iter().map(|&i| (i, COMMON)).collect();
        let (out, after) = run_worn(kind, filing, set, &pieces, mask);
        (out, after.into_iter().map(|p| p.0).collect())
    }
    /// The same with how each piece is worn.
    fn run_worn(kind: u8, filing: u32, set: u32, pieces: &[(u32, u32)], mask: usize) -> (Option<Outcome>, Vec<(u32, u32)>) {
        let mut mem = vec![0u64; 0x420];
        let ctx = mem.as_mut_ptr() as usize;
        let mut c = Context {
            items: List { cap: 256, len: 0, ptr: ctx + 0x840 },
            tree: List { cap: 256, len: 2, ptr: ctx + 64 },
            groups: List { cap: 128, len: 1, ptr: 0 },
            id: 0x1234,
            set,
            root: set,
            variant: 0,
        };
        mem[8] = 0x102;
        mem[9] = 3 | (u64::from(set) << 32);
        for &(item, way) in pieces {
            unsafe { resolver(&mut c, 0, item, way, set, 1, 0) };
        }
        unsafe { (ctx as *mut Context).write(c) };
        let p = Pending {
            sp: ctx - 0x170,
            ctx,
            id: 0x1234,
            set,
            kind,
            filing,
            bits: 0,
            mask,
            place: None,
        };
        let mut count = pieces.len() as u64 | 0x5500;
        settings::test_rules(Some(mask));
        let out = commit(&p, 0, pieces.len(), &mut count, 1, resolver);
        settings::test_rules(None);
        let after = unsafe { (ctx as *const Context).read() };
        let n = after.items.len as usize;
        assert_eq!(count & 255, n as u64);
        assert_eq!(after.tree.len as usize, n + 2);
        let items = (0..n).map(|i| (mem[0x108 + i * 3] as u32, (mem[0x108 + i * 3] >> 32) as u32)).collect();
        *OWNERS.lock().unwrap() = (0..n).map(|i| mem[0x108 + i * 3 + 2] as u32).collect();
        (out, items)
    }
    /// The owner of each row of the last `run_worn`.
    static OWNERS: std::sync::Mutex<Vec<u32>> = std::sync::Mutex::new(Vec::new());
    /// A piece owned by the outfit it was seen in is laid over this one, and the game takes off
    /// whatever it overlaps (seen: bras under given tops, a top over given high trousers).
    #[test]
    fn the_outfit_owns_what_it_is_given() {
        let _alone = alone();
        let (out, items) = run(0xc1, &[], 0x3010ea);
        assert_eq!(out, Some(Outcome::Changed));
        assert!(!items.is_empty());
        assert!(OWNERS.lock().unwrap().iter().all(|&o| o == 0xc1), "{:x?}", OWNERS.lock().unwrap());
    }
    #[test]
    fn nobody_stays_bare_while_anything_allowed_is_loaded() {
        let _alone = alone();
        // The game refuses most of what is chosen: the next ones are tried.
        LOADED_ONLY.set(Some(|item| item % 5 == 0));
        let mask = 0x3010ea;
        let (out, items) = run(0xc1, &[], mask);
        LOADED_ONLY.set(None);
        assert_eq!(out, Some(Outcome::Changed));
        let mut l = catalog::Layers::new();
        for i in &items {
            l.wear(&catalog::garment(*i).unwrap(), 1);
        }
        assert_eq!(l.bits(1) & mask as u32 & super::super::sex_mask(1) as u32, 0);
    }
    /// Women, men, Lucia, Jason and an unlisted outfit told only by its body parts, shown naked
    /// under every setting of the menu: each half gets exactly one step back.
    #[test]
    fn a_naked_half_goes_one_step_back_whatever_is_allowed() {
        let _alone = alone();
        let parts: Vec<u32> = include_bytes!("anatomy.bin").chunks_exact(4).map(|b| word(b, 0)).collect();
        let split = parts.iter().position(|&i| i == 0).unwrap();
        for (sex, kind, filing, skin) in [
            (1u8, 1u8, 0u32, &parts[..0]),
            (2, 2, 0, &parts[..0]),
            (1, 1, 0xe472_b687, &parts[..0]),
            (2, 2, 0xae24_49ef, &parts[..0]),
            (1, 0, 0, &parts[..12]),
            (2, 0, 0, &parts[split + 1..split + 13]),
        ] {
            let levels = settings::LEVELS[usize::from(sex) - 1];
            for tops in 0..=4 {
                for bottoms in 0..=3 {
                    let mask = (tops..4).chain(4 + bottoms..8).fold(0, |m, k| m | levels[k]);
                    // Lucia and Jason: a level their own wardrobe lacks (Lucia has nothing of
                    // knee length) gives the closest piece of their own instead.
                    let own = super::super::own::player_of(filing, &[]).filter(|_| filing != 0);
                    let theirs = |g: &catalog::Garment| own.is_some_and(|p| super::super::own::own_pieces(p).iter().any(|o| o.0 == g.item));
                    let expected = |g: &catalog::Garment, upper: bool| theirs(g) || match (upper, tops, bottoms) {
                        (true, 4, _) if sex == 1 => g.slot == 8,
                        (true, 0, _) | (false, _, 0) => true,
                        // The game has no crop tops for men, only shirts left open, which show
                        // the chest too: the next level is sleeveless.
                        (true, 3, _) if sex == 2 => g.bits as usize & (levels[1] | levels[2]) != 0,
                        (true, t, _) => g.bits as usize & levels[t - 1] != 0,
                        (false, _, 3) => g.slot == 9 && g.exposure[8] == 0,
                        (false, _, b) => g.bits as usize & levels[3 + b] != 0,
                    };
                    // Nobody else around: variety would soon use up the scarcest levels.
                    super::super::tailor::reset();
                    stock::crowd::reset();
                    super::super::ladder::reset();
                    let mut last = String::new();
                    let ok = (0..40).any(|turn| {
                        let (out, items) = run_as(kind, filing, 0xd1 + turn, skin, mask);
                        let worn: Vec<_> = items.iter().filter_map(|&i| catalog::garment(i)).collect();
                        let mut l = catalog::Layers::new();
                        worn.iter().for_each(|g| { l.wear(g, sex); });
                        let up = worn.iter().find(|g| matches!(g.slot, 1..=3 | 8));
                        let low = worn.iter().find(|g| matches!(g.slot, 4..=6 | 9 | 11));
                        last = format!("{out:?} {up:?} {low:?}");
                        let good = out == Some(Outcome::Changed)
                            && l.bits(sex) & mask as u32 & super::super::sex_mask(sex) as u32 == 0
                            && low.is_some_and(|g| expected(g, false))
                            // A man may stay shirtless when that is allowed.
                            && if sex == 2 && tops == 4 { up.is_none() } else { up.is_some_and(|g| expected(g, true)) };
                        if !good { std::thread::yield_now(); }
                        good
                    });
                    assert!(ok, "sex {sex} kind {kind} {filing:08x} tops {tops} bottoms {bottoms}: {last}");
                }
            }
        }
    }
    #[test]
    fn lucia_and_jason_wear_their_own_underwear() {
        let _alone = alone();
        for (kind, filing, player, mask) in [(1u8, 0xe472_b687, 0, 1usize << 6 | 1 << 7), (2, 0xae24_49ef, 1, 1 << 12)] {
            let (out, items) = run_as(kind, filing, 0xe1, &[], mask);
            assert_eq!(out, Some(Outcome::Changed));
            assert!(!items.is_empty());
            for i in items {
                assert!(super::super::own::own_underwear(player).iter().any(|o| o.0 == i));
            }
        }
    }
    #[test]
    fn layers_decide_and_only_the_blocked_half_changes() {
        let _alone = alone();
        let stomach = 1 << 1;
        let crop = women(|g| g.slot == 1 && g.bits & 2 != 0 && g.context == 2);
        let tee = women(|g| g.slot == 1 && g.bits == 0 && g.context == 2);
        let pants = women(|g| g.slot == 4 && g.bits == 0);
        // A t-shirt and trousers: nothing shows, nothing changes.
        let (out, items) = run(0xa1, &[tee.item, pants.item], stomach);
        assert_eq!(out, Some(Outcome::Clean));
        assert_eq!(items, [tee.item, pants.item]);
        // Crop top under the t-shirt: the layer covers the stomach.
        let (out, _) = run(0xa2, &[crop.item, tee.item, pants.item], stomach);
        assert_eq!(out, Some(Outcome::Clean));
        // A crop top alone is replaced by an allowed top, the trousers stay.
        let (out, items) = run(0xa3, &[crop.item, pants.item], stomach);
        assert_eq!(out, Some(Outcome::Changed));
        assert!(items.contains(&pants.item));
        assert!(!items.contains(&crop.item));
        let top = items.iter().find(|&&i| i != pants.item).copied().unwrap();
        let g = catalog::garment(top).unwrap();
        assert_eq!(ladder::side_of(g.slot), Some(Side::Upper));
        assert_eq!(g.bits & stomach as u32, 0);
        // Filter off for that region: the original stays.
        let (out, items) = run(0xa4, &[crop.item, pants.item], 1 << 2);
        assert_eq!(out, Some(Outcome::Clean));
        assert_eq!(items, [crop.item, pants.item]);
    }
    /// Seen in game on 2026-12-21: men in boilersuits and overalls judged naked and left in a
    /// t-shirt and underwear, and Jason's towel swapped for jeans.
    #[test]
    fn whole_body_clothes_are_clothes() {
        let _alone = alone();
        let nudity = 1usize << 12;
        for (name, pieces) in [
            ("flight suit", &[0x28511096u32][..]),
            ("overalls over a t-shirt", &[0xf9ded842, 0xd6f1faf5]),
            ("overalls", &[0x1f36e077]),
            ("boilersuit", &[0x6405cc4b]),
            ("towel", &[0x4a19048d]),
        ] {
            for (kind, filing) in [(2, 0), (2, 0xae2449ef)] {
                let (out, items) = run_as(kind, filing, 0xd1, pieces, nudity);
                assert_eq!(out, Some(Outcome::Clean), "{name}");
                assert_eq!(items, pieces, "{name}");
            }
        }
        // Without the towel he is naked, and gets underwear.
        let (out, items) = run_as(2, 0xae2449ef, 0xd2, &[], nudity);
        assert_eq!(out, Some(Outcome::Changed));
        assert!(items.iter().all(|&i| catalog::garment(i).unwrap().slot == 9), "{items:x?}");
        // A bare chest over a towel, when that is blocked: dressed, never left without the towel.
        let blocked = 0x1ff << 8;
        let (out, items) = run_as(2, 0, 0xd3, &[0x4a19048d], blocked);
        assert_eq!(out, Some(Outcome::Changed));
        let mut l = catalog::Layers::new();
        items.iter().for_each(|&i| assert!(l.wear(&catalog::garment(i).unwrap(), 2)));
        assert_eq!(l.bits(2) & blocked as u32, 0);
    }
    #[test]
    fn a_whole_body_piece_that_shows_too_much_is_replaced_on_both_halves() {
        let _alone = alone();
        let shorts = 1usize << 3;
        let mut seen = [0; 18];
        for k in 0..catalog::count() {
            let g = catalog::Garment::at(k);
            if !matches!(g.slot, 12 | 13 | 16) || !g.measured_for(1) || g.flags & catalog::PROXY != 0 {
                continue;
            }
            let (out, items) = run(0xd5, &[g.item], shorts);
            let mut l = catalog::Layers::new();
            items.iter().for_each(|&i| { l.wear(&catalog::garment(i).unwrap(), 1); });
            assert_eq!(l.bits(1) & shorts as u32, 0, "{:08x}", g.item);
            if g.bits & shorts as u32 == 0 {
                assert_eq!(out, Some(Outcome::Clean), "{:08x}", g.item);
            } else {
                assert_eq!(out, Some(Outcome::Changed), "{:08x}", g.item);
                assert!(!items.contains(&g.item));
                // Nothing the piece did not show before: a covered chest stays covered.
                assert_eq!(l.bits(1) & !g.bits & 1 << 7, 0, "{:08x}", g.item);
            }
            seen[g.slot as usize] += 1;
        }
        assert!(seen[12] > 100 && seen[13] > 30 && seen[16] > 0, "{seen:?}");
    }
    #[test]
    fn a_one_piece_swimsuit_is_a_top_above_and_swimwear_below() {
        let _alone = alone();
        let suit = women_of(12);
        let mut l = catalog::Layers::new();
        l.wear(&suit, 1);
        assert_eq!(l.bits(1) & catalog::BRA_W, 0);
        assert_ne!(l.bits(1) & catalog::BRIEFS_W, 0);
    }
    #[test]
    fn only_garments_the_game_knows_are_given() {
        let _alone = alone();
        let shows = |set: u32| {
            let worn: Vec<Worn> = stock::outfit(set)?.into_iter().enumerate().map(Worn::plain).collect();
            (body(0, &worn, &[]) == 1 && judge(&worn, 1, 0x3070ef, |_| {}).2 != 0).then_some(worn)
        };
        let (set, worn) = stock::sets().find_map(|s| Some((s, shows(s)?))).expect("a revealing outfit");
        let items: Vec<u32> = worn.iter().map(|w| w.item).collect();
        // While the stock is being filled: only from what came so far.
        stock::TEST.set(Some(|i| i % 5 == 0));
        let some = run_as(0, 0, set, &items, 0x3070ef);
        assert_eq!(some.0, Some(Outcome::Changed));
        assert!(LAST_GIVEN.with(|g| g.borrow().iter().all(|i| i % 5 == 0)));
        stock::TEST.set(Some(|_| true));
        let first = run_as(0, 0, set, &items, 0x3070ef);
        assert_eq!(first.0, Some(Outcome::Changed));
        assert_eq!(run_as(0, 0, set, &items, 0x3070ef).1, first.1, "the same clothes on every rebuild");
        stock::TEST.set(None);
    }
    /// The game takes off a kept piece that does not go with a given one (rules.rs): as the
    /// game wears them, the replaced outfits show nothing blocked, and a half that showed
    /// nothing blocked keeps its own garment.
    #[test]
    fn what_the_game_takes_off_leaves_nothing_blocked() {
        let _alone = alone();
        stock::TEST.set(Some(|_| true));
        let mut changed = 0;
        for set in stock::sets().step_by(29).take(600) {
            let Some(gs) = stock::outfit(set) else { continue };
            let pieces: Vec<(u32, u32)> = gs.iter().map(|g| (g.item, COMMON)).collect();
            let start: Vec<Worn> = gs.iter().copied().enumerate().map(Worn::plain).collect();
            let sex = body(0, &start, &[]);
            if sex == 0 {
                continue;
            }
            for mask in [0x3010eausize, 0x1ff1d3, 0x7fffff] {
                let blocked = (mask & super::super::sex_mask(sex)) as u32;
                LAST_GIVEN.with(|g| g.borrow_mut().clear());
                let (out, worn) = run_worn(0, 0, set, &pieces, mask);
                if out != Some(Outcome::Changed) {
                    continue;
                }
                changed += 1;
                let given: Vec<u32> = LAST_GIVEN.with(|g| g.borrow().clone());
                let kinds: Vec<u32> = worn.iter().map(|p| rules::kind(p.0, p.1)).collect();
                let mut l = catalog::Layers::new();
                for (&(item, way), on) in worn.iter().zip(rules::lists().stay(&rules::alone(&kinds))) {
                    assert!(on || !given.contains(&item), "{set:08x} {mask:x}: {item:08x} was given and falls");
                    if let Some(g) = catalog::worn(item, way).filter(|_| on) {
                        l.wear(&g, sex);
                    }
                }
                assert_eq!(l.bits(sex) & blocked, 0, "{set:08x} {mask:x} {given:08x?}");
                // A piece of their own is never taken off and put on again.
                assert!(!given.iter().any(|i| pieces.iter().any(|p| p.0 == *i)), "{set:08x} {mask:x}");
            }
        }
        stock::TEST.set(None);
        assert!(changed > 300, "{changed}");
    }
    #[test]
    fn what_somebody_else_got_meanwhile_is_not_given_again() {
        // Live 2026-12-22: two people of different outfits 18 s apart in the same tank top and
        // jeans. A character's remembered replacement was reused although another one around had
        // meanwhile got the same garments.
        let _alone = alone();
        stock::TEST.set(Some(|_| true));
        stock::crowd::reset();
        let (mut both, mut same, mut models) = (0, 0, 0);
        for set in stock::sets().step_by(19).take(800) {
            let Some(gs) = stock::outfit(set) else { continue };
            let pieces: Vec<(u32, u32)> = gs.iter().map(|g| (g.item, COMMON)).collect();
            let new = || -> Vec<u32> { LAST_GIVEN.with(|g| g.borrow().iter().copied().filter(|i| !pieces.iter().any(|p| p.0 == *i)).collect()) };
            LAST_GIVEN.with(|g| g.borrow_mut().clear());
            if run_worn(0, 0, set, &pieces, 0x3010ea).0 != Some(Outcome::Changed) {
                continue;
            }
// Uniforms, and people with nothing: they keep to what is theirs.
            if crate::wears::npc::ready::of(set, gs[0].sex, 0x3010ea & crate::wears::npc::sex_mask(gs[0].sex) as u32).is_some_and(|l| l.uniform || l.poor) {
                continue;
            }
            let first = new();
            if first.is_empty() {
                continue;
            }
            // Somebody of another outfit around now wears exactly that.
            stock::crowd::note(0, 0xfeed, 1, first.clone(), None);
            LAST_GIVEN.with(|g| g.borrow_mut().clear());
            if run_worn(0, 0, set, &pieces, 0x3010ea).0 != Some(Outcome::Changed) {
                continue;
            }
            both += 1;
            same += usize::from(new().iter().any(|i| first.contains(i)));
            let family = |i: &u32| catalog::garment(*i).map(|g| g.family).filter(|&f| f != 0);
            models += usize::from(new().iter().any(|i| family(i).is_some() && first.iter().any(|j| family(i) == family(j))));
        }
        stock::crowd::reset();
        stock::TEST.set(None);
        println!("decided twice {both}, the same garment again {same}, the same model {models}");
        assert!(both > 100 && same * 50 <= both && models * 10 <= both, "{both} {same} {models}");
    }
    #[test]
    fn a_street_filling_up_at_once_does_not_share_one_garment() {
        // Live 2026-12-22 (night, a full street): one shirt went to 8 outfits within a minute,
        // each decided on another of the game's threads before the others were noted.
        let _alone = alone();
        stock::TEST.set(Some(|_| true));
        let pieces_of = |set: u32| -> Vec<(u32, u32)> { stock::outfit(set).unwrap_or_default().iter().map(|g| (g.item, COMMON)).collect() };
        // Outfits whose first choice, with nobody around, is the same garment.
        let mut first: std::collections::HashMap<u32, Vec<u32>> = Default::default();
        for set in stock::sets().step_by(7).take(3000) {
            let pieces = pieces_of(set);
            stock::crowd::reset();
            LAST_GIVEN.with(|g| g.borrow_mut().clear());
            if run_worn(0, 0, set, &pieces, 0x3010ea).0 != Some(Outcome::Changed) {
                continue;
            }
            for i in LAST_GIVEN.with(|g| g.borrow().clone()) {
                if !pieces.iter().any(|p| p.0 == i) {
                    first.entry(i).or_default().push(set);
                }
            }
        }
        let (hot, sets) = first.into_iter().max_by_key(|(_, s)| s.len()).unwrap();
        let sets: Vec<u32> = sets.into_iter().take(16).collect();
        assert!(sets.len() >= 8, "{}", sets.len());
        // All of them at once, each on its own thread.
        stock::crowd::reset();
        let start = std::sync::Arc::new(std::sync::Barrier::new(sets.len()));
        let got: Vec<bool> = std::thread::scope(|s| {
            let runs: Vec<_> = sets
                .iter()
                .map(|&set| {
                    let start = start.clone();
                    let pieces = pieces_of(set);
                    s.spawn(move || {
                        stock::TEST.set(Some(|_| true));
                        start.wait();
                        run_worn(0, 0, set, &pieces, 0x3010ea);
                        LAST_GIVEN.with(|g| g.borrow().contains(&hot))
                    })
                })
                .collect();
            runs.into_iter().map(|r| r.join().unwrap()).collect()
        });
        stock::crowd::reset();
        stock::TEST.set(None);
        let n = got.iter().filter(|&&x| x).count();
        println!("{} outfits whose first choice is {hot:08x}, decided at once: {n} got it", sets.len());
        assert!(n <= 1, "{n} of {} got {hot:08x}", sets.len());
    }
    #[test]
    fn one_layer_is_changed_when_that_is_enough() {
        let _alone = alone();
        let elbows = |sex: u8| 1usize << catalog::region_bit(sex, 1).unwrap();
        let (mut one, mut all) = (0, 0);
        stock::TEST.set(Some(|_| true));
        for set in stock::sets() {
            let g = stock::outfit(set).unwrap();
            let tops: Vec<u8> = g.iter().filter(|x| [1, 2, 3, 14].contains(&x.slot)).map(|x| x.kind).collect();
            // A tank top with a shirt over it.
            if tops.len() != 2 || !tops.contains(&23) || !tops.contains(&28) {
                continue;
            }
            let sex = g[0].sex;
            let items: Vec<u32> = g.iter().map(|x| x.item).collect();
            let (r, after) = run_as(sex, 0, set, &items, elbows(sex));
            if r != Some(Outcome::Changed) {
                continue;
            }
            all += 1;
            let gone: Vec<_> = items.iter().filter(|i| !after.contains(i)).collect();
            let new: Vec<_> = after.iter().filter(|i| !items.contains(i)).collect();
            if gone.len() == 1 && new.len() == 1 {
                let (a, b) = (catalog::garment(*gone[0]).unwrap(), catalog::garment(*new[0]).unwrap());
// The shirt for a shirt, or the tank top under it for a longer top: the other one stays.
                assert!((a.slot, a.kind) == (b.slot, 28) || (a.kind == 23 && matches!(b.kind, 21..=25)) || b.kind == 28, "{set:08x}: {}/{} for {}/{}", b.slot, b.kind, a.slot, a.kind);
                one += 1;
            }
        }
        stock::TEST.set(None);
        println!("layer changes {one} of {all}");
        // Here every piece is worn in the plain way, in which some shirts take the tank top off; worn as
        // the game wears them it is 95 of 100 (all outfits simulated, Catalog/tools/allsets).
        assert!(all > 100 && one * 10 > all * 6, "{one} of {all}");
    }
    fn women_of(slot: u8) -> catalog::Garment {
        (0..catalog::count())
            .map(catalog::Garment::at)
            .find(|g| g.slot == slot && g.measured_for(1) && g.flags & (catalog::SHEER | catalog::PROXY) == 0)
            .unwrap()
    }
    #[test]
    fn children_are_never_changed() {
        let _alone = alone();
        let all = 0x7f_ffff;
        let list = include_bytes!("child.bin").as_chunks::<4>().0;
        assert!(list.len() > 100 && list.is_sorted_by_key(|b| u32::from_le_bytes(*b)));
        for &b in list {
            let item = u32::from_le_bytes(b);
            for kind in [0, 1, 2] {
                for pieces in [&[item][..], &[item, 0xd6f1faf5]] {
                    let (out, items) = run_as(kind, 0, 0xd6, pieces, all);
                    assert_eq!(out, Some(Outcome::Clean));
                    assert_eq!(items, pieces);
                }
            }
        }
    }
    #[test]
    fn characters_made_as_one_model_are_never_changed() {
        let _alone = alone();
        assert!(catalog::WHOLE_CHARACTERS.is_sorted());
        for item in catalog::WHOLE_CHARACTERS {
            assert!(catalog::garment(item).is_none());
            for kind in [0, 1, 2] {
                let (out, items) = run_as(kind, 0, 0xd8, &[item], 0x7f_ffff);
                assert_eq!((out, &items[..]), (Some(Outcome::Clean), &[item][..]));
            }
        }
    }
    thread_local! {
        /// Where the next one stands.
        static PLACE: std::cell::Cell<Option<stock::Place>> = const { std::cell::Cell::new(None) };
    }
    /// The decision on an outfit as the game builds it: its tree, and a row (item, way, owner) for
    /// each leaf. What came of it, the finished tree and rows (item, way).
    fn run_tree(kind: u8, nodes: &[Node], rows: &[(u32, u32, u32)], children: usize, mask: usize) -> (Option<Outcome>, Vec<Node>, Vec<(u32, u32)>, usize) {
        let set = word(&nodes[1], 4);
        let mut mem = vec![0u64; 0x420];
        let ctx = mem.as_mut_ptr() as usize;
        for (i, n) in nodes.iter().enumerate() {
            mem[8 + i] = u64::from_le_bytes(*n);
        }
        for (i, &(item, way, owner)) in rows.iter().enumerate() {
            mem[0x108 + i * 3] = u64::from(item) | u64::from(way) << 32;
            mem[0x108 + i * 3 + 1] = u64::from(way) | u64::from(rules::kind(item, way)) << 32;
            mem[0x108 + i * 3 + 2] = u64::from(owner);
        }
        let c = Context {
            items: List { cap: 256, len: rows.len() as u32, ptr: ctx + 0x840 },
            tree: List { cap: 256, len: nodes.len() as u32, ptr: ctx + 64 },
            groups: List { cap: 128, len: 1, ptr: 0 },
            id: 0x1234,
            set,
            root: set,
            variant: 0,
        };
        unsafe { (ctx as *mut Context).write(c) };
        let p = Pending { sp: ctx - 0x170, ctx, id: 0x1234, set, kind, filing: 0, bits: 0, mask, place: PLACE.get() };
        let mut count = children as u64;
        settings::test_rules(Some(mask));
        let out = commit(&p, 0, children, &mut count, 1, resolver);
        settings::test_rules(None);
        let after = unsafe { (ctx as *const Context).read() };
        let tree = (0..after.tree.len as usize).map(|i| mem[8 + i].to_le_bytes()).collect();
        let rows = (0..after.items.len as usize).map(|i| (mem[0x108 + i * 3] as u32, (mem[0x108 + i * 3] >> 32) as u32)).collect();
        (out, tree, rows, count as usize & 255)
    }
    /// Recorded in game 2026-12-23: everything this woman wears is in an inner group of her outfit,
    /// a tank top and overalls that show her stomach and thighs. Whatever was chosen fell out of
    /// the finished list, and she stayed as she was.
    #[test]
    fn clothes_in_an_inner_group_are_replaced() {
        let _alone = alone();
        let nodes = rules::tests::recorded();
        let set = word(&nodes[1], 4);
        let ids: Vec<u32> = nodes.iter().filter(|n| n[0] == 4).map(|n| word(n, 4)).collect();
        let rows: Vec<_> = ids.iter().enumerate().map(|(i, &x)| (x, if i == 0 { 0x6ae9cabb } else { COMMON }, if i < 2 { 0x477dca7a } else { set })).collect();
        for mask in [0x3010eausize, 0x7fffff] {
            let (out, tree, after, children) = run_tree(1, &nodes, &rows, 9, mask);
            assert_eq!(out, Some(Outcome::Changed));
            assert!(rules::leaves(&tree, after.len(), children).is_some(), "the tree is whole");
            let items: Vec<u32> = after.iter().map(|r| r.0).collect();
            let mut l = catalog::Layers::new();
            items.iter().filter_map(|&i| catalog::garment(i)).for_each(|g| { l.wear(&g, 1); });
            assert_eq!(l.bits(1) & mask as u32 & super::super::sex_mask(1) as u32, 0);
            // Everything else of hers is still there, in its order.
            let others = |v: &[u32]| v.iter().copied().filter(|i| ids[2..].contains(i)).collect::<Vec<_>>();
            assert_eq!(others(&items), ids[2..]);
        }
    }
    /// Outfits (simulated 2026-12-23) whose closest tops go with none of their closest bottoms:
    /// they stayed as they were, though further pairs fit. The search widens until one does.
    #[test]
    fn the_last_search_goes_through_every_pair() {
        let _alone = alone();
        for (set, mask) in WIDE {
            super::super::tailor::reset();
            stock::crowd::reset();
            super::super::ladder::reset();
            let pieces: Vec<_> = stock::outfit(set).unwrap().iter().map(|g| (g.item, COMMON)).collect();
            let (out, worn) = run_worn(0, 0, set, &pieces, mask);
            assert!(matches!(out, Some(Outcome::Changed | Outcome::Clean)), "{set:08x} {mask:x}: {out:?} {}", worn.len());
        }
    }
    const WIDE: [(u32, usize); 8] = [(0x27057777, 0x7518e2), (0x3da8fae9, 0x7518e2), (0x847aba77, 0x7f79e3), (0x301a0037, 0x7ff9f3), (0xe00859ff, 0x7ffdfb), (0x39876af2, 0x7f7deb), (0x2973e817, 0x6018e0), (0x4254241f, 0x1f71c3)];
    /// The same suit from an inner group of the outfit: what is given joins the outfit itself, and
    /// the emptied group is left as the game leaves one.
    #[test]
    fn a_nested_whole_body_piece_leaves_its_group() {
        let _alone = alone();
        let suit = women_of(12);
        let set = 0xd7u32;
        let swap = Swap { set, upper: true, lower: true, layer: None };
        let row = |item: u32, owner: u32| {
            let mut r = [0u8; 24];
            r[..4].copy_from_slice(&item.to_le_bytes());
            r[4..8].copy_from_slice(&COMMON.to_le_bytes());
            r[16..20].copy_from_slice(&owner.to_le_bytes());
            r
        };
        let node = |kind: u8, members: u8, at: u8, id: u32| {
            let mut n = [kind, members, 0, at, 0, 0, 0, 0];
            n[4..].copy_from_slice(&id.to_le_bytes());
            n
        };
        for pick in [&[0x11u32, 0x22][..], &[0x33]] {
            let mut items = [[0u8; 24]; 8];
            let mut nodes = [[0u8; 8]; 12];
            (items[0], items[1]) = (row(suit.item, 77), row(0x9bb292b4, set));
            for (i, n) in [node(2, 1, 0, 0), node(3, 0, 0, set), node(3, 1, 0, 77), node(4, 0, 0, suit.item), node(4, 0, 1, 0x9bb292b4)].into_iter().enumerate() {
                nodes[i] = n;
            }
            let mut a = Approved { n: pick.len(), ..Default::default() };
            for (i, &p) in pick.iter().enumerate() {
                a.items[i] = row(p, set);
                a.nodes[i] = node(4, 0, i as u8, p);
            }
            let k = pick.len();
            assert_eq!(merge(&mut items, &mut nodes, 2, 5, 2, &swap, &a), Some((1 + k, 4 + k, 2 + k as u8)));
            assert_eq!(nodes[2][..3], [3, 0, 1]);
            assert_eq!((word(&items[0], 0), word(&nodes[3], 4), nodes[3][3]), (0x9bb292b4, 0x9bb292b4, 0));
            for (i, &p) in pick.iter().enumerate() {
                assert_eq!((word(&items[1 + i], 0), word(&nodes[4 + i], 4), nodes[4 + i][3]), (p, p, 1 + i as u8));
            }
        }
    }
    #[test]
    fn a_bikini_top_is_its_own_level() {
        let _alone = alone();
        let bra = catalog::BRA_W as usize;
        let bikini = women(|g| g.slot == 8 && g.flags & catalog::UNDERWEAR != 0 && g.context == 1);
        let tee = women(|g| g.slot == 1 && g.bits == 0 && g.context == 2);
        let pants = women(|g| g.slot == 4 && g.bits == 0);
        // A t-shirt over the bikini top: the chest is covered by more than swimwear.
        let (out, _) = run(0xc1, &[bikini.item, tee.item, pants.item], bra);
        assert_eq!(out, Some(Outcome::Clean));
        // The bikini top alone over trousers breaks the bra level; a top is added over it.
        let (out, items) = run(0xc2, &[bikini.item, pants.item], bra);
        assert_eq!(out, Some(Outcome::Changed));
        assert!(items.contains(&bikini.item) && items.contains(&pants.item));
        assert_eq!(items.len(), 3);
        // Bra level allowed (only stomach blocked would still apply on its own).
        let (out, _) = run(0xc3, &[bikini.item, pants.item], 1 << 2);
        assert_eq!(out, Some(Outcome::Clean));
    }
    #[test]
    fn nothing_on_top_counts_as_bare() {
        let _alone = alone();
        let pants = women(|g| g.slot == 4 && g.bits == 0);
        let nudity = (1 << 6) | (1 << 7);
        let (out, items) = run(0xb1, &[pants.item], nudity);
        assert_ne!(out, Some(Outcome::Clean));
        if out == Some(Outcome::Changed) {
            assert!(items.len() == 2 && items.contains(&pants.item));
        }
    }
}

#[cfg(test)]
mod coverage_checks {
    use super::*;
    fn slots(has: impl Fn(u8) -> bool, blocked: usize) -> (bool, bool) {
        let up = blocked & super::super::UPPER != 0;
        let low = blocked & super::super::LOWER != 0;
        if has(7) && (up || low) {
            (true, true)
        } else {
            (up, low)
        }
    }
    #[test]
    fn split_and_full_length_protection() {
        // Sleeves over an independent bottom. The old whole-body change
        // could remove both even when only the top had to be covered.
        assert_eq!(
            complete_layers((1 << 12) | (1 << 4), (true, false)),
            (true, false)
        );
        assert_eq!(complete_layers(1 << 12, (false, true)), (true, true));
        assert_eq!(complete_layers(1 << 13, (true, false)), (true, true));
        assert_eq!(complete_layers(1 << 7, (false, true)), (true, true));
        assert_eq!(complete_layers(1 << 12, (false, false)), (false, false));
        for i in [0, 8, 9, 10, 18] {
            assert!(!replace(i, true, true));
        }
        assert!(replace(12, true, true));
        assert!(!replace(4, true, false));
        assert!(!replace(1, false, true));
    }
    #[test]
    fn check_catalog_flags_and_sides() {
        let mut checks = 0;
        let mut missing = vec![];
        let mut suits = [0; 2];
        let mut audited = 0;
        for row in include_str!("../fixtures/outfit-coverage.csv").lines().skip(1) {
            let c: Vec<_> = row.split(',').collect();
            let num = |n: usize| u32::from_str_radix(c[n].trim_start_matches("0x"), 16).unwrap();
            let set = num(0);
            let k = num(1) as u8;
            let mask = super::super::restrictions(set, k);
            let present = c[7]
                .split_whitespace()
                .fold(0u32, |a, s| a | 1 << s.parse::<u32>().unwrap());
            if c[4] == "1" {
                suits[k as usize - 1] += 1;
                assert_eq!(mask & if k == 1 { 64 } else { 4096 }, 0, "{set:x}");
                assert!(super::super::water::relevant(set, k));
            }
            assert_eq!(mask & (if k == 1 { 0x1f00 } else { 0x60ff }), 0);
            assert_eq!(mask & !super::super::sex_mask(k), 0);
            for bit in (0..20).map(|i| 1usize << i).chain([0x10ec, 0x7fff, 0x1fff]) {
                if bit & mask == 0 {
                    continue;
                }
                let split = slots(|i| present & (1 << i) != 0, mask & bit);
                let (a, b) = complete_layers(present, split);
                if !a && !b {
                    missing.push((set, mask, bit, present))
                }
                if (present & (1 << 12)) != 0 {
                    assert!(a || (present & 14) != 0);
                    assert!(b || (present & ((1 << 4) | (1 << 5) | (1 << 6) | (1 << 11))) != 0);
                }
                checks += 1;
            }
            audited += 1;
        }
        eprintln!(
            "policy: {audited} distinct groups, {checks} blocked requests, {} gaps; swim {suits:?}",
            missing.len()
        );
        assert_eq!(suits, [585, 61]);
        assert_eq!(audited, 32360);
        assert!(
            missing.is_empty(),
            "{:x?}",
            &missing[..missing.len().min(10)]
        );
    }
}

