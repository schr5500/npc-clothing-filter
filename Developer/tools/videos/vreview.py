r"""Review sheets for the shots vspans.py could not judge (review_shots.csv): the middle frame
of each shot, 384 px wide, 20 to a sheet, with the kind of the shots before and after.
Usage: vreview.py <out dir>   ->  <out>\r_NNN.jpg and <out>\cells.csv (n, id, first, last, prev, next)"""
import ctypes as C, csv, os, sys, collections
import numpy as np
from PIL import Image, ImageDraw
V = os.path.dirname(os.path.abspath(__file__)) + '\\'
S = os.path.dirname(V.rstrip('\\')) + '\\'
G = r'C:\Game' + '\\'
dll = C.WinDLL(r'bink2w64.dll')
dll.BinkOpen.restype = C.c_void_p; dll.BinkOpen.argtypes = [C.c_char_p, C.c_uint32]
for f in ['BinkDoFrame', 'BinkNextFrame', 'BinkClose']: getattr(dll, f).argtypes = [C.c_void_p]
dll.BinkCopyToBuffer.argtypes = [C.c_void_p, C.c_void_p, C.c_int32, C.c_uint32, C.c_uint32, C.c_uint32, C.c_uint32]


def describe(info):
    if info in ('', 'None'):
        return '?'
    info = int(info)
    if not info:
        return 'clean'
    lv = lambda x: ''.join(str(k) for k in range(8) if x >> k & 1)
    out = []
    if info >> 8 & 0xff: out.append('W' + lv(info >> 8 & 0xff))
    if info >> 16 & 0xff: out.append('M' + lv(info >> 16 & 0xff))
    for b, n in ((1, 'hug'), (2, 'kiss'), (4, 'sex')):
        if info & b: out.append(n)
    return ' '.join(out)


def main():
    out = sys.argv[1].rstrip('\\') + '\\'; os.makedirs(out, exist_ok=True)
    rows = list(csv.DictReader(open(V + 'review_shots.csv')))
    v = {r['id']: r for r in csv.DictReader(open(S + 'videos.csv', encoding='utf-8'))}
    mv = {int(r['offset'], 16): int(r['size']) for r in csv.DictReader(open(S + 'walk_movies.csv'))}
    st = {int(r['offset']): int(r['size']) for r in csv.DictReader(open(S + 'story_bink_raw.csv'))}
    by = collections.defaultdict(list)
    for n, r in enumerate(rows):
        by[r['id']].append((n, r))
    cw = csv.writer(open(out + 'cells.csv', 'w', newline='')); cw.writerow(['n', 'id', 'first', 'last', 'prev', 'next'])
    imgs = {}
    for vid, lst in by.items():
        r = v[vid]; off = int(r['offset'], 16)
        rpf, size = (G + 'movies.rpf', mv.get(off)) if r['archive'] == 'movies.rpf' else (G + r'pack\story000\story000.rpf', st.get(off))
        with open(rpf, 'rb') as f: f.seek(off); data = f.read(size)
        p = V + 'tmp\\r%s.bk2' % vid; open(p, 'wb').write(data)
        h = dll.BinkOpen(p.encode(), 0)
        W, H, NF = (C.c_uint32 * 3).from_address(h)
        want = {int(x['mid']): n for n, x in lst}
        buf = C.create_string_buffer(W * H * 4)
        for i in range(min(NF, max(want) + 1)):
            dll.BinkDoFrame(h)
            if i in want:
                dll.BinkCopyToBuffer(h, buf, W * 4, H, 0, 0, 3)
                a = np.frombuffer(buf.raw, np.uint8).reshape(H, W, 4)[:, :, [2, 1, 0]]
                im = Image.fromarray(a); im.thumbnail((384, 230)); imgs[want[i]] = im
            dll.BinkNextFrame(h)
        dll.BinkClose(h); os.remove(p)
    TW, TH, COLS, ROWS = 384, 230, 5, 4
    order = sorted(imgs)
    for s in range(0, len(order), COLS * ROWS):
        sheet = Image.new('RGB', (COLS * TW, ROWS * (TH + 30)), (40, 40, 40)); d = ImageDraw.Draw(sheet)
        for j, n in enumerate(order[s:s + COLS * ROWS]):
            r = rows[n]; x = (j % COLS) * TW; y = (j // COLS) * (TH + 30)
            sheet.paste(imgs[n], (x + (TW - imgs[n].width) // 2, y + 30))
            d.text((x + 3, y + 2), '#%d %s f%s-%s' % (n, r['id'], r['first'], r['last']), fill='yellow')
            d.text((x + 3, y + 15), 'before: %s | after: %s' % (describe(r['prev_info']), describe(r['next_info'])), fill='white')
            cw.writerow([n, r['id'], r['first'], r['last'], r['prev_info'], r['next_info']])
        sheet.save(out + 'r_%03d.jpg' % (s // (COLS * ROWS)), quality=85)
    print('cells', len(order), 'sheets', (len(order) + COLS * ROWS - 1) // (COLS * ROWS))


if __name__ == '__main__':
    main()
