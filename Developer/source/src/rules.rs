//! Which pieces the game lets stay on one person: its own check, asked before it runs.
//!
//! Right after an outfit's list of pieces is resolved, the game goes over it from the last piece
//! to the first (0x2791bb0). Every piece counts as a kind: the one given by the way it is worn,
//! else its category. A piece whose kind is on the list of a piece that stayed is taken off;
//! the lists of the ones that stay add up. So of two that do not go together the later one stays,
//! whatever their colours or models. A piece locked to its group (an inner outfit made to be worn
//! whole) takes all of that group with it. Seen in game 2026-12-22 and 23: 4,049 people in replaced
//! clothes and 1,578 outfits before and after the check, every piece as this says.
//!
//! The lists are the game's own table, read while it runs. kinds.bin: the kinds of the garments,
//! also of those not in memory yet (Catalog\tools\compat\build_kinds.py).
use super::*;
use std::sync::{Arc, RwLock};

static KINDS: &[u8] = include_bytes!("kinds.bin");

/// The kind of a garment worn this way; 0 when not known.
pub(super) fn kind(item: u32, way: u32) -> u32 {
    let n = word(KINDS, 0) as usize;
    let ways = &KINDS[8 + n * 8..];
    let m = word(KINDS, 4 + n * 8) as usize;
    let at = search(m, |i| (word(ways, i * 12), word(ways, i * 12 + 4)).cmp(&(item, way)));
    if let Some(i) = at {
        return word(ways, i * 12 + 8);
    }
    search(n, |i| word(KINDS, 4 + i * 8).cmp(&item)).map_or(0, |i| word(KINDS, 8 + i * 8))
}
fn search(n: usize, order: impl Fn(usize) -> std::cmp::Ordering) -> Option<usize> {
    let (mut lo, mut hi) = (0, n);
    while lo < hi {
        let mid = (lo + hi) / 2;
        match order(mid) {
            std::cmp::Ordering::Equal => return Some(mid),
            std::cmp::Ordering::Less => lo = mid + 1,
            std::cmp::Ordering::Greater => hi = mid,
        }
    }
    None
}

/// A piece as the game's check sees it.
#[derive(Clone, Copy, Debug, PartialEq)]
pub(super) struct Piece {
    pub kind: u32,
    /// Its row in the outfit's list; what the mod gives comes after all the others.
    pub at: usize,
    /// Locked to its group: the rows (from, to) that all go when it goes.
    pub group: Option<(usize, usize)>,
}
/// Pieces that stand on their own, in order.
#[cfg(test)]
pub(super) fn alone(kinds: &[u32]) -> Vec<Piece> {
    kinds.iter().enumerate().map(|(at, &kind)| Piece { kind, at, group: None }).collect()
}

/// The groups of an outfit's tree: the game keeps it as a list of nodes, each group before its
/// members, with the number of them (byte 1); a leaf (4) names its row (byte 3). For each row its
/// node, the node of its group, and what goes with it when it is locked (byte 2, bit 1).
/// `children`: the members of the outfit itself, whose number is not written in its node yet.
pub(super) struct Leaf {
    pub node: usize,
    pub parent: usize,
    pub group: Option<(usize, usize)>,
}
/// The outfit's own node; the one before it is the character's record.
pub(super) const OUTFIT: usize = 1;
/// None: not a whole tree, or its rows are not in order.
pub(super) fn leaves(nodes: &[[u8; 8]], rows: usize, children: usize) -> Option<Vec<Leaf>> {
    struct Group {
        node: usize,
        above: usize,
        left: usize,
        rows: (usize, usize),
    }
    let mut out: Vec<Leaf> = Vec::with_capacity(rows);
    let mut groups = vec![Group { node: OUTFIT, above: 0, left: children, rows: (0, usize::MAX) }];
    let mut open = vec![0usize];
    if nodes.len() <= OUTFIT || nodes[OUTFIT][0] != 3 {
        return None;
    }
    let mut member_of = Vec::with_capacity(rows);
    for (i, x) in nodes.iter().enumerate().skip(OUTFIT + 1) {
        while open.last().is_some_and(|&g| groups[g].left == 0) {
            let g = open.pop()?;
            groups[g].rows.1 = out.len();
        }
        let above = *open.last()?;
        groups[above].left -= 1;
        match x[0] {
            4 if x[3] as usize == out.len() => {
                member_of.push(above);
                out.push(Leaf { node: i, parent: groups[above].node, group: None });
            }
            3 => {
                open.push(groups.len());
                groups.push(Group { node: i, above, left: x[1] as usize, rows: (out.len(), out.len()) });
            }
            _ => return None,
        }
    }
    while let Some(g) = open.pop() {
        if groups[g].left != 0 {
            return None;
        }
        if g != 0 {
            groups[g].rows.1 = out.len();
        }
    }
    if out.len() != rows {
        return None;
    }
    for (leaf, &g) in out.iter_mut().zip(&member_of) {
        if nodes[leaf.node][2] & 2 != 0 {
            // A locked group goes with the one it is in. The outfit itself: everything goes,
            // what the mod gives too.
            let mut g = g;
            while g != 0 && nodes[groups[g].node][2] & 2 != 0 {
                g = groups[g].above;
            }
            leaf.group = Some(if g == 0 { (0, usize::MAX) } else { groups[g].rows });
        }
    }
    Some(out)
}

/// For every kind, the kinds that do not stay on with it.
#[derive(Default)]
pub(super) struct Lists(HashMap<u32, Box<[u32]>>);
impl Lists {
    fn of(&self, kind: u32) -> &[u32] {
        self.0.get(&kind).map_or(&[], |l| l)
    }
    /// Which pieces stay on, in the outfit's order. A piece of no kind (0) is passed over by the
    /// game: it takes nothing off, and only goes with a group.
    pub fn stay(&self, pieces: &[Piece]) -> Vec<bool> {
        let mut on = vec![true; pieces.len()];
        let mut lists: Vec<&[u32]> = Vec::with_capacity(pieces.len());
        for i in (0..pieces.len()).rev() {
            let p = &pieces[i];
            if p.kind == 0 || !on[i] {
                continue;
            }
            if lists.iter().any(|l| l.contains(&p.kind)) {
                on[i] = false;
                if let Some((from, to)) = p.group {
                    pieces.iter().zip(&mut on).filter(|(q, _)| (from..to).contains(&q.at)).for_each(|(_, o)| *o = false);
                }
            } else if !self.of(p.kind).is_empty() {
                lists.push(self.of(p.kind));
            }
        }
        on
    }
    /// Whether the two do not stay on together (the game's lists always name each other).
    #[cfg(test)]
    pub fn apart(&self, a: u32, b: u32) -> bool {
        self.of(a).contains(&b) || self.of(b).contains(&a)
    }
}

/// The game's table: rows of 40 bytes, kind +0, count +0x14, list +0x18.
#[cfg(not(test))]
const TABLE: usize = 0x0ab5_67f8;
#[cfg(not(test))]
const COUNT: usize = 0x0ab5_6800;
type Known = (usize, u32, Arc<Lists>);
static LISTS: RwLock<Option<Known>> = RwLock::new(None);

/// The game's lists; read once, and again only if the game loads another table. When they cannot
/// be read, the ones this version of the game has.
pub(super) fn lists() -> Arc<Lists> {
    static STORED: LazyLock<Arc<Lists>> = LazyLock::new(|| Arc::new(stored()));
    let Some((table, n)) = source() else { return STORED.clone() };
    if let Some(k) = LISTS.read().ok().and_then(|l| l.as_ref().filter(|k| (k.0, k.1) == (table, n)).map(|k| k.2.clone())) {
        return k;
    }
    let live = read(table, n).map(Arc::new);
    crate::log(&format!("what is worn together: {n} kinds, {}", if live.is_some() { "the game's own table" } else { "the stored table: the game's could not be read" }));
    let lists = live.unwrap_or_else(|| STORED.clone());
    if let Ok(mut l) = LISTS.write() {
        *l = Some((table, n, lists.clone()));
    }
    lists
}
#[cfg(not(test))]
fn source() -> Option<(usize, u32)> {
    let table = mem::u64(super::super::at(TABLE))? as usize;
    let n = mem::u32(super::super::at(COUNT))? & 0xffff;
    (table >= 0x1_0000 && n != 0).then_some((table, n))
}
#[cfg(not(test))]
fn read(table: usize, n: u32) -> Option<Lists> {
    let mut rows = vec![0u8; n as usize * 40];
    if !mem::bytes(table, &mut rows) {
        return None;
    }
    let mut out = HashMap::with_capacity(n as usize);
    let mut before = 0;
    for r in rows.chunks_exact(40) {
        let (kind, len) = (word(r, 0), word(r, 0x14) as usize);
        // Sorted by kind, short lists: anything else is not this table.
        if kind < before || len > 4096 {
            return None;
        }
        before = kind;
        let mut list = vec![0u8; len * 4];
        if len != 0 && !mem::bytes(u64::from_le_bytes(r[0x18..0x20].try_into().ok()?) as usize, &mut list) {
            return None;
        }
        out.insert(kind, list.chunks_exact(4).map(|b| word(b, 0)).collect());
    }
    Some(Lists(out))
}
#[cfg(test)]
fn source() -> Option<(usize, u32)> {
    None
}
#[cfg(test)]
fn read(_: usize, _: u32) -> Option<Lists> {
    None
}
/// conflicts.bin: the table as the running game had it (2026-12-22, build 1.0.2.1).
fn stored() -> Lists {
    let b = include_bytes!("conflicts.bin");
    let mut at = 4;
    let mut out = HashMap::new();
    for _ in 0..word(b, 0) {
        let n = word(b, at + 4) as usize;
        out.insert(word(b, at), (0..n).map(|i| word(b, at + 8 + i * 4)).collect());
        at += 8 + n * 4;
    }
    Lists(out)
}

/// The game's own routine for the kind a way of wearing gives a piece that is in memory:
/// `fn(out, library, item, way)`; it writes 0 when the way gives none.
pub(super) const KIND_OF: usize = 0x03e4_9490;
pub(super) const KIND_OF_CODE: [u8; 12] = [0x48, 0x83, 0xec, 0x28, 0xc7, 0x44, 0x24, 0x20, 0x74, 0xbd, 0xa5, 0xd4];
/// The kind of a resolved row exactly as the check that follows takes it.
pub(super) fn kind_of_row(lib: u32, row: &[u8]) -> u32 {
    let (item, way, category) = (word(row, 0), word(row, 4), word(row, 12));
    if category == 0 {
        return 0;
    }
    #[cfg(not(test))]
    let own = {
        let mut out = 0u32;
        // SAFETY: the game's own routine (its code is checked before any hook is placed), called
        // where the game calls it itself a moment later, with the row's own item and way.
        let of: unsafe extern "C" fn(*mut u32, u32, u32, u32) = unsafe { std::mem::transmute(super::super::at(KIND_OF)) };
        unsafe { of(&mut out, lib, item, word(row, 8)) };
        let _ = way;
        out
    };
    #[cfg(test)]
    let own = {
        let _ = lib;
        kind(item, way)
    };
    if own == 0 { category } else { own }
}

#[cfg(test)]
pub(super) mod tests {
    use super::*;
    #[test]
    fn the_later_of_two_that_do_not_go_together_stays() {
        let l = lists();
        // A slip dress way of a tank top and a pair of trousers, as seen in game.
        let (a, b) = (0x09038e72, 0x1d4c528a);
        assert!(l.apart(a, b));
        assert_eq!(l.stay(&alone(&[a, b])), [false, true]);
        assert_eq!(l.stay(&alone(&[b, a])), [false, true]);
        assert_eq!(l.stay(&alone(&[a, 0, a])), [false, true, true], "two of one kind: the last");
        // A piece that is itself taken off takes nothing off.
        let c = *l.of(a).iter().find(|k| **k != a && !l.apart(**k, b)).unwrap();
        assert_eq!(l.stay(&alone(&[c, a, b]))[1..], [false, true]);
        assert_eq!(l.stay(&alone(&[c, a, b]))[0], !l.apart(c, b));
        // Locked to a group (rows 0 to 2): all of it goes, and what went takes nothing off.
        let mut group = alone(&[0, a, c, b]);
        group[1].group = Some((0, 3));
        assert_eq!(l.stay(&group), [false, false, false, true]);
        assert!(l.0.iter().all(|(k, v)| v.iter().all(|o| l.0.get(o).is_none_or(|w| w.contains(k)))), "always both ways");
    }
    /// Recorded in game 2026-12-23: a tank top and overalls in an inner group, locked to it.
    pub(crate) const RECORDED: &str = "2:1:0:0:d257fb05 3:9:0:0:d257fb05 3:2:0:1:477dca7a 4:0:2:0:1489db07 4:0:2:1:40fc28f9 4:0:0:2:69a9840e 4:0:4:3:606ab26e 4:0:4:4:614a8cef 4:0:0:5:ae64c524 4:0:0:6:95e928cb 3:f:0:2:05808f9f 3:4:0:3:f45f7773 4:0:4:7:66303289 4:0:4:8:81f591a9 4:0:4:9:adb206b7 4:0:4:a:9a20772d 3:2:0:4:afec3f81 4:0:4:b:806b7d17 4:0:4:c:2d338191 4:0:4:d:38962dd6 4:0:4:e:da351b96 4:0:4:f:c9646f45 4:0:4:10:441fa8d1 4:0:4:11:82384cd1 4:0:4:12:ddc14f38 4:0:4:13:4abd4ea3 4:0:4:14:363897d8 4:0:4:15:ac0ee7d7 4:0:4:16:86e05e94 4:0:4:17:72c83830 4:0:4:18:72220026 3:c:0:5:d915aece 4:0:4:19:e50b1137 4:0:4:1a:e2cf81e3 4:0:4:1b:78dbdd55 4:0:4:1c:1959e557 4:0:4:1d:a58d2940 4:0:4:1e:e98904df 4:0:4:1f:75d96b01 4:0:4:20:ca9a0cef 4:0:4:21:ba26c63b 4:0:4:22:e180d739 4:0:4:23:03ff7512 4:0:4:24:53f9a174 4:0:4:25:10f8fbb0 4:0:4:26:9c03deee";
    pub(crate) fn recorded() -> Vec<[u8; 8]> {
        let hex = |s: &str| u32::from_str_radix(s, 16).unwrap();
        RECORDED
            .split(' ')
            .map(|n| {
                let p: Vec<u32> = n.split(':').map(hex).collect();
                let id = p[4].to_le_bytes();
                [p[0] as u8, p[1] as u8, p[2] as u8, p[3] as u8, id[0], id[1], id[2], id[3]]
            })
            .collect()
    }
    #[test]
    fn the_groups_of_a_recorded_outfit() {
        let nodes = recorded();
        let l = leaves(&nodes, 39, 9).expect("a whole tree");
        assert_eq!((l[0].parent, l[1].parent, l[0].group, l[1].group), (2, 2, Some((0, 2)), Some((0, 2))));
        assert_eq!((l[2].parent, l[2].group, l[38].parent), (OUTFIT, None, OUTFIT));
        // The face, inside the body.
        assert_eq!(nodes[l[7].parent][4..], 0xf45f_7773u32.to_le_bytes());
        assert_eq!(nodes[l[13].parent][4..], 0x0580_8f9fu32.to_le_bytes());
        // One member too few or too many: not a whole tree.
        assert!(leaves(&nodes, 39, 8).is_none() && leaves(&nodes, 39, 10).is_none() && leaves(&nodes, 38, 9).is_none());
        // Locked to the outfit itself: everything goes, what is given too.
        let mut own = nodes.clone();
        own[5][2] |= 2;
        assert_eq!(leaves(&own, 39, 9).unwrap()[2].group, Some((0, usize::MAX)));
    }
    #[test]
    fn every_garment_that_can_be_given_has_a_kind() {
        let l = lists();
        for sex in [1, 2] {
            for s in stock::shelf_for_tests(sex) {
                assert!(l.0.contains_key(&kind(s.garment.item, s.ty)), "{:08x}", s.garment.item);
            }
        }
        // The way changes the kind, and with it what the garment goes with.
        assert_eq!((kind(0x2460a571, 0x44e21c90), kind(0x2460a571, 0xfb4bee45)), (0xdf53b6d5, 0x09038e72));
    }
}
