#[cfg(test)]
mod tests {
    use super::*;

    fn key(r: &[u8]) -> u64 {
        u64::from_le_bytes(r[..8].try_into().unwrap())
    }
    #[test]
    fn separate_categories() {
        let mut seen = 0;
        for row in include_bytes!("exposure.bin").chunks_exact(8) {
            let id = word(row, 0);
            let b = word(row, 4) as usize;
            seen |= b;
            assert_eq!(restrictions(id, 1) | restrictions(id, 2), b);
            assert_eq!(restrictions(id, 1) & restrictions(id, 2), 0);
        }
        // The legacy table has the 20 region bits only (no underwear levels).
        assert_eq!(seen, 0xfffff);
        assert_eq!(restrictions(0xd67acc2d, 1) & 0x17, 0x17);
        assert_eq!(restrictions(0x1fd29117, 1), 16);
        assert_eq!(restrictions(0x8241e9c0, 1), 31);
    }
    #[test]
    fn policy_integrity() {
        for (name, table, row) in [
            ("exposure", &include_bytes!("exposure.bin")[..], 8),
            ("groups", &include_bytes!("groups.bin")[..], 12),
        ] {
            assert_eq!(table.len() % row, 0, "{name}");
            let sorted = table.chunks_exact(row).map(|r| word(r, 0)).collect::<Vec<_>>();
            assert!(sorted.windows(2).all(|w| w[0] < w[1]), "{name}");
        }
        assert_eq!(MODELS.len() % 9, 0);
        for m in MODELS.chunks_exact(9) {
            if matches!(key(m), 0x95460bfdb3907738 | 0xf2e14bd4fcebb54f) {
                assert_eq!(m[8] & 7, 1);
            }
            assert!(matches!(m[8] & 3, 1 | 2));
        }
    }
}

#[cfg(test)]
#[test]
fn returns_do_not_touch_the_request() {
    let mut f = [0u64; 60];
    let mut request = [0u32; 3];
    request[0] = 0xaea1125f;
    request[1] = 0xc69c3887;
    request[2] = 0xff010404;
    for accepted in [0u64, 1, 0, 1] {
        // Saved entry RSP is 0x148 bytes above the common epilogue RSP.
        f[6] = accepted;
        let start = 0x148 / 8;
        f[start + 4] = request.as_ptr() as u64;
        f[start + 5] = 0x12345678;
        let original = f;
        let old = if accepted == 0 { &REJECTED } else { &ACCEPTED };
        let prior = old.load(Relaxed);
        unsafe {
            observe(&*f.as_ptr().add(start).cast::<Regs>());
            returned(f.as_mut_ptr().cast(), 0, 0);
            returned(f.as_mut_ptr().cast(), 0, 0);
        }
        assert_eq!(old.load(Relaxed), prior + 1);
        assert_eq!(f, original);
        assert_eq!(request, [0xaea1125f, 0xc69c3887, 0xff010404]);
    }
}
#[cfg(test)]
#[test]
fn correct_game_gender() {
    let kind = KINDS[&0xf2e14bd4fcebb54f];
    assert_eq!(kind & 3, 1);
    for id in [0xc59e6f31, 0x96091007, 0x7a9d5930] {
        assert_eq!(restrictions(id, kind) & (16 | 8 | 4), 16 | 8 | 4);
        assert_ne!(restrictions(id, kind) & 0x10ef, 0);
    }
    assert_eq!(restrictions(0xc59e6f31, 2), 0);
}

#[cfg(test)]
#[test]
fn player_presets() {
    let idx = Index::new();
    let id = 0x2f6863dd;
    let a = idx.sources[&(0xd67acc2d, id)];
    assert_eq!(a.kind & 3, 1);
    assert_eq!(a.bits, 31);
    assert_eq!(idx.sources[&(0x3ba7edf3, id)].kind & 3, 2);
}
