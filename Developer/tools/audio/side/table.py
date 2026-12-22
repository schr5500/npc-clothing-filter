"""mute_side.bin: the spans of mute_merged.csv and spans_final.csv; triggers unique among the packets of every sound, now with the
narration channel of the ordinary cutscenes too (jobs_side.csv). mutetable.exe is the one of scenes_work, unchanged."""
import subprocess, snd
W = '../scenes_work/'; S2 = snd.T
def main(extra='spans_final.csv', out='mute_side'):
    open('jobs_side.csv', 'w', newline='\n').write(''.join('C,%s,3,0\n' % o for o in sorted(snd.DUR) if snd.DUR[o]['nch'] == 4 and snd.src(o) == 'C'))
    open(out + '.csv', 'w', newline='\n').write(open(W + 'mute_merged.csv').read() + ''.join(open(x).read() for x in extra.split()))
    jobs = [S2 + 'asr/jobs_%s.csv' % x for x in ('conv', 'ambient', 'story', 'cut', 'cut1', 'cut2')] + [W + 'jobs_new.csv', 'jobs_side.csv']
    subprocess.run([snd.os.path.abspath(W + 'mutetable/target/release/mutetable.exe'), out + '.csv', out + '.bin', *jobs], check=True, creationflags=0x40)
    from replay import load
    a, b = load(W + 'mute_merged.bin'), load(out + '.bin')
    print('old', len(a), 'new', len(b), 'removed', len(a.keys() - b.keys()), 'added', len(b.keys() - a.keys()), 'changed', sum(a[k] != b[k] for k in a.keys() & b.keys()))
