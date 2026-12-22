"""Exact word times for the flagged words: wav2vec2 CTC forced alignment around each flagged word.
Usage: align_flagged.py <shard> <nshards>   -> asr/align_<shard>.jsonl
Each line: {"k": key, "w": [[word_index, start, end, score], ...]} for every word of the aligned
windows (the flagged words and two neighbours on each side), times in seconds from clip start.
A window that cannot be aligned is left out (spans_ctc.py then keeps Whisper's times)."""
import sys, os, json, glob
D = os.path.dirname(os.path.abspath(__file__)) + '\\'
sys.path.insert(0, D)
import numpy as np

ARCH = {'A': r'C:\Game\audio.rpf',
        'S': r'C:\Game\pack\story000\story000.rpf',
        'C': r'C:\Game\pack\story000\story000.rpf'}
MARGIN = 0.4   # seconds of audio kept around the window's Whisper words


def flagged_clips():
    fn = D + 'asr\\flagged_words.jsonl'
    if os.path.exists(fn):
        for l in open(fn, encoding='utf-8'):
            r = json.loads(l)
            yield r['k'], r['w'], r['i']
        return
    yield from scan_clips()


def scan_clips():
    import spans as SP
    for fn in sorted(glob.glob(D + 'asr\\out_*.jsonl')):
        for l in open(fn, encoding='utf-8'):
            try:
                r = json.loads(l)
            except Exception:
                continue
            ws = r['w']
            toks = [SP.toks_of(w[2]) for w in ws]
            hit = [0] * len(ws)
            for i, tl in enumerate(toks):
                for t in tl:
                    hit[i] |= SP.bits_of(t)
            flat = [(i, t) for i, tl in enumerate(toks) for t in tl]
            for k in range(len(flat)):
                for p, b in SP.PHR:
                    if tuple(t for _, t in flat[k:k + len(p)]) == tuple(x.lstrip('+') for x in p):
                        for (i, _), x in zip(flat[k:k + len(p)], p):
                            if not x.startswith('+'):
                                hit[i] |= b
            for i in range(1, len(ws)):
                j = i
                while j < len(ws) and ws[j][2].startswith('-') and not ws[i - 1][2].startswith('-'): j += 1
                t = SP.toks_of(''.join(w[2] for w in ws[i - 1:j])) if j > i else []
                if t and t[-1] in SP.WORDS:
                    for x in range(i - 1, j): hit[x] |= SP.WORDS[t[-1]]
            for k in range(len(flat)):
                for p in SP.KEEP:
                    if tuple(t for _, t in flat[k:k + len(p)]) == tuple(x.lstrip('+') for x in p):
                        for (i, _), x in zip(flat[k:k + len(p)], p):
                            if not x.startswith('+'): hit[i] = 0
            if any(hit):
                yield r['k'], ws, [i for i, h in enumerate(hit) if h]


def windows(ws, idx):
    """Groups of word indices to align together: each flagged word with 2 neighbours a side."""
    out = []
    for i in idx:
        a, b = max(0, i - 2), min(len(ws) - 1, i + 2)
        if out and a <= out[-1][1] + 1:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


_m = {}


def audio(key):
    import awc, opusdec
    src, off, idx = key.split(':')
    if src not in _m:
        _m[src] = awc.open_arch(ARCH[src])
    m = _m[src]
    if src == 'C':
        import decode_streamed as DS
        pk = DS.channel_packets(m, awc.parse(m, int(off, 16)), int(idx))
    else:
        pk = opusdec.stream_packets(m, int(off, 16), int(idx))
    x, _ = opusdec.decode_packets(pk)
    return opusdec.to16k(x)


def prep():
    with open(D + 'asr\\flagged_words.jsonl', 'w', encoding='utf-8') as f:
        for k, ws, idx in scan_clips():
            f.write(json.dumps({'k': k, 'w': ws, 'i': idx}) + '\n')


def main():
    if sys.argv[1] == 'prep':
        return prep()
    shard, nsh = int(sys.argv[1]), int(sys.argv[2])
    import torch, torchaudio
    import torchaudio.functional as F
    torch.set_num_threads(int(os.environ.get('THREADS', '4')))
    bundle = torchaudio.pipelines.WAV2VEC2_ASR_BASE_960H
    model = bundle.get_model().eval()
    lid = {c: i for i, c in enumerate(bundle.get_labels())}
    out_fn = D + 'asr\\align_%d.jsonl' % shard
    # Clips already aligned, with the words their windows covered: a clip is done when every
    # flagged word of it is covered (the word list may have grown since).
    have = {}
    for fn in glob.glob(D + 'asr\\align_*.jsonl'):
        for l in open(fn, encoding='utf-8'):
            try:
                r = json.loads(l)
            except Exception:
                continue
            have.setdefault(r['k'], set()).update(w[0] for w in r['w'])
            have[r['k']].add(-1)
    out_fn = D + 'asr\\align_new_%d_%d.jsonl' % (nsh, shard)
    f = open(out_fn, 'a', encoding='utf-8')
    n = 0
    for c, (key, ws, idx) in enumerate(flagged_clips()):
        if c % nsh != shard:
            continue
        if key in have and set(idx) <= have[key]:
            continue
        try:
            a = audio(key)
        except Exception:
            continue
        res = []
        for lo, hi in windows(ws, idx):
            t0 = max(0.0, ws[lo][0] - MARGIN)
            t1 = min(len(a) / 16000, ws[hi][1] + MARGIN)
            seg = a[int(t0 * 16000):int(t1 * 16000)]
            if len(seg) < 1600:
                continue
            tokens, owner = [], []
            for i in range(lo, hi + 1):
                letters = [lid[ch] for ch in ws[i][2].upper() if ch in lid and ch not in "-|"]
                if not letters:
                    continue
                if tokens:
                    tokens.append(lid['|']); owner.append(-1)
                tokens += letters; owner += [i] * len(letters)
            if not tokens:
                continue
            with torch.inference_mode():
                em, _ = model(torch.from_numpy(np.ascontiguousarray(seg, dtype=np.float32))[None])
                em = torch.log_softmax(em, -1)
            try:
                al, sc = F.forced_align(em, torch.tensor([tokens], dtype=torch.int32), blank=0)
            except Exception:
                continue
            spans = F.merge_tokens(al[0], sc[0].exp())
            if len(spans) != len(tokens):
                continue
            step = len(seg) / em.shape[1] / 16000
            per = {}
            for s, o in zip(spans, owner):
                if o < 0:
                    continue
                st, en, scs = per.get(o, (1e9, -1, []))
                per[o] = (min(st, s.start), max(en, s.end), scs + [float(s.score)])
            for i, (st, en, scs) in per.items():
                res.append([i, round(t0 + st * step, 3), round(t0 + en * step, 3), round(sum(scs) / len(scs), 3)])
        f.write(json.dumps({'k': key, 'w': sorted(res)}) + '\n')
        n += 1
        if n % 2000 == 0:
            f.flush()
            print(shard, n, flush=True)
    f.close()
    print('done', shard, n, flush=True)


if __name__ == '__main__':
    main()
