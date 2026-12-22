//! What is particular about some characters: the protagonists' own clothes, men the game shows
//! without anything on.
use super::*;
pub(super) fn needs_briefs(kind: u8, set: u32, mask: usize) -> bool {
    kind & 3 == 2
        && mask & 0x1600 == 4096
        && include_bytes!("bare165.bin")
            .chunks_exact(4)
            .any(|b| word(b, 0) == set)
}

// ------------------------------------------------------------------ the story protagonists
// Lucia and Jason keep their own look: a blocked piece of theirs is replaced from their own
// wardrobe (the same ladder, the same setting), never by a street character's garment while
// one of theirs is allowed. Their pieces come by one of their own presets (stock.rs).
const PLAYERS: [(u64, u32); 2] = [
    (0x6b13_b6b4_3f95_9856, 0xe472_b687), // Lucia
    (0xfbf1_dae4_1545_b75d, 0xae24_49ef), // Jason
];
struct Own {
    /// (item, set) of every top and bottom in the player's presets.
    pieces: Vec<(u32, u32)>,
    /// (item, set) of the player's own bras and briefs, for when the game shows them naked.
    underwear: Vec<(u32, u32)>,
    /// Bras and briefs no other character has: they tell whose composed outfit it is.
    marks: Vec<u32>,
    /// A preset of theirs: loading it brings their whole wardrobe.
    preset: Option<stock::Preset>,
}
static OWN: LazyLock<[Own; 2]> = LazyLock::new(|| {
    let mut player = 0u8;
    PLAYERS.map(|(key, filing)| {
        let mut own = Own {
            pieces: Vec::new(),
            underwear: Vec::new(),
            marks: Vec::new(),
            preset: None,
        };
        for r in include_bytes!("underwear.bin").chunks_exact(10).filter(|r| r[8] == player) {
            let (set, item) = (word(r, 0), word(r, 4));
            if r[9] & 1 != 0 && !own.underwear.iter().any(|u| u.0 == item) {
                own.underwear.push((item, set));
            }
            if r[9] & 2 != 0 && !own.marks.contains(&item) {
                own.marks.push(item);
            }
        }
        player += 1;
        for r in include_bytes!("catalog165.bin").chunks_exact(21) {
            if u64::from_le_bytes(r[..8].try_into().unwrap()) != key || word(r, 8) != filing {
                continue;
            }
            let (id, set) = (word(r, 12), word(r, 16));
            own.preset.get_or_insert(stock::Preset { key, filing, id, set });
            if let Some(p) = group(set) {
                for item in [p.top, p.bottom] {
                    if item != 0 && !own.pieces.contains(&(item, set)) {
                        own.pieces.push((item, set));
                    }
                }
            }
        }
        own
    })
});
/// Which protagonist an outfit belongs to: by its wardrobe when indexed, else (composed and
/// story looks) by wearing a garment only that protagonist's wardrobe has.
pub(super) fn player_of(filing: u32, worn: &[u32]) -> Option<usize> {
    if let Some(i) = PLAYERS.iter().position(|p| p.1 == filing) {
        return Some(i);
    }
    if filing != 0 {
        return None;
    }
    let mut hit = None;
    for (i, own) in OWN.iter().enumerate() {
        if worn.iter().any(|w| own.marks.contains(w) || own.pieces.iter().any(|p| p.0 == *w)) {
            if hit.is_some() {
                return None;
            }
            hit = Some(i);
        }
    }
    hit
}
/// The protagonist's own garments as replacement candidates: (item, type, owner set).
pub(super) fn own_pieces(player: usize) -> Vec<(u32, u32, u32)> {
    OWN[player]
        .pieces
        .iter()
        .map(|&(item, set)| (item, 0x44e2_1c90, set))
        .collect()
}
/// The protagonist's own bras and briefs: (item, type, owner set).
pub(super) fn own_underwear(player: usize) -> Vec<(u32, u32, u32)> {
    OWN[player].underwear.iter().map(|&(item, set)| (item, 0x44e2_1c90, set)).collect()
}
/// The preset that brings a protagonist's own wardrobe.
pub(super) fn own_wardrobe(player: usize) -> Option<stock::Preset> {
    OWN.get(player)?.preset
}
/// The pieces of their own that they may be given, by their wardrobe.
pub(super) fn own_items(filing: u32) -> impl Iterator<Item = u32> {
    let own = PLAYERS.iter().position(|p| p.1 == filing).map(|i| &OWN[i]);
    own.into_iter().flat_map(|o| o.pieces.iter().chain(&o.underwear).map(|x| x.0))
}
