"""pictures.bin for the mod from the reviewed tags. Usage: build_pictures.py out.bin tags.csv [tags.csv...]"""
import csv, sys, struct, collections, glob
sys.path.insert(0, r'C:/NPC-Work/Tools/stage2/images/world2/tools')
import ttpf
W = r'C:/NPC-Work/Tools/stage2/images/world2/'
out, tagfiles = sys.argv[1], sys.argv[2:]
cand = {r['n']: r for r in csv.DictReader(open(W + 'review/candidates.csv'))}
tex = list(csv.DictReader(open(W + 'textures.csv', encoding='utf-8')))
byhash = {r['tex_hash']: r for r in tex}
bysha = collections.defaultdict(list)
for r in tex:
    if r['mip0_tiled_sha1']: bysha[r['mip0_tiled_sha1']].append(r)
KIND = {'bc1_srgb': 1, 'bc1': 1, 'bc3_srgb': 2, 'bc3': 2, 'bc7_srgb': 3, 'bc7': 3}
def lv(s): return sum(1 << int(x) for x in s.split() if x.strip().isdigit())
info = {}   # tex_hash -> info
for f in tagfiles:
    for t in csv.DictReader(open(f, encoding='utf-8')):
        cats = (1 if t['hug'] == '1' else 0) | (2 if t['kiss'] == '1' else 0) | (4 if t['sexual'] == '1' else 0)
        v = cats | lv(t['women']) << 8 | lv(t['men']) << 16
        if v == 0: continue
        rep = byhash[t['tex_hash'] if t.get('tex_hash') else cand[t['n']]['tex_hash']]
        for r in bysha.get(rep['mip0_tiled_sha1'], [rep]):
            info[r['tex_hash']] = info.get(r['tex_hash'], 0) | v
print('tagged textures (incl. identical copies)', len(info))
packs = {}
def pack(a):
    if a not in packs: packs[a] = ttpf.TTPF(ttpf.ROOT + '/' + a)
    return packs[a]
allk = collections.Counter()
for p in ttpf.files():
    t = pack(ttpf.relname(p))
    for c in t.C: allk[(c.off, c.stored)] += 1
keys = {}; skipped = collections.Counter(); caps = [0, 0, 0]
for h, v in info.items():
    if not v & 0xffffff: skipped['nothing to hide (an audit took its tags back)'] += 1; continue
    r = byhash[h]; k = KIND.get(r['format'])
    if not k: skipped['format ' + r['format']] += 1; continue
    t = pack(r['archive']); i = int(r['tex_index'])
    cs, p0, p1 = t.tex_chunks(i)
    if not cs: skipped['no chunks'] += 1; continue
    if cs[0].page != p0: skipped['starts inside a shared chunk'] += 1
    for c in cs:
        if c.page + (c.vbytes >> 12) > p1 or c.stored == 0: skipped['chunk shared with next texture'] += 1; continue
        if allk[(c.off, c.stored)] > 1: skipped['key not unique'] += 1; continue
        key = c.off | c.stored << 40
        keys[key] = keys.get(key, 0) | v | k << 24
        caps[k - 1] = max(caps[k - 1], c.vbytes)
caps = [(c + 15) // 16 * 16 for c in caps]
ks = sorted(keys)
with open(out, 'wb') as f:
    f.write(b'PICS' + struct.pack('<5I', 1, len(ks), *caps))
    f.write(struct.pack('<%dQ' % len(ks), *ks)); f.write(struct.pack('<%dI' % len(ks), *(keys[k] for k in ks)))
print('chunks', len(ks), 'caps', caps, 'skipped', dict(skipped))
