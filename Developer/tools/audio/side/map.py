"""spans_side.csv: words to mute on channels 1 and 2 of the ordinary cutscene sounds.
1. every word of channel 0 (mute_merged.csv) that the channel carries: the same sound (match.csv: rule in same(),
   checked against null.py), or the recogniser heard a bad word of the channel's own there;
2. the words the recogniser heard on the channel itself (spans_own.csv, from asr/out_side_0.jsonl through spans.py).
A moment repeated at a block's start is muted in both places, as words.py of scenes_work does."""
import collections, json, sys
import snd
LAG = 100
def same(r):
    c, lag, db = abs(float(r[6])), float(r[5]), float(r[8])
    return lag > -1 and (c >= .2 and lag <= 60 and db > -30 or c >= .3 and db > -40)   # by chance 1.4 % and 0.7 %
class Map:
    def __init__(s): s.b = {}
    def B(s, o, c):
        if (o, c) not in s.b: s.b[o, c] = [(n, x / 960) for n, x in snd.blocks(o, c)]
        return s.b[o, c]
    def true(s, o, c, p):   # packet of the channel -> packet of the sound, unrepeated
        n, x = [b for b in s.B(o, c) if b[0] <= p][-1]; return x + p - n
    def places(s, o, c, f, l):   # f..l of the sound -> packets of the channel, all copies
        B = s.B(o, c); out = []
        for i, (n0, s0) in enumerate(B):
            end = B[i + 1][0] - n0 if i + 1 < len(B) else 1 << 30; a, b = f - s0, l - s0
            if b < 0 or a >= end: continue
            out.append((round(max(0, a)) + n0, round(min(end - 1, b)) + n0))
        return out
def main():
    M = Map(); n = collections.Counter(); new = set(); own = collections.defaultdict(list)
    for l in open('spans_own.csv'):
        k, a, b, c = l.strip().split(','); _, o, ch = k.split(':'); a, b, c, ch = int(a), int(b), int(c), int(ch)
        own[o, ch].append((M.true(o, ch, a), M.true(o, ch, b), c, a, b)); new.add((k, a, b, c)); n['own'] += 1
    zero = collections.defaultdict(list); skipped = []
    for l in open('match.csv'):
        r = l.strip().split(','); o = r[0].split(':')[1]; a, b, bits, ch = map(int, r[1:5])
        f, g = M.true(o, 0, a), M.true(o, 0, b); f, g = min(f, g), max(f, g)
        zero[o, ch].append((f, g)); heard = any(x < g + 15 and y > f - 15 and c & bits for x, y, c, _, _ in own[o, ch])
        s = same(r); n['word of 0: ' + ('same sound' if s else 'not the same sound') + (', heard' if heard else ', not heard')] += 1
        if not (s or heard): skipped.append(l); continue
        d = max(0, min(LAG, float(r[5]))) / 20 if s else 0
        for x, y in M.places(o, ch, f + int(d), g + -int(-d // 1)): new.add(('C:%s:%d' % (o, ch), x, y, bits))
    only = [(o, ch, x) for (o, ch), v in own.items() for x in v if not any(f < x[1] + 15 and g > x[0] - 15 for f, g in zero[o, ch])]
    n['own, no word of 0 there'] = len(only)
    open('only.csv', 'w', newline='\n').write(''.join('C:%s:%d,%d,%d,%d,%.1f,%.1f\n' % (o, ch, x[3], x[4], x[2], x[0], x[1]) for o, ch, x in only))
    open('skipped.csv', 'w', newline='\n').write(''.join(skipped))
    open('spans_side.csv', 'w', newline='\n').write(''.join('%s,%d,%d,%d\n' % x for x in sorted(new)))
    print(len(new), 'spans in', len({x[0] for x in new}), 'channels'); [print(' ', k, v) for k, v in sorted(n.items())]
