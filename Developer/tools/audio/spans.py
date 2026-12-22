"""Flag words in the transcripts -> spans.csv (key,first_packet,last_packet,cats) + flagged.tsv for review.
Bits: 1 strong, 2 slur, 4 mild, 8 sexual talk, 16 sexual sounds."""
import json, re, glob, sys, collections
import os
# The transcripts (asr\out_*.jsonl) and the word list; override with SPANS_DIR / WORDS_RS.
D = os.environ.get('SPANS_DIR', os.path.dirname(os.path.abspath(__file__))).rstrip('\\') + '\\'
WR = os.environ.get('WORDS_RS', r'C:\NPC-Work\source\src\words.rs')
s = open(WR, encoding='utf-8').read()
WORDS = {a: int(b) for a, b in re.findall(r'\("([^"]+)", (\d+)\)', s.split('PHRASES')[0])}
KEEP = [tuple(re.findall(r'"([^"]+)"', a)) for a in re.findall(r'&\[([^\]]+)\],', s.split('KEEP:')[1])] if 'KEEP:' in s else []
PHR = [(tuple(re.findall(r'"([^"]+)"', a)), int(b)) for a, b in re.findall(r'\(&\[([^\]]+)\], (\d+)\)', s)]
TOK = re.compile(r"[a-z0-9*'\-]+")
def toks_of(text):
    """Tokens as the subtitle filter makes them: a trailing apostrophe or hyphen is dropped
    ("fuckin'" is "fuckin")."""
    return [t.strip("'-") for t in TOK.findall(text.lower()) if t.strip("'-")]
def bits_of(tok):
    if tok in WORDS: return WORDS[tok]
    m = re.fullmatch(r"(.+)'(s|ll|re|d|ve|em)", tok)
    if m and m.group(1) in WORDS: return WORDS[m.group(1)]
    if tok.endswith("s'") and tok[:-1] in WORDS: return WORDS[tok[:-1]]
    if '*' in tok and re.search(r'[a-z]', tok): return 1
    b = 0
    if '-' in tok:
        for p in tok.split('-'): b |= bits_of(p.strip("'")) if p.strip("'") else 0
    return b
PAD, FPS = float(sys.argv[1]) if __name__ == "__main__" and len(sys.argv) > 1 else 0.06, 50
def load_align():
    """Forced-alignment word times (align_flagged.py): key -> {word index: (start, end, score)}."""
    al = {}
    for fn in sorted(glob.glob(D + 'asr\\align_*.jsonl')) + glob.glob(os.path.dirname(os.path.abspath(__file__)) + '\\align_joined.jsonl'):
        for l in open(fn, encoding='utf-8'):
            try: r = json.loads(l)
            except Exception: continue
            d = al.setdefault(r['k'], {})
            for i, a, e, sc in r['w']: d[i] = (a, e, sc)
    return al
# Margins around a muted word: just enough for the attack and the release of its sound.
LEAD, TAIL = float(os.environ.get('LEAD', 0.10)), float(os.environ.get('TAIL', 0.18))
# Kept clear of a neighbour that is not muted: aligned ends run a little short of the sound.
GUARD = float(os.environ.get('GUARD', 0.03))
def bounds(ws, hit, i, al):
    """Where to mute word i: its aligned sound with a small margin, never into a neighbour
    that is not muted; Whisper's times (padded) when the alignment is missing or odd."""
    w = al.get(i)
    if w and w[2] >= 0.1 and 0.03 <= w[1] - w[0] <= 1.6 and abs((w[0] + w[1]) - (ws[i][0] + ws[i][1])) / 2 < 0.6:
        a, e, core = w[0] - LEAD, w[1] + TAIL, (w[0], w[1])
    else:
        a, e, core = ws[i][0] - PAD, ws[i][1] + PAD, (ws[i][0], ws[i][1])
    if i > 0 and not hit[i - 1]:
        p = al.get(i - 1)
        a = max(a, min(core[0], (p[1] + GUARD) if p else ws[i - 1][1]))
    if i + 1 < len(ws) and not hit[i + 1]:
        n = al.get(i + 1)
        e = min(e, max(core[1], (n[0] - GUARD) if n else ws[i + 1][0]))
    return a, e
def main(only=None):
    al = load_align() if os.environ.get('ALIGN', '1') == '1' else {}
    print('aligned clips', len(al))
    out = open(os.environ.get('SPANS_OUT', D + 'spans.csv'), 'w'); rev = open(D + 'flagged.tsv', 'w', encoding='utf-8')
    st = collections.Counter(); clips = 0; flagged = 0; words = collections.Counter()
    for fn in sorted(glob.glob(D + 'asr\\out_%s_*.jsonl' % (only or '*'))):
        for l in open(fn, encoding='utf-8'):
            try: r = json.loads(l)
            except Exception: continue
            clips += 1
            ws = r['w']; toks = [toks_of(w[2]) for w in ws]
            hit = [0] * len(ws)
            for i, tl in enumerate(toks):
                for t in tl: hit[i] |= bits_of(t)
            # "jerk", "-off": Whisper splits a hyphenated word; look it up whole too.
            for i in range(1, len(ws)):
                j = i
                while j < len(ws) and ws[j][2].startswith('-') and not ws[i - 1][2].startswith('-'): j += 1
                t = toks_of(''.join(w[2] for w in ws[i - 1:j])) if j > i else []
                if t and t[-1] in WORDS:
                    for x in range(i - 1, j): hit[x] |= WORDS[t[-1]]
            flat = [(i, t) for i, tl in enumerate(toks) for t in tl]
            for k in range(len(flat)):
                for p, b in PHR:
                    # "+word": must be there, context only (not muted).
                    if tuple(t for _, t in flat[k:k + len(p)]) == tuple(x.lstrip('+') for x in p):
                        for (i, _), x in zip(flat[k:k + len(p)], p):
                            if not x.startswith('+'): hit[i] |= b
            for k in range(len(flat)):
                for p in KEEP:
                    if tuple(t for _, t in flat[k:k + len(p)]) == tuple(x.lstrip('+') for x in p):
                        for (i, _), x in zip(flat[k:k + len(p)], p):
                            if not x.startswith('+'): hit[i] = 0
            if not any(hit): continue
            flagged += 1
            for i, b in enumerate(hit):
                if not b: continue
                a, e = bounds(ws, hit, i, al.get(r['k'], {}))
                # Packets of 20 ms: every packet the span touches, nothing past it.
                first, last = max(0, int(a * FPS)), max(0, -int(-e * FPS) - 1)
                out.write('%s,%d,%d,%d\n' % (r['k'], first, max(first, last), b))
                st[b] += 1; words[ws[i][2].strip().lower()] += 1
            rev.write('%s\t%s\t%s\n' % (r['k'], ''.join('[%s]' % w[2].strip() if hit[i] else w[2] for i, w in enumerate(ws)).strip(), '|'.join(str(h) for h in hit if h)))
    print('clips', clips, 'flagged clips', flagged, 'word spans by bits', dict(st))
    print('top words', words.most_common(60))
if __name__ == '__main__':
    main(sys.argv[2] if len(sys.argv) > 2 else None)
