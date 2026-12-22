"""Second pass over garments the first proxy pass left unknown (2026-12-20), so no garment of the
game stays unclassified. Conservative throughout: a proxy never shows less than the most revealing
look-alike it is bound over, and is never offered as a replacement.
in : SRC/garments.bin, SRC/masks.bin (after build_proxies.py), catalog-v1.csv, item->sex evidence
out: OUT/garments.bin, OUT/masks.bin, proxies-v2.csv
Routes, strongest first:
 sex       items with no sex get it from the outfits that use them (component evidence -> outfit ->
           model -> population sex, and runtime clothing-events logs)
 socks     socks cover nothing and show nothing by themselves (feet are no filter region)
 sheer     sheer with no model: covers nothing (what is beneath shows), per the design
 label-or  same label and sex, >=1 measured                       -> bound over them
 kind-or   same sex/slot/kind/category, >=3 measured              -> bound
 kind3-or  same sex/slot/kind, >=3 measured                       -> bound
 kindhalf  same sex/half/kind(/category) in any slot, >=3 measured -> bound
 slot-or   same sex/slot, >=10 measured                           -> bound (most revealing)
Usage: build_proxies2.py SRC OUT catalog.csv evidence_dir proxies-v2.csv [--dry]"""
import struct, csv, collections, sys, glob, re, numpy as np
SRC, OUT, CSV_IN, EV, CSV_OUT = sys.argv[1:6]; DRY = '--dry' in sys.argv
G = bytearray(open(SRC + '/garments.bin', 'rb').read())
M = open(SRC + '/masks.bin', 'rb').read()
n, stride = struct.unpack_from('<II', M, 0)
masks = [M[8 + i * stride: 8 + (i + 1) * stride] for i in range(n)]
KNOWN, SHEER, PROXY = 1, 2, 32
rows = {}
for i in range(0, len(G), 32):
    it, sx, slot, fl, cat, m, _, b = struct.unpack_from('<IBBBBHHI', G, i)
    rows[it] = dict(sx=sx, slot=slot, fl=fl, cat=cat, m=m, b=b, exp=bytes(G[i + 16:i + 27]), off=i)
C = {int(r['item'], 16): r for r in csv.DictReader(open(CSV_IN, encoding='utf-8'))}
# --- sex evidence
pop = open(SRC + '/population.bin', 'rb').read()
msex = {int.from_bytes(pop[i:i + 8], 'little'): pop[i + 8] & 3 for i in range(0, len(pop), 9)}
set2sex = collections.defaultdict(set)
for f in glob.glob(EV + '/Research16*/wardrobes.csv'):
    for r in csv.DictReader(open(f, encoding='utf-8-sig')):
        s = msex.get(int(r['model'], 16))
        if s in (1, 2): set2sex[int(r['outfit'], 16)].add(s)
for p in glob.glob(EV + '/logs/*.log'):
    for l in open(p, encoding='utf-8', errors='ignore'):
        m = re.search(r'\b([FM]) set=([0-9a-f]{8})', l)
        if m: set2sex[int(m.group(2), 16)].add(1 if m.group(1) == 'F' else 2)
item2sex = collections.defaultdict(set)
for r in csv.DictReader(open(EV + '/Research168/component-evidence.csv', encoding='utf-8-sig')):
    item2sex[int(r['item'], 16)] |= set2sex.get(int(r['outfit'], 16), set())
for p in glob.glob(EV + '/logs/unknown-garments*.csv'):
    for r in csv.DictReader(open(p, encoding='utf-8')):
        item2sex[int(r['item'], 16)].add(1 if r['sex'] == 'F' else 2)
def sex_of(k):
    c = C[k]
    if c['sex'] in ('F', 'M'): return {'F': 1, 'M': 2}[c['sex']]
    s = item2sex.get(k, set())
    return next(iter(s)) if len(s) == 1 else 0
def measured(k): return rows[k]['fl'] & KNOWN and not rows[k]['fl'] & PROXY and rows[k]['m'] != 0xffff
HALF = {1: 'up', 2: 'up', 3: 'up', 8: 'up', 10: 'up', 4: 'low', 5: 'low', 9: 'low', 11: 'low', 7: 'full'}
by = collections.defaultdict(list)
for k, r in rows.items():
    if k in C and measured(k):
        c = C[k]; s = r['sx']
        if c['label']: by[('label', c['label'], s)].append(k)
        by[('kind', s, r['slot'], c['kind'], c['category'])].append(k)
        by[('kind3', s, r['slot'], c['kind'])].append(k)
        by[('slot', s, r['slot'])].append(k)
        by[('kh', s, HALF.get(r['slot']), c['kind'], c['category'])].append(k)
        by[('kh2', s, HALF.get(r['slot']), c['kind'])].append(k)
def mask_index(key):
    if key in masks: return masks.index(key)
    masks.append(key); return len(masks) - 1
def bound(pool):
    b = 0; cov = None; exp = [0] * 11; fl = 0
    for k in pool:
        r = rows[k]; b |= r['b']; fl |= r['fl'] & (4 | 8 | 16)
        mk = np.frombuffer(masks[r['m']][4:], np.uint8)
        cov = mk.copy() if cov is None else cov & mk
        exp = [max(e, x if x != 255 else 0) for e, x in zip(exp, r['exp'])]
    return b, mask_index(masks[rows[pool[0]]['m']][:4] + cov.tobytes()), bytes(exp), fl
def nothing(sex, pool):
    """Covers nothing; shows what its look-alikes could show at most."""
    b = 0
    for k in pool: b |= rows[k]['b']
    return b, mask_index(bytes([sex, 0, 0, 0]) + bytes(stride - 4)), bytes([100] * 11), 0
out = []; why = collections.Counter()
for k, r in rows.items():
    if r['fl'] & KNOWN or k not in C: continue
    c = C[k]; sex = r['sx'] or sex_of(k)
    if c['sex'] == 'U': sex = 0
    if not sex: why['no sex evidence'] += 1; continue
    slot_pool = by.get(('slot', sex, r['slot']), [])
    if c['slot'] == 'socks':
        res = (0, mask_index(bytes([sex, 0, 0, 0]) + bytes(stride - 4)), bytes([255] * 11), 0); route = 'socks'; pool = []
    elif c['sheer'] == 'yes':
        pool = slot_pool; res = nothing(sex, pool); route = 'sheer'; res = (res[0], res[1], res[2], SHEER)
    else:
        route = None
        for name, key, need in (('label-or', ('label', c['label'], sex), 1), ('kind-or', ('kind', sex, r['slot'], c['kind'], c['category']), 3),
                                ('kind3-or', ('kind3', sex, r['slot'], c['kind']), 3),
                                ('kindhalf-or', ('kh', sex, HALF.get(r['slot']), c['kind'], c['category']), 3),
                                ('kindhalf2-or', ('kh2', sex, HALF.get(r['slot']), c['kind']), 3), ('slot-or', ('slot', sex, r['slot']), 10)):
            if name == 'label-or' and not c['label']: continue
            pool = by.get(key, [])
            if len(pool) >= need: route = name; res = bound(pool); break
        if not route: why['no look-alikes'] += 1; continue
    b, m, exp, fl = res
    o = r['off']
    G[o + 4] = sex; G[o + 6] = r['fl'] | fl | KNOWN | PROXY
    struct.pack_into('<H', G, o + 8, m); struct.pack_into('<I', G, o + 12, b); G[o + 16:o + 27] = exp
    out.append(dict(item=f'{k:08x}', sex='FM'[sex - 1], sex_from='catalog' if c['sex'] in ('F', 'M') else 'outfits', slot=r['slot'],
                    kind=c['kind'], category=c['category'], label=c['label'], conf=c['conf'], route=route, pool=len(pool), bits=f'{b:06x}'))
print('classified', len(out), dict(collections.Counter(o['route'] for o in out)), 'sex from outfits',
      sum(o['sex_from'] == 'outfits' for o in out), 'left unknown', dict(why), 'masks', n, '->', len(masks))
if "--show" in sys.argv:
    for o in out: print(o["route"], o["sex"], o["slot"], o["kind"], o["category"], o["conf"], o["label"][:40], o["pool"], o["bits"])
if not DRY:
    assert len(masks) < 0xffff
    open(OUT + '/garments.bin', 'wb').write(G)
    with open(OUT + '/masks.bin', 'wb') as f:
        f.write(struct.pack('<II', len(masks), stride)); f.write(b''.join(masks))
    w = csv.DictWriter(open(CSV_OUT, 'w', newline='', encoding='utf-8'), fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
    left = [f'{k:08x},{C[k]["sex"]},{C[k]["slot"]},{C[k]["label"]}' for k, r in rows.items() if not G[r['off'] + 6] & KNOWN and k in C]
    print('still unknown:', left)
