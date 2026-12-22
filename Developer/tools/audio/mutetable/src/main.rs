//! Builds the speech mute table (read-only on the game files).
//! mutetable <spans.csv> <out.bin> <jobs.csv>...
//!   jobs.csv rows: src,awc_off_hex,idx,samples (A audio.rpf, S story000 lines, C and R the
//!   channels of the cutscenes of story000 and story000_restofworld)
//!   spans.csv rows: src:off:idx,first_packet,last_packet,cats   (packets are 20 ms)
//! out.bin: b"MUTE" u32 version=1 u32 n, then n x u64 keys (sorted), then n x u32 meta
//!   meta = skip | count << 8 | cats << 16; on the trigger packet, skip `skip` packets
//!   (the trigger itself counts as packet 0) and replace the next `count`.
use std::collections::HashMap;
use std::fs::File;
use std::io::{BufRead, BufReader, Write};

const ARCH_A: &str = r"C:\Game\audio.rpf";
const ARCH_S: &str = r"C:\Game\pack\story000\story000.rpf";
const ARCH_R: &str = r"C:\Game\pack\story000_restofworld\story000_restofworld.rpf";

pub fn fnv(b: &[u8]) -> u64 {
    let mut h: u64 = 0xcbf2_9ce4_8422_2325;
    for &x in b { h ^= x as u64; h = h.wrapping_mul(0x100_0000_01b3); }
    h
}
fn u16a(d: &[u8], o: usize) -> u16 { u16::from_le_bytes([d[o], d[o + 1]]) }
fn u32a(d: &[u8], o: usize) -> u32 { u32::from_le_bytes(d[o..o + 4].try_into().unwrap()) }
fn u64a(d: &[u8], o: usize) -> u64 { u64::from_le_bytes(d[o..o + 8].try_into().unwrap()) }

/// The data chunk (tag 0x55) of stream `idx` in the AWC at `base`.
fn data_chunk(m: &[u8], base: usize, idx: usize) -> Option<&[u8]> { chunk(m, base, idx, 0x55) }
fn chunk(m: &[u8], base: usize, idx: usize, tag: u64) -> Option<&[u8]> {
    if &m[base..base + 4] != b"ADAT" { return None; }
    let flags = u16a(m, base + 6) as u32;
    let ns = u32a(m, base + 8) as usize;
    let mut p = base + 16;
    if flags & 0x40 != 0 { p += 4; }
    if flags & 1 != 0 { p += 2 * ns; }
    if flags & 0x20 != 0 { p += 4 + 4 * ns; }
    let info: Vec<u32> = (0..ns).map(|i| u32a(m, p + 4 * i)).collect();
    p += 4 * ns;
    for (i, v) in info.iter().enumerate() {
        let cc = (v >> 29) as usize;
        for _ in 0..cc {
            let q = u64a(m, p); p += 8;
            if i == idx && (q >> 56) == tag {
                let size = ((q >> 28) & 0xFFF_FFFF) as usize; let off = (q & 0xFFF_FFFF) as usize;
                return Some(&m[base + off..base + off + size]);
            }
        }
    }
    None
}
/// Opus packets of a data chunk: 2048-byte blocks of {u16 len, packet}*.
fn packets(d: &[u8]) -> Vec<&[u8]> {
    let mut v = Vec::new();
    for b in d.chunks(2048) {
        let mut p = 0;
        while p + 2 <= b.len() {
            let l = u16a(b, p) as usize;
            if l == 0 || p + 2 + l > b.len() { break; }
            v.push(&b[p + 2..p + 2 + l]); p += 2 + l;
        }
    }
    v
}

/// Packets of channel `ch` of a streamed AWC (streamformat 0x48): blocks of `bs` bytes, each a
/// header (24 bytes per channel + seek tables, page aligned) and then each channel's pages.
fn channel_packets(m: &[u8], base: usize, ch: usize) -> Vec<&[u8]> {
    let (Some(sf), Some(d)) = (chunk(m, base, 0, 0x48), chunk(m, base, 0, 0x55)) else { return vec![] };
    let (nb, bs, nch) = (u32a(sf, 0) as usize, u32a(sf, 4) as usize, u32a(sf, 8) as usize);
    if ch >= nch { return vec![]; }
    let mut v = Vec::new();
    for b in 0..nb {
        let at = b * bs;
        if at + 24 * nch > d.len() { break; }
        let cnt: Vec<usize> = (0..nch).map(|c| u32a(d, at + 24 * c + 4) as usize).collect();
        let hdr = (24 * nch + 4 * cnt.iter().sum::<usize>() + 2047) / 2048 * 2048;
        let start = at + hdr + 2048 * cnt[..ch].iter().sum::<usize>();
        let end = (start + 2048 * cnt[ch]).min(d.len());
        if start < end { v.extend(packets(&d[start..end])); }
    }
    v
}

/// How far before its word a trigger can be, and how far apart two words can be muted as one.
const REACH: usize = 255;
const JOIN: usize = 50;
fn meta(t: usize, s: usize, e: usize, cats: u8) -> u32 {
    (s - t) as u32 | ((e - s + 1).min(255) as u32) << 8 | (cats as u32) << 16
}
/// A mild word gives way to any other kind.
const MILD: u8 = 4;
fn grave(cats: u8) -> u8 { (cats & !MILD != 0) as u8 }
/// The words of one clip, overlapping and adjacent ones made one.
fn merged(spans: &[(usize, usize, u8)], packets: usize) -> Vec<(usize, usize, u8)> {
    let mut sp = spans.to_vec(); sp.sort();
    let mut merged: Vec<(usize, usize, u8)> = Vec::new();
    for s in sp {
        if let Some(&(_, end, cats)) = merged.last() {
            if s.0 <= end + 1 {
                // Words of different kinds stay apart (a mild word next to a strong one is
                // muted only by its own filter): the later one starts after the earlier.
                // Where they overlap, the graver one is muted whole.
                if s.2 != cats && s.1 > end {
                    let last = merged.last_mut().unwrap();
                    if grave(s.2) <= grave(cats) { merged.push((end + 1, s.1, s.2)); }
                    else if s.0 > last.0 { last.1 = s.0 - 1; merged.push(s); }
                    else { *last = (s.0, s.1, s.2 | cats); }
                    continue;
                }
                let last = merged.last_mut().unwrap();
                last.1 = last.1.max(s.1); last.2 |= s.2; continue;
            }
        }
        merged.push(s);
    }
    merged.into_iter().map(|(s, e, c)| (s, e.min(packets.saturating_sub(1)), c)).filter(|w| w.0 <= w.1).collect()
}
/// Plays every clip against the table as the mod does, with every filter on and with each alone,
/// and tells the words that stay audible, whole or in part.
fn replay(table: &[(u64, u32)], clips: &[(String, Vec<u64>)], spans: &HashMap<String, Vec<(usize, usize, u8)>>) {
    let table: HashMap<u64, u32> = table.iter().copied().collect();
    for bits in [31u32, 1, 2, 4, 8, 16] {
        let (mut words, mut whole, mut part, mut none, mut outside) = (0, 0, 0, 0, 0);
        for (key, hs) in clips {
            let (mut skip, mut count) = (0, 0);
            let muted: Vec<bool> = hs.iter().map(|h| {
                if let Some(e) = table.get(h).filter(|&e| e >> 16 & bits != 0) { (skip, count) = (e & 0xff, e >> 8 & 0xff); }
                if count == 0 { skip = 0; return false; }
                if skip > 0 { skip -= 1; return false; }
                count -= 1; true
            }).collect();
            let mut word = vec![false; hs.len()];
            for &(s, e, cats) in &spans[key] {
                if cats as u32 & bits == 0 || s >= hs.len() { continue; }
                let e = e.min(hs.len() - 1);
                words += 1; word[s..=e].fill(true);
                let n = muted[s..=e].iter().filter(|&&m| m).count();
                match n { _ if n == e - s + 1 => whole += 1, 0 => none += 1, _ => part += 1 }
                if n < e - s + 1 { println!("bits {bits}: {key} {s}..{e} cats {cats}: {n} of {} packets", e - s + 1); }
            }
            outside += muted.iter().zip(&word).filter(|(&m, &w)| m && !w).count();
        }
        eprintln!("replay with bits {bits}: {words} words, whole {whole}, part {part}, not at all {none}; {outside} packets outside them muted");
    }
}

fn main() {
    let mut a: Vec<String> = std::env::args().collect();
    // scene mode: mutetable scene <events.csv> <out.bin> <jobs.csv>...
    //   events rows: src:off:idx,first_packet,last_packet,cats,wlv,mlv
    let scene = a.get(1).map_or(false, |x| x == "scene");
    if scene { a.remove(1); }
    let mut events: HashMap<String, Vec<(usize, usize, u64)>> = HashMap::new();
    let ma = unsafe { memmap2::Mmap::map(&File::open(ARCH_A).unwrap()).unwrap() };
    let ms = unsafe { memmap2::Mmap::map(&File::open(ARCH_S).unwrap()).unwrap() };
    let mr = unsafe { memmap2::Mmap::map(&File::open(ARCH_R).unwrap()).unwrap() };
    // Spans by clip.
    let mut spans: HashMap<String, Vec<(usize, usize, u8)>> = HashMap::new();
    for l in BufReader::new(File::open(&a[1]).unwrap()).lines() {
        let l = l.unwrap(); let f: Vec<&str> = l.split(',').collect();
        if f.len() < 4 { continue; }
        if scene {
            if f.len() < 6 { continue; }
            let hi = f[3].parse::<u64>().unwrap() | f[4].parse::<u64>().unwrap() << 8 | f[5].parse::<u64>().unwrap() << 16;
            events.entry(f[0].to_string()).or_default().push((f[1].parse().unwrap(), f[2].parse().unwrap(), hi));
            continue;
        }
        spans.entry(f[0].to_string()).or_default()
            .push((f[1].parse().unwrap(), f[2].parse().unwrap(), f[3].parse().unwrap()));
    }
    // Every packet hash of every clip, to keep only triggers that are unique.
    let mut all: Vec<u64> = Vec::with_capacity(100_000_000);
    let mut clips: Vec<(String, Vec<u64>)> = Vec::new();
    for j in &a[3..] {
        for l in BufReader::new(File::open(j).unwrap()).lines() {
            let l = l.unwrap(); let f: Vec<&str> = l.split(',').collect();
            let m: &[u8] = match f[0] { "A" => &ma, "R" => &mr, _ => &ms };
            let off = usize::from_str_radix(f[1], 16).unwrap(); let idx: usize = f[2].parse().unwrap();
            let pk = if f[0] == "C" || f[0] == "R" { channel_packets(m, off, idx) }
                     else { let Some(d) = data_chunk(m, off, idx) else { continue }; packets(d) };
            let hs: Vec<u64> = pk.iter().map(|p| fnv(p)).collect();
            all.extend_from_slice(&hs);
            let key = format!("{}:{}:{}", f[0], f[1], f[2]);
            if spans.contains_key(&key) || events.contains_key(&key) { clips.push((key, hs)); }
        }
        eprintln!("{}: {} packets so far", j, all.len());
    }
    all.sort_unstable();
    let count = |h: u64| -> usize {
        let lo = all.partition_point(|&x| x < h); let hi = all.partition_point(|&x| x <= h); hi - lo
    };
    if scene {
        // One trigger at most every 4 s inside a span; each re-arms the rest of the span.
        // meta = skip u16 | packets left u16 << 16 | cats << 32 | women levels << 40 | men levels << 48
        // A trigger may also be a packet shared by copies of the same scene (identical files):
        // fine as long as every copy arms the same thing, which the dedup below checks.
        let mut inside: HashMap<u64, usize> = HashMap::new();
        for (_, hs) in &clips { for h in hs { *inside.entry(*h).or_default() += 1; } }
        let ok_h = |h: u64| -> bool { let c = count(h); c == 1 || (c <= 8 && inside.get(&h).copied() == Some(c)) };
        let mut out: Vec<(u64, u64)> = Vec::new(); let (mut spans_n, mut miss) = (0, 0);
        for (key, hs) in &clips {
            for &(s, e, hi) in &events[key] {
                spans_n += 1;
                let e = e.min(hs.len().saturating_sub(1)); if s > e { continue; }
                let mut p = s; let mut got = 0;
                while p <= e {
                    let back = (p.saturating_sub(3000)..=p).rev().find(|&t| ok_h(hs[t]));
                    let fwd = (p + 1..=e.min(p + 199)).find(|&t| ok_h(hs[t]));
                    match (back, fwd) {
                        (Some(t), _) => { out.push((hs[t], (p - t) as u64 | ((e - p + 1).min(65535) as u64) << 16 | hi << 32)); got += 1; }
                        (None, Some(t)) => { out.push((hs[t], ((e - t + 1).min(65535) as u64) << 16 | hi << 32)); got += 1; }
                        _ => {}
                    }
                    p += 200;
                }
                if got == 0 { miss += 1; let w = &hs[s.saturating_sub(3000)..=e]; let mn = w.iter().map(|&h| count(h)).min().unwrap_or(0); let ins = w.iter().filter(|&&h| count(h) == mn).map(|h| inside.get(h).copied().unwrap_or(0)).max().unwrap_or(0); eprintln!("miss {} {}..{} of {} packets; rarest packet seen {} times, {} of them in scene clips", key, s, e, hs.len(), mn, ins); }
            }
        }
        out.sort_unstable(); out.dedup();
        // A hash armed differently by different copies is ambiguous: drop it.
        let mut bad = 0; let mut keep: Vec<(u64, u64)> = Vec::new();
        // Copies of one scene with slightly different narration times: the same audio, so one
        // entry serves all; take the smallest skip, the longest rest and every category.
        for g in out.chunk_by(|x, y| x.0 == y.0) {
            if g.len() > 1 { bad += 1; }
            let skip = g.iter().map(|x| x.1 & 0xffff).min().unwrap();
            let left = g.iter().map(|x| (x.1 >> 16) & 0xffff).max().unwrap();
            let hi = g.iter().fold(0, |a, x| a | x.1 >> 32);
            keep.push((g[0].0, skip | left << 16 | hi << 32));
        }
        eprintln!("triggers shared by copies (merged) {}", bad);
        let out = keep;
        let mut f = File::create(&a[2]).unwrap();
        f.write_all(b"SCNE").unwrap(); f.write_all(&1u32.to_le_bytes()).unwrap();
        f.write_all(&(out.len() as u32).to_le_bytes()).unwrap();
        for x in &out { f.write_all(&x.0.to_le_bytes()).unwrap(); }
        for x in &out { f.write_all(&x.1.to_le_bytes()).unwrap(); }
        eprintln!("scene spans {} without any trigger {} entries {}", spans_n, miss, out.len());
        return;
    }
    // The words of each clip, then a trigger for each: the closest unique packet at or before it.
    let words: Vec<Vec<(usize, usize, u8)>> = clips.iter().map(|(key, hs)| merged(&spans[key], hs.len())).collect();
    let mut out: HashMap<u64, u32> = HashMap::new();
    let mut rest: Vec<(usize, usize, Option<usize>)> = Vec::new();
    for (c, (_, hs)) in clips.iter().enumerate() {
        let mut taken = None;
        for (i, &(s, e, cats)) in words[c].iter().enumerate() {
            match (s.saturating_sub(REACH)..=s).rev().find(|&t| count(hs[t]) == 1) {
                Some(t) if taken != Some(t) => { taken = Some(t); out.insert(hs[t], meta(t, s, e, cats)); }
                t => rest.push((c, i, t)),      // none, or the one of the word before
            }
        }
    }
    let ok = out.len();
    // The others: a packet that only the copies of this recording have, all of them the same way
    // before the same word.
    let near = |c: usize, i: usize| {
        let (s, _, _) = words[c][i];
        let after = if i > 0 { words[c][i - 1].1 + 1 } else { 0 };
        (after.max(s.saturating_sub(REACH))..=s).rev()
    };
    let mut places: HashMap<u64, Vec<(usize, usize)>> = HashMap::new();
    for &(c, i, _) in &rest { for t in near(c, i) { if (2..=8).contains(&count(clips[c].1[t])) { places.entry(clips[c].1[t]).or_default(); } } }
    for (c, (_, hs)) in clips.iter().enumerate() { for (t, h) in hs.iter().enumerate() { if let Some(p) = places.get_mut(h) { p.push((c, t)); } } }
    let (mut copies, mut joined, mut late, mut lost) = (0, 0, 0, 0);
    for (c, i, shared) in rest {
        let ((key, hs), (s, e, cats)) = (&clips[c], words[c][i]);
        let same = near(c, i).find(|&t| places.get(&hs[t]).is_some_and(|p| {
            p.len() == count(hs[t]) && p.iter().all(|&(c2, t2)| words[c2].contains(&(t2 + s - t, t2 + e - t, cats)))
                && out.get(&hs[t]).is_none_or(|&m| m == meta(t, s, e, cats))
        }));
        if let Some(t) = same { out.insert(hs[t], meta(t, s, e, cats)); copies += 1; continue; }
        // The trigger of a neighbour serves both when they are of one kind and close together: they
        // are muted as one. Else the first unique packet inside the word mutes the rest of it.
        let inside = (s + 1..=e).find(|&t| count(hs[t]) == 1);
        let join = |t: usize| {
            let m = *out.get(&hs[t])?;
            let first = t + (m & 0xff) as usize;
            let (last, s) = (first + (m >> 8 & 0xff) as usize - 1, s.max(t));
            let near = first.max(s).saturating_sub(last.min(e)) <= JOIN && last.max(e) - first.min(s) < 255;
            (near && m >> 16 == cats as u32).then(|| (t, meta(t, first.min(s), last.max(e), cats)))
        };
        if let Some((t, m)) = shared.into_iter().chain(inside).find_map(join) {
            out.insert(hs[t], m); joined += 1;
            println!("joined: {key} {s}..{e} cats {cats} with its neighbour");
        } else if let Some(t) = inside.filter(|&t| !out.contains_key(&hs[t])) {
            out.insert(hs[t], meta(t, t, e, cats)); late += 1;
        } else {
            lost += 1;                          // the replay below names it
        }
    }
    let mut out: Vec<(u64, u32)> = out.into_iter().collect();
    out.sort_unstable();
    replay(&out, &clips, &spans);
    let mut f = File::create(&a[2]).unwrap();
    f.write_all(b"MUTE").unwrap(); f.write_all(&1u32.to_le_bytes()).unwrap();
    f.write_all(&(out.len() as u32).to_le_bytes()).unwrap();
    for x in &out { f.write_all(&x.0.to_le_bytes()).unwrap(); }
    for x in &out { f.write_all(&x.1.to_le_bytes()).unwrap(); }
    eprintln!("packets {} words with a trigger of their own {ok} of the copies {copies} joined {joined} from inside {late} without {lost} entries {}", all.len(), out.len());
}
