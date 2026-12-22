"""Tables of underwear the filter can give to a character the game shows naked.

undies.bin    : <QIIIIIB> model key, wardrobe, look id, outfit, bra, briefs, sex. Presets to load
                ahead, eight per sex, different garments, the fewest other clothes first.
anatomy.bin   : <I> women's body parts, a zero, men's body parts; each list sorted. They tell the
                sex of an outfit without clothes.
underwear.bin : <IIBB>  outfit, item, player (0 Lucia, 1 Jason), use. Their own bras and briefs.
                use: 1 can be given to them, 2 no other character has it (it identifies them).

Usage: build_underwear.py SRC garments.sqlite"""
import collections, sqlite3, struct, sys
SRC, DB = sys.argv[1:3]
get = lambda n, f: list(struct.iter_unpack('<' + f, open(f'{SRC}/{n}.bin', 'rb').read()))
KNOWN, SHEER, PROXY = 1, 2, 32
COMMON, KINDS = 0x44e21c90, {8: 0xa997270c, 9: 0x768bc00a}
PLAYERS = {0xe472b687: 0, 0xae2449ef: 1}
garments = {r[0]: r for r in get('garments', 'IBBBBHHI16s')}
parts = {(a, b): s for a, b, s in get('parts', 'IIB')}
population = dict(get('population', 'QB'))
db = sqlite3.connect('file:/' + DB.replace('\\', '/') + '?mode=ro', uri=True)
def good(g, sex):
    e = g[8]
    if g[1] != sex or g[3] & (SHEER | PROXY) or not g[3] & KNOWN or parts.get((g[0], COMMON)) != g[2]:
        return False
    # Briefs: the intimate area covered, most of the buttocks too. Bras: the breasts.
    return (g[2] == 9 and e[8] == 0 and e[7] <= (60 if sex == 1 else 10)) or (sex == 1 and g[2] == 8 and e[0] <= 10)
ok = {sex: {i for i, g in garments.items() if good(g, sex)} for sex in (1, 2)}
members = collections.defaultdict(list)
for outfit, item, library, kind in db.execute('select outfit,item,library,category from member'):
    members[outfit].append((item, library, kind))
def held(outfit, sex):
    return [i for i, l, c in members[outfit] if i in ok[sex] and l == COMMON and c == KINDS[garments[i][2]]]
wearers = collections.defaultdict(set)
wardrobe_of = collections.defaultdict(set)
for _, wardrobe, _, outfit, _ in get('catalog165', 'QIIIB'):
    wardrobe_of[outfit].add(wardrobe)
for outfit, rows in members.items():
    for item, *_ in rows:
        wearers[item] |= wardrobe_of.get(outfit) or {0}
donors, own = {1: [], 2: []}, set()
for key, wardrobe, look, outfit, eligible in get('catalog165', 'QIIIB'):
    if wardrobe in PLAYERS:
        player = PLAYERS[wardrobe]
        wear = set(held(outfit, player + 1))
        for i, l, c in members[outfit]:
            g = garments.get(i)
            if g and g[2] in KINDS and l == COMMON and c == KINDS[g[2]]:
                use = (i in wear) | (wearers[i] == {wardrobe}) << 1
                if use:
                    own.add((outfit, i, player, use))
    elif eligible == 1 and population.get(key, 0) & 3 == 2:
        clothes = sum(parts.get((i, l), 0) != 0 for i, l, _ in members[outfit])
        brief = [i for i in held(outfit, 2) if garments[i][2] == 9]
        donors[2] += [(clothes, key, wardrobe, look, outfit, 0, i) for i in brief]
    elif eligible == 1 and population.get(key, 0) & 3 == 1:
        clothes = sum(parts.get((i, l), 0) != 0 for i, l, _ in members[outfit])
        mine = held(outfit, 1)
        donors[1] += [(clothes, key, wardrobe, look, outfit, a, b) for a in mine for b in mine
                      if garments[a][2] == 8 and garments[b][2] == 9]
rows = []
for sex in (1, 2):
    seen, keys, n = set(), collections.Counter(), 0
    for limit in (1, 9):
        for d in sorted(donors[sex]):
            if n < 8 and not seen & {d[5] or None, d[6]} and keys[d[1]] < limit:
                seen |= {d[5], d[6]}; keys[d[1]] += 1; n += 1; rows.append((*d[1:], sex))
    print('to load ahead', 'FM'[sex - 1], n)
open(f'{SRC}/undies.bin', 'wb').write(b''.join(struct.pack('<QIIIIIB', *r) for r in rows))
# --- body parts worn by one sex only, in three outfits or more
sexes = collections.defaultdict(set)
for key, wardrobe, _, outfit, _ in get('catalog165', 'QIIIB'):
    sex = PLAYERS[wardrobe] + 1 if wardrobe in PLAYERS else population.get(key, 0) & 3
    if sex: sexes[outfit].add(sex)
seen = collections.defaultdict(collections.Counter)
for outfit, s in sexes.items():
    if len(s) == 1:
        for i, l, _ in set(members[outfit]):
            if i not in garments and not parts.get((i, l), 0): seen[i][min(s)] += 1
body = {x: sorted(i for i, c in seen.items() if len(c) == 1 and c[x] >= 3) for x in (1, 2)}
open(f'{SRC}/anatomy.bin', 'wb').write(b''.join(struct.pack('<I', i) for i in body[1] + [0] + body[2]))
known = {i: x for x in body for i in body[x]}
wrong, few, naked = 0, 0, collections.Counter()
for outfit, s in sexes.items():
    if len(s) != 1: continue
    v = collections.Counter(known[i] for i in {m[0] for m in members[outfit]} if i in known)
    f, m = v[1], v[2]
    few += f + m < 3; wrong += f + m >= 3 and (1 if f > m else 2) != min(s)
    if not any(garments.get(i, (0,) * 9)[2] in (*range(1, 10), 11) or parts.get((i, l), 0) for i, l, _ in members[outfit]):
        naked[min(f + m, 12)] += 1
print('body parts', len(body[1]), len(body[2]), 'outfits', len(sexes), 'wrong', wrong, 'too few', few, 'naked outfits by parts', sorted(naked.items()))
open(f'{SRC}/underwear.bin', 'wb').write(b''.join(struct.pack('<IIBB', *r) for r in sorted(own)))
for p, n in ((0, 'Lucia'), (1, 'Jason')):
    for u, what in ((1, 'to wear'), (2, 'only theirs')):
        print(n, what, collections.Counter(garments[i][2] for i in {i for _, i, q, f in own if q == p and f & u}))
