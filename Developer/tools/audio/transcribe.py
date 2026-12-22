"""Transcribe a job manifest shard. Usage: transcribe.py <jobs> <shard> <nshards> [limit]
Output asr/out_<jobs>_<shard>.jsonl: {"k":"A:off:idx","d":sec,"t":text,"w":[[s,e,word,p],...]} (times from clip start).
Resumable: keys already in the output are skipped."""
import sys, os, csv, json, time
_sp = r'C:\Python312\Lib\site-packages\nvidia'
for _d in ('cublas', 'cudnn'):
    os.add_dll_directory(_sp + '\\' + _d + '\\bin'); os.environ['PATH'] = _sp + '\\' + _d + '\\bin;' + os.environ['PATH']
D = r'C:\NPC-Work\stage2\audio' + '\\'
sys.path.insert(0, D)
import numpy as np
from multiprocessing import Pool
ARCH = {'A': r'C:\Game\audio.rpf', 'S': r'C:\Game\pack\story000\story000.rpf'}
_m = {}
def dec(job):
    import awc, opusdec
    src, off, idx, n = job
    if src not in _m: _m[src] = awc.open_arch(ARCH[src])
    try:
        x, _ = opusdec.decode_packets(opusdec.stream_packets(_m[src], int(off, 16), int(idx)))
        a = opusdec.to16k(x)[:28 * 16000]
    except Exception as e:
        a = np.zeros(0, np.float32)
    return job, a
def main():
    name, shard, nsh = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    limit = int(sys.argv[4]) if len(sys.argv) > 4 else 0
    jobs = [r for i, r in enumerate(csv.reader(open(D + 'asr\\jobs_%s.csv' % name))) if i % nsh == shard]
    out = D + 'asr\\out_%s_%d.jsonl' % (name, shard)
    done = set()
    if os.path.exists(out):
        for l in open(out, encoding='utf-8'):
            try: done.add(json.loads(l)['k'])
            except Exception: pass
    jobs = [j for j in jobs if '%s:%s:%s' % tuple(j[:3]) not in done]
    if limit: jobs = jobs[:limit]
    from faster_whisper import WhisperModel
    model = WhisperModel('large-v3-turbo', device='cuda', compute_type='float16')
    f = open(out, 'a', encoding='utf-8')
    GAP = np.zeros(int(0.8 * 16000), np.float32)
    t0 = time.time(); audio = 0.0; nclips = 0
    from faster_whisper import BatchedInferencePipeline
    pipe = BatchedInferencePipeline(model)
    SL = 30 * 16000
    pend = []
    def flush_batch():
        if not pend: return
        big = np.zeros(SL * len(pend), np.float32); ts = []
        for k, (w, _) in enumerate(pend):
            big[k * SL:k * SL + len(w)] = w; ts.append({'start': k * 30.0, 'end': k * 30.0 + len(w) / 16000})
        segs, _ = pipe.transcribe(big, language='en', clip_timestamps=ts, vad_filter=False, batch_size=16,
                                  beam_size=1, word_timestamps=True)
        ws = [(x.start, x.end, x.word, x.probability) for sg in segs for x in (sg.words or [])]
        for k, (_, lay) in enumerate(pend):
            for a, b, job in lay:
                a0, b0 = k * 30 + a, k * 30 + b
                mine = [w for w in ws if a0 - 0.15 <= (w[0] + w[1]) / 2 < b0 + 0.15]
                f.write(json.dumps({'k': '%s:%s:%s' % tuple(job[:3]), 'd': round(b - a, 3),
                                    't': ''.join(w[2] for w in mine).strip(),
                                    'w': [[round(max(0, w[0] - a0), 3), round(max(0, w[1] - a0), 3), w[2], round(w[3], 3)] for w in mine]}) + '\n')
        f.flush(); pend.clear()
    def run(win, lay):
        pend.append((np.concatenate(win), lay))
        if len(pend) >= 64: flush_batch()
    with Pool(6) as pool:
        win, lay, n = [], [], 0
        def bounded():
            # Decode at most 3000 clips ahead of the GPU (imap alone has no back-pressure).
            for c in range(0, len(jobs), 3000):
                for x in pool.map(dec, jobs[c:c + 3000], chunksize=32):
                    yield x
        for job, a in bounded():
            nclips += 1; audio += len(a) / 16000
            if len(a) < 1600:   # < 0.1 s: nothing to say
                f.write(json.dumps({'k': '%s:%s:%s' % tuple(job[:3]), 'd': round(len(a) / 16000, 3), 't': '', 'w': []}) + '\n'); continue
            if n + len(a) > 28 * 16000 and win:
                run(win, lay); win, lay, n = [], [], 0
            lay.append((n / 16000, (n + len(a)) / 16000, job)); win += [a, GAP]; n += len(a) + len(GAP)
            if nclips % 5000 == 0:
                dt = time.time() - t0
                print('%d/%d clips, %.1f h audio, x%.0f' % (nclips, len(jobs), audio / 3600, audio / dt), flush=True)
        if win: run(win, lay)
        flush_batch()
    dt = time.time() - t0
    print('done %d clips %.2f h audio in %.0f s x%.0f' % (nclips, audio / 3600, dt, audio / max(dt, 1)), flush=True)
if __name__ == '__main__':
    main()
