"""build_pictures4.py out.bin : pictures.bin version 2.
1. build_pictures2.py's table with the men's short sleeve / sleeveless pass added (fixes_men.csv, new_men.csv).
2. The pieces of the reviewed prints and tattoos (../deco/review.csv), with what the words on them are in cats bits 4 to 7.
3. The three club photo dictionaries of textures.rpf, one whole chunk each.
4. Chunks larger than the caps: per format and size a zlib stream of the flat block, unpacked by the runner itself.
"PICS", 2, n, caps[3], n u64 keys, n u32 infos, then m, m rows (format, size, start, length), the streams."""
import csv, sys, struct, zlib, subprocess, glob, collections, os
G = os.path.dirname(os.path.abspath(__file__)); T = 'C:/NPC-Work/Tools/stage2/'
sys.path.insert(0, T + 'images/world2/tools')
import ttpf
R = T + 'audit-20261221/pictures/rev2/'; out = sys.argv[1]
def join(a, b, o):
    x, y = (open(p, encoding='utf-8', newline='').read() for p in (a, b)); open(o, 'w', encoding='utf-8', newline='').write(x + y.split('\n', 1)[1])
join(R + 'fixes_rev2.csv', G + '/fixes_men.csv', G + '/fixes_all.csv'); join(R + 'new_rev2.csv', G + '/new_men.csv', G + '/new_all.csv')
subprocess.check_call([sys.executable, '-I', '-B', G + '/build_base2.py', G + '/step1.bin', G + '/fixes_all.csv', G + '/new_all.csv', T + 'images/world2/review/tags_final.csv', T + 'images/world2/review/tags_c.csv'])
b = open(G + '/step1.bin', 'rb').read(); n, *caps = struct.unpack_from('<4I', b, 8)
keys = dict(zip(struct.unpack_from('<%dQ' % n, b, 24), struct.unpack_from('<%dI' % n, b, 24 + n * 8)))
def key(off, stored): return off | (stored & 0xffffff) << 40      # as pictures.rs cuts it
allk = collections.Counter(); packs = {}; full = {}
for p in ttpf.files():
    t = ttpf.TTPF(p); packs[os.path.basename(p)] = t; full[ttpf.relname(p)] = t
    for c in t.C: allk[key(c.off, c.stored)] += 1
big = {}
def add(k, info, size):
    assert k not in keys, hex(k)
    keys[k] = info; f = info >> 24
    if size > caps[(f - 1) % 3]: big[(f, size)] = 1
lv = lambda s: sum(1 << int(x) for x in s.split())
WORDS = {'strong': 1, 'slur': 2, 'mild': 4, 'sexual': 8}; KIND = {'8': 1, '14': 2, '35': 3}
rows = {(r['part'], r['row']): r for r in csv.DictReader(open(G + '/../deco/index.csv'))}; st = collections.Counter()
for r in csv.DictReader(open(G + '/../deco/review.csv')):
    x = rows[r['part'], r['row']]; t = packs['decorations_%s_3.ttpf' % r['part']]; cs, p0, p1 = t.tex_chunks(int(r['row']))
    info = int(r['hug']) | int(r['kiss']) << 1 | int(r['sexual']) << 2 | int(r['hint']) << 3 | sum(WORDS[w] for w in r['words'].split('+') if w) << 4 | lv(r['women']) << 8 | lv(r['men']) << 16
    assert info and cs[0].page == p0
    f = KIND[x['fmt']] + (3 if float(x['clear']) >= .05 else 0); st['prints'] += 1
    for c in cs:
        assert c.stored and c.page + (c.vbytes >> 12) <= p1 and allk[key(c.off, c.stored)] == 1, (r['part'], r['row'])
        add(key(c.off, c.stored), info | f << 24, c.vbytes); st['print chunks'] += 1
for off, stored, sexual in ((87896640, 27997977, 0), (116421184, 27917971, 4), (59376192, 27966081, 0)):
    assert allk[key(off, stored)] == 0
    add(key(off, stored), sexual | (1 << 3 | 1 << 6) << 8 | 3 << 24, 33226752); st['club'] += 1
# 5. words written inside pictures (words_ocr.csv: every export read, matched with the mod's word lists, reviewed by eye)
FMT = {0x38: 1, 0x39: 1, 0x3b: 1, 0x40: 1, 0x41: 1, 0x43: 1, 0x68: 2, 0x69: 2, 0x71: 2, 0x73: 2, 0x110: 3, 0x111: 3, 0x113: 3, 0x118: 3, 0x119: 3, 0x11b: 3}
for r in csv.DictReader(open(G + '/words_ocr.csv', encoding='utf-8')):
    deco = r['pack'].startswith('DECO'); t = packs['decorations_%s_3.ttpf' % r['pack'][4:]] if deco else full[r['pack']]
    cs, p0, p1 = t.tex_chunks(int(r['index'])); tag = int(r['words']) << 4 | int(r['hint']) << 3
    fm = t.D[int(r['index'])][1] & 0x1ff; f = FMT[fm] + (3 if float(r['clear']) >= .05 or deco else 0)
    assert tag and cs[0].page == p0
    for c in cs:
        k = key(c.off, c.stored); assert c.stored and c.page + (c.vbytes >> 12) <= p1 and allk[k] == 1
        if k in keys: keys[k] |= tag; st['word chunks joined'] += 1
        else: add(k, tag | f << 24, c.vbytes); st['word chunks new'] += 1
    st['pictures with words'] += 1
ks = sorted(keys)
def bc7(c, a):
    v = 1 << 6 | sum((c if k < 6 else a) << (7 + 7 * k) for k in range(8)) | 3 << 63
    return v.to_bytes(16, 'little')
BLOCK = {3: bc7(64, 127), 5: bytes(8) + bytes.fromhex('1084108400000000'), 6: bc7(64, 0)}
streams = []
for (f, size) in sorted(big):
    z = zlib.compress(BLOCK[f] * (size // 16), 9); assert size % 16 == 0 and zlib.decompress(z) == BLOCK[f] * (size // 16); streams.append((f, size, z))
at = 24 + len(ks) * 12 + 4 + 16 * len(streams); head = b''; body = b''
for f, size, z in streams: head += struct.pack('<4I', f, size, at + len(body), len(z)); body += z
with open(out, 'wb') as f:
    f.write(b'PICS' + struct.pack('<5I', 2, len(ks), *caps) + struct.pack('<%dQ' % len(ks), *ks) + struct.pack('<%dI' % len(ks), *(keys[k] for k in ks)))
    f.write(struct.pack('<I', len(streams)) + head + body)
print(dict(st), 'rows', len(ks), 'caps', caps, 'packed', [(f, s, len(z)) for f, s, z in streams], 'bytes', os.path.getsize(out))
