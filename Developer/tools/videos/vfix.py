r"""Applies an audit's fixes to the video spans: vfix.py IN.csv FIXES.csv OUT.csv
Works frame by frame (overlapping spans add up, as in the mod). New ranges reach to a cut of the picture when one is within SNAP frames.
Only high and medium confidence; drawings (cartoons) stay as they are."""
import csv, sys, os, collections
import numpy as np
V = os.path.dirname(os.path.abspath(__file__)) + '\\'
sys.path.insert(0, V)
from vspans import cuts_of
SNAP, CARTOON = 15, {'m272', 'm261', 'm271'}
lab = {}; dn = {}
def frames(v):
    if v not in lab:
        d = np.load(V + 'dense\\%s.npz' % v); dn[v] = d; lab[v] = np.zeros(len(d['small']), np.int64)
    return lab[v]
spans = collections.defaultdict(list)
for r in csv.DictReader(open(sys.argv[1])): spans[r['id']].append((int(r['first']), int(r['last']), int(r['info'])))
def bits(r):
    b = 0
    for x in r['level_or_act'].split('|'):
        if x.isdigit():
            for s in r['sex'].split('+'): b |= 1 << int(x) + (8 if s == 'W' else 16)
        elif x: b |= {'hug': 1, 'kiss': 2, 'sexual': 4}[x]
    return b
fx = collections.defaultdict(list)
for r in csv.DictReader(open(sys.argv[2], encoding='utf8')):
    if ':' in r['video'] or r['confidence'] == 'low' or r['video'] in CARTOON: continue
    if r['action'] in ('add', 'change', 'remove', 'trim'): fx[r['video']].append(r)
out = {}; tot = collections.Counter()
for v in sorted(set(spans) | set(fx)):
    if v not in fx: out[v] = spans[v]; continue
    if not os.path.exists(V + 'dense\\%s.npz' % v): 
        out[v] = sorted(spans[v] + [(max(0, int(r['first']) - 4), int(r['last']) + 4, bits(r)) for r in fx[v] if r['action'] == 'add']); print('without cuts', v, out[v]); continue
    L = frames(v)
    for a, b, i in spans[v]: L[a:b + 1] |= i
    old = L.copy(); cuts = [0] + cuts_of(dn[v]['small'])[0] + [len(L)]; nn = dn[v]['nn']
    for r in sorted(fx[v], key=lambda r: r['action'] in ('add', 'change')):
        a, b, m = int(r['first']), int(r['last']), bits(r)
        if r['action'] in ('add', 'change'):
            c = [x for x in cuts if a - SNAP <= x <= a]; a = max(c) if c else max(0, a - 4)
            c = [x for x in cuts if b < x <= b + 1 + SNAP]; b = min(c) - 1 if c else min(len(L) - 1, b + 4)
            if v == 'm170': L[a:b + 1] &= ~0x2200
            L[a:b + 1] |= m
        else:
            L[a:b + 1] &= ~m
            if v == 's140': L[a:b + 1] |= 1 << 12
            if v in ('s078', 'm224', 'm233'): L[a:b + 1] |= 1 << 9
        k = nn[a // 3:max(b // 3, a // 3 + 1)]
        print(v, r['first'], r['last'], '->', a, b, r['sex'], r['level_or_act'], r['action'], 'skin seen %.2f' % (k[:, [2, 3, 4, 5, 6, 13, 14]].max() if len(k) else -1))
    tot['on'] += int(((L & ~old) != 0).sum()); tot['off'] += int(((old & ~L) != 0).sum())
    e = np.flatnonzero(np.diff(L)) + 1; e = [0, *e, len(L)]
    out[v] = [(int(a), int(b) - 1, int(L[a])) for a, b in zip(e, e[1:]) if L[a]]
w = csv.writer(open(sys.argv[3], 'w', newline='')); w.writerow(['id', 'first', 'last', 'info'])
for v in sorted(out): w.writerows((v, *s) for s in out[v])
print('frames given a tag', tot['on'], 'frames relieved of one', tot['off'], 'videos', len(out))
