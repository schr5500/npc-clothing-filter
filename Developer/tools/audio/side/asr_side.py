"""Word times (large-v3-turbo, as cutscene_asr.py did for channel 0) for channels 1 and 2 of every ordinary
4-channel cutscene sound of story000. -> asr/out_side_0.jsonl. Resumes."""
import os, json, time
os.environ['HF_HUB_OFFLINE'] = '1'
from concurrent.futures import ProcessPoolExecutor
def init():
    import snd; snd.low()
def get(j):
    import snd; import numpy as np
    a = snd.audio(*j); return j, (np.clip(a, -1, 1) * 32767).astype(np.int16)
F = 'asr/out_side_0.jsonl'
def main():
    import snd, numpy as np
    for d in ('cublas', 'cudnn'):
        p = os.path.join(os.environ['LOCALAPPDATA'], r'Programs\Python\Python312\Lib\site-packages\nvidia', d, 'bin')
        if os.path.isdir(p): os.add_dll_directory(p); os.environ['PATH'] = p + ';' + os.environ['PATH']
    from faster_whisper import WhisperModel, BatchedInferencePipeline
    snd.low()
    done = {json.loads(l)['k'] for l in open(F, encoding='utf8')} if os.path.exists(F) else set()
    todo = [(o, c) for o in sorted(snd.DUR) if snd.DUR[o]['nch'] == 4 and snd.src(o) == 'C' for c in (1, 2) if 'C:%s:%d' % (o, c) not in done]
    print(len(todo), 'channels', flush=True)
    pipe = BatchedInferencePipeline(WhisperModel('large-v3-turbo', device='cuda', compute_type='float16', local_files_only=True))
    out = open(F, 'a', encoding='utf8'); t0 = time.time(); tot = 0; n = 0
    with ProcessPoolExecutor(6, initializer=init) as ex:
        for i in range(0, len(todo), 12):
            for (o, c), a in ex.map(get, todo[i:i + 12]):
                a = a.astype(np.float32) / 32768; tot += len(a) / 16000; ws = []
                if len(a) >= 16000:
                    segs, _ = pipe.transcribe(a, language='en', batch_size=16, beam_size=1, word_timestamps=True)
                    ws = [[round(w.start, 3), round(w.end, 3), w.word, round(w.probability, 3)] for s in segs for w in (s.words or [])]
                out.write(json.dumps(dict(k='C:%s:%d' % (o, c), d=round(len(a) / 16000, 2), w=ws)) + '\n'); out.flush(); n += 1
            print(n, round(tot), 's in', round(time.time() - t0), flush=True)
    print('done')
if __name__ == '__main__': main()
