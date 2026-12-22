//! An outfit's list the way the game is about to finish it, asked before it does.
//!
//! Between the resolved list and the models the game does two things (0x2791fa0): it takes off what
//! does not go together (0x2791bb0, see rules.rs), and it changes how pieces are worn because of
//! each other (0x2790c00: a shirt is tucked under a waistband, the nude body is hidden under
//! trousers). Both are run here, by the game's own code, on a copy: nothing of the game's is
//! touched. Looks of one sort get the second step twice, so both results are judged.
use super::*;

/// The nude lower body is worn this way when something hides it.
pub(super) const HIDDEN: u32 = 0x6e40_ccf6;
/// The kinds of the nude lower body, of women and of men.
const LOWER_BODY: [u32; 2] = [0xc8bc_4e01, 0x2a7a_13a4];

#[derive(Default)]
pub(super) struct Finished {
    /// The rows that stay: their number in the list, their way after one pass and after two.
    pub rows: Vec<(usize, u32, u32)>,
    /// The nude lower body is there, and not hidden.
    pub nude: bool,
}

pub(super) const CHECK: usize = 0x0279_1bb0;
pub(super) const CHECK_CODE: [u8; 24] = [
    0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0xb8, 0x88, 0x60, 0x00, 0x00, 0xe8, 0x7a, 0x55, 0xeb, 0x02, 0x48, 0x29,
];
pub(super) const WAYS: usize = 0x0279_0c00;
pub(super) const WAYS_CODE: [u8; 32] = [
    0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x83, 0xec, 0x78, 0x48, 0x8d, 0x6c, 0x24, 0x70, 0xc5, 0xf8, 0x29, 0x75, 0xf0, 0x8b, 0x91, 0x14, 0x01, 0x00, 0x00,
];

const ROWS: usize = 256;
/// The part of a character's record the two steps read: the library +0x10c, the rows +0x114, the
/// tree +0x2d8 in blocks of 16 nodes.
#[repr(C, align(16))]
struct Record {
    head: [u8; 0x10c],
    library: u8,
    pad: [u8; 7],
    count: u32,
    rows: *mut Item,
    middle: [u8; 0x2d8 - 0x120],
    nodes: u32,
    room: u32,
    blocks: [*mut Node; ROWS / 16],
}
const _: () = assert!(
    std::mem::offset_of!(Record, library) == 0x10c
        && std::mem::offset_of!(Record, count) == 0x114
        && std::mem::offset_of!(Record, rows) == 0x118
        && std::mem::offset_of!(Record, nodes) == 0x2d8
        && std::mem::offset_of!(Record, blocks) == 0x2e0
);

/// `children`: the members of the outfit itself, whose number is not in its node yet. None: not a
/// whole tree, or more than the copy holds.
pub(super) fn run(lib: u32, items: &[Item], nodes: &[Node], children: usize) -> Option<Finished> {
    // The game walks the tree without checking it; it is checked here first.
    rules::leaves(nodes, items.len(), children)?;
    if items.len() > ROWS || nodes.len() > ROWS || children > 255 {
        return None;
    }
    let mut rows = [[0u8; 24]; ROWS];
    let mut tree = [[0u8; 8]; ROWS];
    rows[..items.len()].copy_from_slice(items);
    tree[..nodes.len()].copy_from_slice(nodes);
    tree[rules::OUTFIT][1] = children as u8;
    for (i, r) in rows[..items.len()].iter_mut().enumerate() {
        // Which row it was: two bytes neither step looks at.
        r[22..24].copy_from_slice(&(i as u16).to_le_bytes());
    }
    let first = tree.as_mut_ptr();
    let mut record = Record {
        head: [0; 0x10c],
        library: lib as u8,
        pad: [0; 7],
        count: items.len() as u32,
        rows: rows.as_mut_ptr(),
        middle: [0; 0x2d8 - 0x120],
        nodes: nodes.len() as u32,
        room: ROWS as u32,
        // SAFETY: within `tree`.
        blocks: std::array::from_fn(|k| unsafe { first.add(k * 16) }),
    };
    step(&mut record, CHECK);
    step(&mut record, WAYS);
    let n = (record.count as usize).min(items.len());
    // SAFETY: the rows are this function's own; the steps only shorten the list.
    let now = |k: usize| unsafe { record.rows.add(k).read() };
    let once: Vec<u32> = (0..n).map(|k| word(&now(k), 8)).collect();
    step(&mut record, WAYS);
    let now = |k: usize| unsafe { record.rows.add(k).read() };
    let mut out = Finished { rows: Vec::with_capacity(n), nude: false };
    for (k, once) in once.into_iter().enumerate() {
        let r = now(k);
        let (at, twice) = (u16::from_le_bytes([r[22], r[23]]) as usize, word(&r, 8));
        if at >= items.len() || word(&r, 0) != word(&items[at], 0) {
            return None;
        }
        out.nude |= LOWER_BODY.contains(&word(&r, 12)) && (once != HIDDEN || twice != HIDDEN);
        out.rows.push((at, once, twice));
    }
    Some(out)
}

#[cfg(not(test))]
fn step(record: &mut Record, at: usize) {
    // SAFETY: the game's own routines (their code is checked before any hook is placed), called on
    // a whole copy in the thread and at the place where the game runs them a moment later.
    let f: unsafe extern "C" fn(*mut Record) = unsafe { std::mem::transmute(super::super::super::at(at)) };
    unsafe { f(record) };
}

/// The same two steps for the tests, without the game: the check by rules.rs, and the ways by
/// what `passes` knows (nothing changes when it knows nothing).
#[cfg(test)]
fn step(record: &mut Record, at: usize) {
    let n = record.count as usize;
    let rows = unsafe { std::slice::from_raw_parts_mut(record.rows, n) };
    if at == WAYS {
        return passes::pass(rows);
    }
    let nodes = unsafe { std::slice::from_raw_parts(record.blocks[0], record.nodes as usize) };
    let leaves = rules::leaves(nodes, n, nodes[rules::OUTFIT][1] as usize).unwrap();
    let pieces: Vec<rules::Piece> =
        rows.iter().zip(&leaves).enumerate().map(|(at, (r, l))| rules::Piece { kind: rules::kind_of_row(0, r), at, group: l.group }).collect();
    let on = rules::lists().stay(&pieces);
    let mut k = 0;
    for i in 0..n {
        if on[i] {
            rows[k] = rows[i];
            k += 1;
        }
    }
    record.count = k as u32;
}

/// The game's way pass, replayed (it gave the way of 7,577 of 7,577 recorded pieces). Its data is
/// 6 MB of the game's own records, so it is only read when WAYPASS_BIN names it.
#[cfg(test)]
pub(super) mod passes {
    use super::*;
    #[derive(Default)]
    struct Way {
        rank: u32,
        gives: Box<[u32]>,
        turns: Box<[(u32, u32)]>,
    }
    type Known = HashMap<(u32, u32), Way>;
    static KNOWN: LazyLock<Option<Known>> = LazyLock::new(|| {
        let b = std::fs::read(std::env::var_os("WAYPASS_BIN")?).unwrap();
        let mut at = 4;
        let mut next = || {
            at += 4;
            word(&b, at - 4)
        };
        let n = word(&b, 0);
        Some(
            (0..n)
                .map(|_| {
                    let key = (next(), next());
                    let (rank, g, t) = (next(), next(), next());
                    (key, Way { rank, gives: (0..g).map(|_| next()).collect(), turns: (0..t).map(|_| (next(), next())).collect() })
                })
                .collect(),
        )
    });
    pub(super) fn pass(rows: &mut [Item]) {
        let Some(known) = KNOWN.as_ref() else { return };
        let none = Way::default();
        let of = |r: &Item| known.get(&(word(r, 0), word(r, 8))).unwrap_or(&none);
        let mut order: Vec<usize> = (0..rows.len()).collect();
        order.sort_by_key(|&k| std::cmp::Reverse(of(&rows[k]).rank));
        let mut gives: Vec<u32> = Vec::new();
        for &k in &order {
            for &t in &of(&rows[k]).gives {
                if !gives.contains(&t) {
                    gives.push(t);
                }
            }
        }
        for r in rows {
            let turns = &of(r).turns;
            let turn = |t: u32| turns.iter().find(|x| x.0 == t).map_or(t, |x| x.1);
            if let Some(w) = gives.iter().map(|&t| turn(t)).find(|&w| known.contains_key(&(word(r, 0), w))) {
                r[8..12].copy_from_slice(&w.to_le_bytes());
            }
        }
    }
}
