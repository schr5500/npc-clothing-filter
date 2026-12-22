"""loading.bin: per tagged loading-screen layer, where its pixels sit in data.rpf's compressed streams.
Also checks the exact-size repack (transparent layer, same compressed length) on every stream."""
import csv, sys, struct, zlib, os, collections
sys.path.insert(0, r'C:\NPC-Work\stage2\images\tools')
import txd
from hashes import joaat
DATA = r'C:/Game/data.rpf'
rows = list(csv.DictReader(open(r'C:\NPC-Work\stage2\images\loading\loading_screens.csv', encoding='utf-8')))
tags = [l.rstrip('\n').split(',', 3) for l in open(r'C:/NPC-Work/Tools/stage2/images/loading_tags.csv', encoding='utf-8') if not l.startswith('#') and l.strip()]
f = open(DATA, 'rb')
def streams(off, st):
    f.seek(off); b = f.read(st); p = 16; out = []
    while p < len(b):
        q = p
        while q < len(b) and b[q] == 0: q += 1
        if q >= len(b): break
        z = zlib.decompressobj(); v = z.decompress(b[q:]); used = len(b) - q - len(z.unused_data)
        out.append((off + q, used, v)); p = q + used
    return out
BC7 = bytes([0x40] + [0] * 15); BC1 = bytes([0, 0, 0, 0, 0xff, 0xff, 0xff, 0xff]) * 2
def pad_blocks(P):
    """bits for empty deflate blocks filling exactly P bytes, last block final. Returns bytes or None."""
    bits = []
    def fixed(final): bits.extend([final, 1, 0] + [0] * 7)
    def stored(final):
        bits.extend([final, 0, 0])
        while len(bits) % 8: bits.append(0)
        for byte in (0, 0, 0xff, 0xff): bits.extend((byte >> i) & 1 for i in range(8))
    r = P % 5
    if P < 2: return None
    if r == 1:
        if P == 6: fixed(0); stored(1)
        else:
            fixed(0); stored(0); n = (P - 6 - 5) // 5
            for _ in range(n): stored(0)
            for i in range(4): fixed(1 if i == 3 else 0)
    else:
        T = {2: 2, 3: 3, 4: 4, 0: 5}[r]; m = {2: 1, 3: 2, 4: 3, 5: 4}[T]
        for _ in range((P - T) // 5): stored(0)
        for i in range(m): fixed(1 if i == m - 1 else 0)
    while len(bits) % 8: bits.append(0)
    out = bytes(sum(bits[i + k] << k for k in range(8)) for i in range(0, len(bits), 8))
    return out if len(out) == P else None
def repack(orig_c, data, level=6):
    c = zlib.compressobj(level, zlib.DEFLATED, -15)
    body = c.compress(data) + c.flush(zlib.Z_SYNC_FLUSH)
    P = len(orig_c) - 2 - len(body) - 4
    pad = pad_blocks(P)
    if pad is None: return None
    out = orig_c[:2] + body + pad + struct.pack('>I', zlib.adler32(data))
    return out
by_stream = collections.defaultdict(list); info_of = {}
for name, sex, levels, note in tags:
    r = [x for x in rows if x['tex_name'] == name][0]
    S = streams(int(r['dict_offset'], 16), int(r['dict_stored']))
    t = [x for x in txd.parse_txd(S[0][2]) if x['hash'] == joaat(name)][0]
    g = t['gpu'] & 0xfffffff; n = t['n16'] * t['eb']; acc = 0
    kind = 3 if t['fmt'] in (97, 98, 99) else 1 if t['fmt'] in (70, 71, 72) else 0
    for (so, sl, v) in S[1:]:
        if acc <= g and g + n <= acc + len(v):
            lv = sum(1 << int(x) for x in levels.split())
            by_stream[(so, sl, len(v))].append((g - acc, n, lv << (8 + 8 * int(sex)), kind, name)); break
        acc += len(v)
    else: print('NOT FOUND', name)
print('layers', sum(len(v) for v in by_stream.values()), 'streams', len(by_stream), 'kinds', collections.Counter(l[3] for v in by_stream.values() for l in v))
ok = 0
for (so, sl, dl), layers in by_stream.items():
    f.seek(so); oc = f.read(sl); data = bytearray(zlib.decompress(oc))
    for o, n, info, kind, name in layers: data[o:o + n] = (BC7 if kind == 3 else BC1) * (n // 16)
    new = repack(oc, bytes(data))
    good = new is not None and len(new) == sl and zlib.decompress(new) == bytes(data)
    ok += good
    if not good: print('repack FAILED', hex(so))
print('streams repacked exactly', ok, 'of', len(by_stream))
size = os.path.getsize(DATA); keys = sorted(by_stream)
with open(sys.argv[1], 'wb') as out:
    nl = sum(len(by_stream[k]) for k in keys)
    out.write(b'LOAD' + struct.pack('<IIIQ', 1, len(keys), nl, size)); first = 0
    for k in keys:
        out.write(struct.pack('<QIIII', k[0], k[1], k[2], first, len(by_stream[k]))); first += len(by_stream[k])
    for k in keys:
        for o, n, info, kind, name in by_stream[k]: out.write(struct.pack('<IIII', o, n, info, kind))
print('written', sys.argv[1])
