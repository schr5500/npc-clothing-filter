r"""Frame-exact video spans from the 2-s frame tags and the dense pass (vdense.py).

Each tagged sample stands for its whole shot: the shot's frames between two cuts. A shot with
samples of different kinds gets its boundary where the picture turns from looking like one sample
to looking like the other (plus a small margin toward the clean side). Shots that no sample fell in
(shorter than the 2-s step) take their neighbour's kind when they look the same; else they are listed
for review by eye (review_shots.csv) and judged by vreview.py.

Usage: vspans.py <out.csv> [decisions.csv]
out.csv: id,first,last,info   (frames, inclusive, 0 = the video's first frame)"""
import csv, glob, os, sys, collections
import numpy as np
V = os.path.dirname(os.path.abspath(__file__)) + '\\'
EXPOSED = [2, 3, 4, 5, 6, 13, 14]          # NudeNet: buttocks, f. breast, f. genitalia, m. breast, anus, belly, m. genitalia
FACES = [1, 12]
MARGIN = 4                                 # frames added toward the clean side of a boundary inside a shot


def info_of(t):
    lv = lambda s: sum(1 << int(x) for x in (s or '').split() if x.isdigit() and int(x) < 8)
    cats = (t['hug'] == '1') | (t['kiss'] == '1') << 1 | (t['sexual'] == '1') << 2
    return cats | lv(t['women']) << 8 | lv(t['men']) << 16


def cuts_of(small):
    s = small.astype(np.int16)
    d = np.abs(s[1:] - s[:-1]).mean(axis=(1, 2, 3))
    n = len(d); out = []
    for i in range(n):
        lo, hi = max(0, i - 15), min(n, i + 16)
        ctx = np.median(np.concatenate([d[lo:i], d[i + 1:hi]])) if hi - lo > 1 else 0
        if d[i] > 18 and d[i] > 3.5 * ctx + 6:
            out.append(i + 1)
    return out, d


def dist(a, b):
    return float(np.abs(a.astype(np.int16) - b.astype(np.int16)).mean())


def main():
    out_fn = sys.argv[1]
    decided = {}
    if len(sys.argv) > 2 and os.path.exists(sys.argv[2]):
        for r in csv.DictReader(open(sys.argv[2], encoding='utf-8')):
            decided[(r['id'], int(r['first']))] = int(r['info'])
    cells = collections.defaultdict(dict)
    for f in glob.glob(V + 'cells_*.csv'):
        for r in csv.DictReader(open(f)):
            cells[r['id']][float(r['t'])] = 0
    for f in (V + 'tags_final.csv', V + 'tags_manual.csv'):
        for r in csv.DictReader(open(f, encoding='utf-8')):
            cells[r['id']][float(r['t'])] = cells[r['id']].get(float(r['t']), 0) | info_of(r)
    w = csv.writer(open(out_fn, 'w', newline='')); w.writerow(['id', 'first', 'last', 'info'])
    rv = csv.writer(open(V + 'review_shots.csv', 'w', newline=''))
    rv.writerow(['id', 'first', 'last', 'mid', 'prev_info', 'next_info', 'exposed', 'face'])
    st = collections.Counter()
    if os.path.exists(V + 'extra_ids.txt'):   # untagged videos screened by the dense pass
        for vid in open(V + 'extra_ids.txt').read().split():
            cells.setdefault(vid, {})
    for vid in sorted(cells):
        fn = V + 'dense\\%s.npz' % vid
        if not os.path.exists(fn):
            st['no dense'] += 1; continue
        d = np.load(fn); small = d['small']; fps = float(d['fps']); nn = d['nn'].astype(np.float32)
        nf = len(small)
        # A video with no tagged sample: only shots where the dense pass sees bare skin are looked at.
        clean_video = not any(cells[vid].values())
        step = max(1, int(round(2 * fps)))
        samples = []
        for t, info in sorted(cells[vid].items()):
            i = int(round(t * fps)); i = min(range(max(0, i - step), min(nf, i + step + 1)),
                                            key=lambda j: (j % step != step // 2, abs(j - i)))
            samples.append((i, info))
        cuts, _ = cuts_of(small)
        bounds = [0] + cuts + [nf]
        shots = [(bounds[k], bounds[k + 1]) for k in range(len(bounds) - 1) if bounds[k + 1] > bounds[k]]
        lab = np.full(nf, -1, np.int64)
        for a, b in shots:
            ss = [(i, x) for i, x in samples if a <= i < b]
            if not ss:
                continue
            lab[a:ss[0][0] + 1] = ss[0][1]
            for (i, x), (j, y) in zip(ss, ss[1:]):
                if x == y:
                    lab[i:j + 1] = x; continue
                if x and y:
                    lab[i:j + 1] = x | y; continue
                # Clean on one side: the frame where the picture looks more like the other sample.
                da = np.array([dist(small[k], small[i]) for k in range(i, j + 1)])
                db = np.array([dist(small[k], small[j]) for k in range(i, j + 1)])
                turn = i + int(np.argmax(db <= da)) if (db <= da).any() else j
                if x:   # flagged then clean: keep flagged MARGIN frames longer
                    e = min(j - 1, turn + MARGIN); lab[i:e + 1] = x; lab[e + 1:j + 1] = 0
                else:   # clean then flagged: start MARGIN frames earlier
                    s0 = max(i + 1, turn - MARGIN); lab[i:s0] = 0; lab[s0:j + 1] = y
                st['split shots'] += 1
            lab[ss[-1][0]:b] = ss[-1][1]
        # Shots no sample fell in.
        for k, (a, b) in enumerate(shots):
            if lab[a] != -1:
                continue
            st['unsampled shots'] += 1
            key = (vid, a)
            if key in decided:
                lab[a:b] = decided[key]; st['decided'] += 1; continue
            mid = (a + b) // 2
            prev = shots[k - 1] if k else None
            nxt = shots[k + 1] if k + 1 < len(shots) else None
            pi = int(lab[prev[1] - 1]) if prev and lab[prev[1] - 1] >= 0 else None
            ni = int(lab[nxt[0]]) if nxt and lab[nxt[0]] >= 0 else None
            # Looks the same as a neighbour (a flash or a missed fade): its kind.
            same = [(dist(small[mid], small[prev[1] - 1]), pi) if pi is not None else (99, None),
                    (dist(small[mid], small[nxt[0]]), ni) if ni is not None else (99, None)]
            dmin, inf = min(same, key=lambda z: z[0])
            ks = range(a // 3, min(len(nn), (b + 2) // 3))
            ex = float(nn[list(ks)][:, EXPOSED].max()) if len(ks) else 0.0
            fc = float(nn[list(ks)][:, FACES].max()) if len(ks) else 0.0
            if dmin < 12 and inf is not None:
                lab[a:b] = inf; st['inherited'] += 1; continue
            if b - a <= 2 and (pi or ni):
                lab[a:b] = (pi or 0) | (ni or 0); st['tiny shot joined'] += 1; continue
            if ex < 0.25 and (fc < 0.25 or clean_video):
                lab[a:b] = 0; st['no people'] += 1; continue
            lab[a:b] = (pi or 0) | (ni or 0)   # until reviewed: as the neighbours
            rv.writerow([vid, a, b - 1, mid, pi, ni, round(ex, 2), round(fc, 2)]); st['to review'] += 1
        # Spans: runs of one kind, padded 2 frames each side.
        i = 0
        while i < nf:
            x = int(lab[i]); j = i
            while j + 1 < nf and lab[j + 1] == x:
                j += 1
            if x > 0:
                w.writerow([vid, max(0, i - 2), min(nf - 1, j + 2), x]); st['spans'] += 1
            i = j + 1
    print(dict(st))


if __name__ == '__main__':
    main()
