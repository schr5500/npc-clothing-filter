"""videos.bin version 2 (frame-exact spans) from vspans.py's output.
Usage: build_videos2.py <out.bin> <spans.csv>   (spans.csv: id,first,last,info; frames from 0, inclusive)"""
import csv, os, struct, sys, collections
S = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '\\'


def joaat(s):
    h = 0
    for b in s.lower().encode():
        h = (h + b) & 0xffffffff; h = (h + (h << 10)) & 0xffffffff; h ^= h >> 6
    h = (h + (h << 3)) & 0xffffffff; h ^= h >> 11
    return (h + (h << 15)) & 0xffffffff


name = {r['id']: r['name'] for r in csv.DictReader(open(S + 'videos.csv', encoding='utf-8'))}
per = collections.defaultdict(list)
for r in csv.DictReader(open(sys.argv[2])):
    per[r['id']].append((int(r['first']), int(r['last']), int(r['info'])))
keys = {}
for vid, sp in per.items():
    k = joaat(name[vid])
    if k in keys:
        print('duplicate key', vid); continue
    keys[k] = sorted(sp)
ks = sorted(keys); n = sum(len(keys[k]) for k in ks)
with open(sys.argv[1], 'wb') as out:
    out.write(b'VIDS' + struct.pack('<3I', 2, len(ks), n)); first = 0
    for k in ks:
        out.write(struct.pack('<3I', k, first, len(keys[k]))); first += len(keys[k])
    for k in ks:
        for a, b, i in keys[k]:
            out.write(struct.pack('<3I', a, b, i))
print('videos', len(ks), 'spans', n, 'frames', sum(b - a + 1 for k in ks for a, b, _ in keys[k]))
