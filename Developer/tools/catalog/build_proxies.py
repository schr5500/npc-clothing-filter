"""Classifies garments that have no 3D model by measured look-alikes ("proxy"), conservatively.
in : garments.bin (as built by gen173, before proxies), masks.bin, Catalog/catalog-v1.csv
out: garments.bin + masks.bin with proxy rows (flags |= KNOWN|PROXY), Catalog/proxies-v1.csv

Routes, strongest first:
 label     same label and sex, measured siblings all agree        -> copy them
 label-or  same label, siblings differ (different meshes)          -> bound over the siblings
 kind      high-confidence kind, >=10 measured of same sex/slot/kind/category
           -> the most revealing exposure pattern worn by >=10% of them
 kind-or   low-confidence kind (length/sleeves uncertain), >=10 measured
           -> bound over ALL of them: bits OR, cover AND, exposure max (never shows less
              than the most revealing garment of its kind)
Not classified (stay unknown = blocked): no sex, sheer, fewer than 10 look-alikes.
A proxy garment is never offered as a replacement (the mod skips PROXY in the ladder)."""
import struct, csv, collections, sys, numpy as np
SRC, OUT, CSV_IN, CSV_OUT = sys.argv[1:5]
G = bytearray(open(SRC + '/garments.bin', 'rb').read())
M = open(SRC + '/masks.bin', 'rb').read()
n, stride = struct.unpack_from('<II', M, 0)
masks = [M[8 + i * stride: 8 + (i + 1) * stride] for i in range(n)]
KNOWN, PROXY = 1, 32
rows = {}
for i in range(0, len(G), 32):
    it, sx, slot, fl, cat, m, _, b = struct.unpack_from('<IBBBBHHI', G, i)
    rows[it] = dict(sx=sx, slot=slot, fl=fl, cat=cat, m=m, b=b, exp=bytes(G[i + 16:i + 27]), off=i)
C = {int(r['item'], 16): r for r in csv.DictReader(open(CSV_IN, encoding='utf-8'))}
def measured(k): return k in rows and rows[k]['fl'] & KNOWN and not rows[k]['fl'] & PROXY and rows[k]['m'] != 0xffff
bylabel = collections.defaultdict(list); bykind = collections.defaultdict(list)
for k, v in C.items():
    if measured(k):
        if v['label']: bylabel[(v['label'], v['sex'])].append(k)
        bykind[(v['sex'], rows[k]['slot'], v['kind'], v['category'])].append(k)
def bound(pool):
    b = 0; cov = None; exp = [0] * 11
    for k in pool:
        r = rows[k]; b |= r['b']
        mk = np.frombuffer(masks[r['m']][4:], np.uint8)
        cov = mk.copy() if cov is None else cov & mk
        exp = [max(e, x if x != 255 else 0) for e, x in zip(exp, r['exp'])]
    sexbyte = masks[rows[pool[0]]['m']][:4]
    key = sexbyte + cov.tobytes()
    if key in masks: m = masks.index(key)
    else: masks.append(key); m = len(masks) - 1
    fl = 0
    for k in pool: fl |= rows[k]['fl'] & (4 | 8 | 16)
    return b, m, bytes(exp), fl
def frequent_top(pool):
    byb = collections.Counter(rows[k]['b'] for k in pool)
    best = max([b for b, c in byb.items() if c >= 0.1 * len(pool)], key=lambda b: (bin(b).count('1'), byb[b]))
    reps = collections.Counter((rows[k]['m'], rows[k]['exp'], rows[k]['fl'] & 28) for k in pool if rows[k]['b'] == best)
    (m, exp, fl), _ = reps.most_common(1)[0]
    return best, m, exp, fl
out = []; why = collections.Counter()
for k, r in rows.items():
    if r['fl'] & KNOWN: continue
    c = C.get(k)
    if not c or c['sex'] not in ('F', 'M'): why['no sex'] += 1; continue
    if c['sheer'] == 'yes': why['sheer'] += 1; continue
    lab = bylabel.get((c['label'], c['sex'])) if c['label'] else None
    if lab:
        if len({rows[x]['b'] for x in lab}) == 1 and len({rows[x]['m'] for x in lab}) == 1:
            x = rows[lab[0]]; res = (x['b'], x['m'], x['exp'], x['fl'] & 28); route = 'label'
        else: res = bound(lab); route = 'label-or'
        pool = lab
    else:
        pool = bykind.get((c['sex'], r['slot'], c['kind'], c['category']), [])
        if len(pool) < 10: why['fewer than 10 look-alikes'] += 1; continue
        if c['conf'] == 'high': res = frequent_top(pool); route = 'kind'
        else: res = bound(pool); route = 'kind-or'
    b, m, exp, fl = res
    o = r['off']
    G[o + 6] = r['fl'] | fl | KNOWN | PROXY
    struct.pack_into('<H', G, o + 8, m); struct.pack_into('<I', G, o + 12, b); G[o + 16:o + 27] = exp
    out.append(dict(item=f'{k:08x}', sex=c['sex'], slot=r['slot'], kind=c['kind'], category=c['category'], label=c['label'],
                    conf=c['conf'], route=route, pool=len(pool), bits=f'{b:06x}'))
assert len(masks) < 0xffff
open(OUT + '/garments.bin', 'wb').write(G)
with open(OUT + '/masks.bin', 'wb') as f:
    f.write(struct.pack('<II', len(masks), stride)); f.write(b''.join(masks))
w = csv.DictWriter(open(CSV_OUT, 'w', newline='', encoding='utf-8'), fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
print('proxied', len(out), collections.Counter(o['route'] for o in out), 'left unknown', dict(why), 'masks', n, '->', len(masks))
