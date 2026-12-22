r"""Mute tables side by side on the same flagged clips: simulate the runtime mute, transcribe again
(Whisper on the GPU), and count the flagged words still heard and the other words lost.
Usage: verify_mute2.py <n clips> <mute.bin> [<mute.bin> ...]"""
import sys, os, struct, random, re, collections
_sp = os.path.join(os.path.dirname(os.__file__), 'site-packages', 'nvidia')
for _d in ('cublas', 'cudnn'):
    os.add_dll_directory(_sp + '\\' + _d + '\\bin'); os.environ['PATH'] = _sp + '\\' + _d + '\\bin;' + os.environ['PATH']
D = os.path.dirname(os.path.abspath(__file__)) + '\\'
sys.path.insert(0, D)
import awc, opusdec, importlib.util
_s = importlib.util.spec_from_file_location('spans_here', D + 'spans.py'); SP = importlib.util.module_from_spec(_s); _s.loader.exec_module(SP)
from faster_whisper import WhisperModel
SILENCE = bytes([0xF8, 0xFF, 0xFE])


def fnv(b):
    h = 0xcbf29ce484222325
    for x in b: h = ((h ^ x) * 0x100000001b3) & 0xFFFFFFFFFFFFFFFF
    return h


def table(fn):
    raw = open(fn, 'rb').read(); n = struct.unpack_from('<I', raw, 8)[0]
    keys = struct.unpack_from('<%dQ' % n, raw, 12); meta = struct.unpack_from('<%dI' % n, raw, 12 + 8 * n)
    return dict(zip(keys, meta))


def muted(pk, T):
    skip = cnt = 0; out = []
    for p in pk:
        m = T.get(fnv(p))
        if m is not None: skip, cnt = m & 255, (m >> 8) & 255
        if skip: skip -= 1; out.append(p); continue
        if cnt: cnt -= 1; out.append(SILENCE); continue
        out.append(p)
    return out


def words(t):
    return [w for w in SP.toks_of(t)]


def main():
    n = int(sys.argv[1]); tabs = [(os.path.basename(f), table(f)) for f in sys.argv[2:]]
    fl = [l.rstrip('\n').split('\t') for l in open(D + 'flagged.tsv', encoding='utf-8') if l[0] in 'AS']
    random.seed(11); pick = random.sample(fl, n)
    ARCH = {'A': awc.ARCH, 'S': awc.ARCH.replace('audio.rpf', r'pack\story000\story000.rpf')}
    mm = {k: awc.open_arch(v) for k, v in ARCH.items()}
    model = WhisperModel('large-v3-turbo', device='cuda', compute_type='float16')
    st = {name: collections.Counter() for name, _ in tabs}
    ex = {name: [] for name, _ in tabs}
    for key, marked, bits in pick:
        src, off, idx = key.split(':')
        pk = opusdec.stream_packets(mm[src], int(off, 16), int(idx))
        # Words that should stay: the marked transcript without the [flagged] ones.
        keep = collections.Counter(words(re.sub(r'\[[^\]]*\]', ' ', marked)))
        for name, T in tabs:
            x, _ = opusdec.decode_packets(muted(pk, T))
            segs, _ = model.transcribe(opusdec.to16k(x), language='en', beam_size=1, condition_on_previous_text=False)
            t = ''.join(s.text for s in segs).strip(); ws = words(t)
            heard = [w for w in ws if '*' not in w and SP.bits_of(w)]   # starred: Whisper guessed it from context, not heard
            got = collections.Counter(ws)
            lost = sum((keep - got).values())
            c = st[name]; c['clips'] += 1; c['keep words'] += sum(keep.values()); c['lost words'] += lost
            c['clips still flagged'] += bool(heard)
            if lost and os.environ.get('SHOW') != 'heard': ex[name].append((marked[:110], t[:110]))
            if heard and os.environ.get('SHOW') == 'heard': ex[name].append((marked[:110], t[:110] + '  ' + str(heard)))
    for name, c in st.items():
        print(name, dict(c), 'kept %.1f%%' % (100 - 100 * c['lost words'] / max(1, c['keep words'])))
        for a, b in ex[name][:int(os.environ.get('SHOWN', '8'))]:
            print('   IN :', a.encode('ascii', 'replace').decode()); print('   OUT:', b.encode('ascii', 'replace').decode())


if __name__ == '__main__':
    main()
