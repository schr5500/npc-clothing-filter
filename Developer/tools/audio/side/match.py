"""For every word span of channel 0 of the ordinary 4-channel cutscenes: is the same sound on channel 1 / 2?
Speech band (300-4000 Hz), in the sound's own time (blocks repeat the end of the one before). -> match.csv:
key0,first,last,cats,ch, lag ms, corr at best lag, level of the channel dB, of the part that is alike dB (both against channel 0),
channel 0's own level dBFS, first,last in packets of that channel"""
import sys, collections
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from scipy.signal import butter, sosfilt
import snd
SR = 16000; LAG = 1600
SOS = butter(4, [300, 4000], 'band', fs=SR, output='sos')
def true(off, ch):
    """The channel in the sound's time (16 kHz), repeated pages left out."""
    p = len(snd.packets(off, ch)); a = snd.audio(off, ch); B = snd.blocks(off, ch); out = np.zeros(B[-1][1] // 3 + len(a) + 1, np.float32); end = 0
    for i, (n0, s0) in enumerate(B):
        n1 = B[i + 1][0] if i + 1 < len(B) else p
        x = a[n0 * 320:n1 * 320]; out[s0 // 3:s0 // 3 + len(x)] = x; end = s0 // 3 + len(x)
    return sosfilt(SOS, out[:end]).astype(np.float32)
def ptime(B, t):
    b = [x for x in B if x[1] / 48000 <= t + 1e-9][-1]; return b[0] / 50 + t - b[1] / 48000
def stime(B, t):
    b = [x for x in B if x[0] / 50 <= t + 1e-9][-1]; return b[1] / 48000 + t - b[0] / 50
def ncc(x, y, pad):
    """x (n) against y (n + 2 pad): best normalised correlation and its lag. Either sign (a mix may turn the phase)."""
    n = len(x); m = 1 << int(np.ceil(np.log2(n + len(y))))
    c = np.fft.irfft(np.fft.rfft(y, m) * np.conj(np.fft.rfft(x, m)), m)[:2 * pad + 1]
    e = np.concatenate([[0], np.cumsum(y.astype(np.float64) ** 2)]); e = np.sqrt(np.maximum(e[n:n + 2 * pad + 1] - e[:2 * pad + 1], 1e-12))
    r = c / (np.sqrt((x.astype(np.float64) ** 2).sum()) + 1e-9) / e; i = int(np.argmax(np.abs(r))); return float(r[i]), i - pad, float(e[i])
db = lambda v: 20 * np.log10(max(v, 1e-7))
def one(a):
    off, spans = a; snd.low(); B = {c: snd.blocks(off, c) for c in range(4)}; T = {c: true(off, c) for c in range(4)}; out = []
    for s, e, cat in spans:
        t0, t1 = stime(B[0], s / 50), stime(B[0], (e + 1) / 50); i, j = int(t0 * SR), int(t1 * SR); x = T[0][i:j]
        if len(x) < 800: continue
        r0 = np.sqrt((x ** 2).mean())
        for c in (1, 2, 3):
            y = T[c]; y = np.pad(y, (LAG, LAG + max(0, j - len(y))))[i:j + 2 * LAG]
            r, lag, en = ncc(x, y, LAG); rc = en / np.sqrt(len(x)); d = lag / SR
            f = int(max(0, ptime(B[c], max(0, t0 + d))) * 50 + 1e-6); g = max(f, -int(-ptime(B[c], max(0, t1 + d)) * 50 + 1e-6) - 1)
            out.append('C:%s:0,%d,%d,%d,%d,%.1f,%.3f,%.1f,%.1f,%.1f,%d,%d' % (off, s, e, cat, c, d * 1000, r, db(rc) - db(r0), db(rc * abs(r)) - db(r0), db(r0), f, g))
    return out
def main():
    S = collections.defaultdict(list)
    for l in open('../scenes_work/mute_merged.csv'):
        if l[:2] == 'C:':
            k, s, e, c = l.strip().split(','); _, off, ch = k.split(':')
            if ch == '0' and snd.DUR[off]['nch'] == 4: S[off].append((int(s), int(e), int(c)))
    print(len(S), 'files', sum(map(len, S.values())), 'spans', flush=True)
    with ProcessPoolExecutor(4) as ex, open('match.csv', 'w', newline='\n') as f:
        for r in ex.map(one, sorted(S.items())): f.write(''.join(x + '\n' for x in r))
    print('done')
if __name__ == '__main__': main()
