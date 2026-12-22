//! Testing build only: every outfit once the game has finished its list (0x2792001), read and
//! never written. It says whether the mod's preview of that list was right, and whether anything
//! blocked is on it whatever way it came there.
use super::*;

const DONE: usize = 0x0279_2001;
const DONE_CODE: [u8; 5] = [0xb8, 0x00, 0x20, 0x00, 0x00];

thread_local! { static EXPECT: std::cell::RefCell<Option<(u32, Vec<(u32, u32, u32)>)>> = const { std::cell::RefCell::new(None) }; }
static SAME: AtomicUsize = AtomicUsize::new(0);
static DIFFERENT: AtomicUsize = AtomicUsize::new(0);
static UNSEEN: AtomicUsize = AtomicUsize::new(0);
/// By the sort of look: finished lists with garments in them, and those that show something blocked.
static KINDS_SEEN: [AtomicUsize; 16] = [const { AtomicUsize::new(0) }; 16];
static SHOWS: [AtomicUsize; 16] = [const { AtomicUsize::new(0) }; 16];

pub(super) fn details() -> String {
    let list = |a: &[AtomicUsize; 16]| {
        a.iter().enumerate().filter(|x| x.1.load(Relaxed) != 0).map(|(k, n)| format!("{k}:{}", n.load(Relaxed))).collect::<Vec<_>>().join(",")
    };
    format!(
        "finished_as_foreseen={} otherwise={} not_foreseen={} finished_by_look={} blocked_by_look={}",
        SAME.load(Relaxed), DIFFERENT.load(Relaxed), UNSEEN.load(Relaxed), list(&KINDS_SEEN), list(&SHOWS)
    )
}

/// The list as it leaves the mod's hands: what will the game make of it?
pub(super) fn foresee(p: &Pending, lib: u32, children: usize) {
    // SAFETY: as `commit`, whose checks passed.
    let c = unsafe { (p.ctx as *const Context).read() };
    let (n, m) = (c.items.len as usize, c.tree.len as usize);
    if n > 256 || m > 256 {
        return;
    }
    let items = unsafe { std::slice::from_raw_parts(c.items.ptr as *const Item, n) }.to_vec();
    let nodes = unsafe { std::slice::from_raw_parts(c.tree.ptr as *const Node, m) }.to_vec();
    let list = finish::run(lib, &items, &nodes, children).map(|f| f.rows.iter().map(|r| (word(&items[r.0], 0), r.1, r.2)).collect());
    EXPECT.with(|e| *e.borrow_mut() = list.map(|l| (p.set, l)));
}

unsafe extern "C" fn finished(_: *mut Regs, _: usize, _: usize, r: usize) {
    let expect = EXPECT.with(|e| e.borrow_mut().take());
    let (Some(kind), Some(n), Some(at)) = (mem::u8(r + 0x108), mem::u32(r + 0x114), mem::u64(r + 0x118)) else { return };
    let kind = usize::from(kind & 15);
    let mut b = vec![0u8; (n as usize).min(256) * 24];
    if !mem::bytes(at as usize, &mut b) {
        return;
    }
    let rows: Vec<Item> = b.chunks_exact(24).map(|r| r.try_into().unwrap_or([0; 24])).collect();
    let set = rows.iter().find(|r| r[20] != 0).or(rows.first()).map_or(0, |r| word(r, 16));
    match &expect {
        None => _ = UNSEEN.fetch_add(1, Relaxed),
        Some((set, list)) => {
            let now: Vec<(u32, u32)> = rows.iter().map(|r| (word(r, 0), word(r, 8))).collect();
            let then: Vec<(u32, u32)> = list.iter().map(|x| (x.0, if kind == 3 { x.2 } else { x.1 })).collect();
            if now == then {
                SAME.fetch_add(1, Relaxed);
            } else {
                DIFFERENT.fetch_add(1, Relaxed);
                ladder::event(*set, 0, 0xffff_0001, || {
                    let gone: Vec<_> = then.iter().filter(|x| !now.contains(x)).map(|x| format!("{:08x}:{:08x}", x.0, x.1)).collect();
                    let new: Vec<_> = now.iter().filter(|x| !then.contains(x)).map(|x| format!("{:08x}:{:08x}", x.0, x.1)).collect();
                    format!("FINISHED OTHERWISE set={set:08x} look={kind} foreseen [{}] now [{}]", gone.join(" "), new.join(" "))
                });
            }
        }
    }
    let worn: Vec<Worn> = rows
        .iter()
        .enumerate()
        .filter_map(|(at, r)| catalog::worn(word(r, 0), word(r, 8)).map(|g| Worn { item: g.item, slot: g.slot, garment: Some(g), piece: rules::Piece { kind: 0, at, group: None } }))
        .collect();
    if !worn.iter().any(|w| (1..=17).contains(&w.slot)) || rows.iter().any(|r| catalog::for_child(word(r, 0)) || catalog::whole_character(word(r, 0))) {
        return;
    }
    KINDS_SEEN[kind].fetch_add(1, Relaxed);
    let mask = settings::rules();
    let sex = body(0, &worn, &rows);
    if mask == 0 || settings::restore() || sex == 0 {
        return;
    }
    let mut l = catalog::Layers::new();
    for w in &worn {
        if let Some(g) = w.garment {
            l.wear(&g, sex);
        }
    }
    let bad = l.bits(sex) & (mask & super::super::sex_mask(sex)) as u32;
    if bad != 0 {
        SHOWS[kind].fetch_add(1, Relaxed);
        ladder::event(set, kind as u32, 0xffff_0002, || {
            let on: Vec<_> = worn.iter().map(|w| format!("{:08x}", w.item)).collect();
            format!("STILL SHOWS {} set={set:08x} look={kind} foreseen={} [{}] on [{}]", if sex == 1 { "F" } else { "M" }, expect.is_some(), ladder::bit_names(sex, bad), on.join(" "))
        });
    }
}

pub(super) fn install(base: usize) -> Option<Patch> {
    hook::hook_rsi(base + DONE, &DONE_CODE, finished, "finished outfit list").map_err(|e| crate::log(&e)).ok()
}
