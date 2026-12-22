r"""Every frame of each video with people: a tiny 32x18 picture (for shot cuts) and, every 3rd frame,
NudeNet scores (for where exposure starts and ends between the 2-s tagged samples).
Usage: vdense.py <worker> <workers> [ids.txt]  ->  vtag\dense\<id>.npz  (fps, small[nf,18,32,3], nn[k,18] at frames 0,3,6..)"""
import ctypes as C, csv, os, sys
import numpy as np
from PIL import Image
import onnxruntime as ort
V = os.path.dirname(os.path.abspath(__file__)) + '\\'
S = os.path.dirname(V.rstrip('\\')) + '\\'
G = r'C:\Game' + '\\'
dll = C.WinDLL(r'bink2w64.dll')
dll.BinkOpen.restype = C.c_void_p; dll.BinkOpen.argtypes = [C.c_char_p, C.c_uint32]
for f in ['BinkDoFrame', 'BinkNextFrame', 'BinkClose']: getattr(dll, f).argtypes = [C.c_void_p]
dll.BinkCopyToBuffer.argtypes = [C.c_void_p, C.c_void_p, C.c_int32, C.c_uint32, C.c_uint32, C.c_uint32, C.c_uint32]
so = ort.SessionOptions(); so.intra_op_num_threads = 2
sess = ort.InferenceSession(S + r'pipdl\nudenet\320n.onnx', so, providers=['CPUExecutionProvider'])
iname = sess.get_inputs()[0].name
EVERY = 3


def nn(img):
    w, h = img.size; m = max(w, h); sq = Image.new('RGB', (m, m)); sq.paste(img, (0, 0))
    a = np.asarray(sq.resize((320, 320), Image.BILINEAR), dtype=np.float32) / 255.0
    return sess.run(None, {iname: a.transpose(2, 0, 1)[None]})[0][0][4:].max(axis=1)


def main():
    k, K = int(sys.argv[1]), int(sys.argv[2])
    v = list(csv.DictReader(open(S + 'videos.csv', encoding='utf-8')))
    mv = {int(r['offset'], 16): int(r['size']) for r in csv.DictReader(open(S + 'walk_movies.csv'))}
    st = {int(r['offset']): int(r['size']) for r in csv.DictReader(open(S + 'story_bink_raw.csv'))}
    tagged = {r['id'] for r in csv.DictReader(open(V + 'tags_final.csv', encoding='utf-8'))}
    if len(sys.argv) > 3:   # an id list instead: videos without tags, screened for short shots
        tagged = set(open(sys.argv[3]).read().split())
    todo = [r for r in v if r['id'] in tagged][k::K]
    os.makedirs(V + 'dense', exist_ok=True); os.makedirs(V + 'tmp', exist_ok=True)
    for r in todo:
        out = V + 'dense\\%s.npz' % r['id']
        if os.path.exists(out): continue
        off = int(r['offset'], 16)
        if r['archive'] == 'movies.rpf': rpf, n = G + 'movies.rpf', mv.get(off)
        else: rpf, n = G + r'pack\story000\story000.rpf', st.get(off)
        if not n: print('no size', r['id'], flush=True); continue
        with open(rpf, 'rb') as f: f.seek(off); data = f.read(n)
        p = V + 'tmp\\d%s.bk2' % r['id']; open(p, 'wb').write(data)
        h = dll.BinkOpen(p.encode(), 0)
        if not h: print('open fail', r['id'], flush=True); os.remove(p); continue
        W, H, NF = (C.c_uint32 * 3).from_address(h)
        fr, frd = (C.c_uint32 * 2).from_address(h + 20); fps = fr / frd if frd else 30.0
        buf = C.create_string_buffer(W * H * 4)
        small = np.zeros((NF, 18, 32, 3), np.uint8); scores = []
        for i in range(NF):
            dll.BinkDoFrame(h)
            dll.BinkCopyToBuffer(h, buf, W * 4, H, 0, 0, 3)
            a = np.frombuffer(buf.raw, np.uint8).reshape(H, W, 4)[:, :, [2, 1, 0]]
            img = Image.fromarray(a)
            small[i] = np.asarray(img.resize((32, 18), Image.BOX))
            if i % EVERY == 0: scores.append(nn(img))
            if i < NF - 1: dll.BinkNextFrame(h)
        dll.BinkClose(h); os.remove(p)
        np.savez_compressed(out, fps=np.float32(fps), small=small, nn=np.array(scores, np.float16))
        print('done', r['id'], NF, flush=True)
    print('ALL DONE', flush=True)


if __name__ == '__main__':
    main()
