import json,re,glob
from track2 import BADW
D=json.load(open('still.json')); want={(v,d[0]) for v in D for d in D[v] if not BADW.search(d[2]) and not re.search(r'^butt|sexual_none|ire-ass|^spic$|^assåb|^tit',d[2],re.I)}
L=open('xagain.tsv',encoding='utf8').read().splitlines() if glob.glob('xagain.tsv') else []; n=len(L)
for f in glob.glob('pass3/al_*.tsv'):
    for l in open(f,encoding='utf-8-sig'):
        m=re.search(r'([ms]\d{3})_(\d+)\.jpg',l)
        if m and (m[1],int(m[2])) in want: L.append(l.rstrip('\r\n'))
open('xagain.tsv','w',encoding='utf8').write('\n'.join(L)+'\n'); print(len(want),n,'->',len(L)); print(' '.join(sorted({v for v,_ in want})))
open('redo.txt','w').write(' '.join(sorted({v for v,_ in want})))
