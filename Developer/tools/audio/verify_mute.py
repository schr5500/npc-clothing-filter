"""Simulate the runtime mute on flagged clips, re-transcribe, and check the words are gone.
Usage: verify_mute.py <mute.bin> <n>"""
import sys, os, struct, random, json, re
_sp = r'C:\Python312\Lib\site-packages\nvidia'
for _d in ('cublas', 'cudnn'):
    os.add_dll_directory(_sp + '\\' + _d + '\\bin'); os.environ['PATH'] = _sp + '\\' + _d + '\\bin;' + os.environ['PATH']
D = r'C:\NPC-Work\stage2\audio' + '\\'
sys.path.insert(0, D)
import numpy as np, awc, opusdec, spans as SP
from faster_whisper import WhisperModel
SILENCE = bytes([0xF8, 0xFF, 0xFE])
def fnv(b):
    h = 0xcbf29ce484222325
    for x in b: h = ((h ^ x) * 0x100000001b3) & 0xFFFFFFFFFFFFFFFF
    return h
raw = open(sys.argv[1], 'rb').read(); n = struct.unpack_from('<I', raw, 8)[0]
keys = struct.unpack_from('<%dQ' % n, raw, 12); meta = struct.unpack_from('<%dI' % n, raw, 12 + 8 * n)
T = dict(zip(keys, meta))
fl = [l.split('\t') for l in open(D + 'flagged.tsv', encoding='utf-8') if l[0] in 'AS']
random.seed(7); pick = random.sample(fl, int(sys.argv[2]))
ARCH = {'A': awc.ARCH, 'S': r'C:\Game\pack\story000\story000.rpf'}
mm = {k: awc.open_arch(v) for k, v in ARCH.items()}
model = WhisperModel('large-v3-turbo', device='cuda', compute_type='float16')
gone = kept = 0; left = []
for key, marked, bits in pick:
    src, off, idx = key.split(':')
    pk = opusdec.stream_packets(mm[src], int(off, 16), int(idx))
    skip = cnt = 0; outp = []; muted = 0
    for p in pk:
        m = T.get(fnv(p))
        if m is not None: skip, cnt = m & 255, (m >> 8) & 255
        if skip: skip -= 1; outp.append(p); continue
        if cnt: cnt -= 1; outp.append(SILENCE); muted += 1; continue
        outp.append(p)
    x, _ = opusdec.decode_packets(outp)
    segs, _ = model.transcribe(opusdec.to16k(x), language='en', beam_size=1, condition_on_previous_text=False)
    t = ''.join(s.text for s in segs).strip()
    toks = SP.TOK.findall(t.lower())
    bad = [w for w in toks if SP.bits_of(w)]
    if bad: left.append((marked.strip(), t, bad))
    else: gone += 1
    kept += len(toks)
print('clips', len(pick), 'clean after mute', gone, 'still flagged', len(left))
for a, b, c in left[:25]: print(' BEFORE:', a[:100].encode('ascii', 'replace').decode(), '\n  AFTER:', b[:100].encode('ascii', 'replace').decode(), c)
