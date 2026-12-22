r"""Turns the by-eye tags of review sheets into decisions for vspans.py.
Usage: vdecide.py <decisions.csv> <sheet dir> [<sheet dir> ...]
Each sheet dir holds cells.csv (from vreview.py) and tags_*.csv (n,women,men,sexual,kiss,hug,note).
Rows already in decisions.csv are kept; a later dir wins for the same shot."""
import csv, glob, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vspans import info_of


def main():
    out = sys.argv[1]
    rows = {}
    if os.path.exists(out):
        for r in csv.DictReader(open(out, encoding='utf-8')):
            rows[(r['id'], r['first'])] = r
    for d in sys.argv[2:]:
        cells = {r['n']: r for r in csv.DictReader(open(os.path.join(d, 'cells.csv')))}
        n = 0
        for f in sorted(glob.glob(os.path.join(d, 'tags_*.csv'))):
            for t in csv.DictReader(open(f, encoding='utf-8')):
                c = cells.get(t['n'].lstrip('#'))
                if not c:
                    continue
                for k in ('hug', 'kiss', 'sexual'):
                    t[k] = (t.get(k) or '0').strip()
                rows[(c['id'], c['first'])] = {'id': c['id'], 'first': c['first'], 'last': c['last'],
                                               'info': info_of(t), 'note': t.get('note', '')}
                n += 1
        missing = set(cells) - {t['n'].lstrip('#') for f in glob.glob(os.path.join(d, 'tags_*.csv'))
                                for t in csv.DictReader(open(f, encoding='utf-8'))}
        print(d, 'tagged', n, 'missing', sorted(missing, key=int)[:20])
    w = csv.DictWriter(open(out, 'w', newline='', encoding='utf-8'), ['id', 'first', 'last', 'info', 'note'])
    w.writeheader()
    for k in sorted(rows):
        w.writerow(rows[k])
    print('decisions', len(rows))


if __name__ == '__main__':
    main()
