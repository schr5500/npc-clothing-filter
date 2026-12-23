"""the shots read last (vid/r_found.json) on top of vid/spans_v4s.csv -> vid/spans_v5.csv"""
import csv,json,pickle,collections
from merge1 import lv,cs
NO={95,96,117,119,160,194,198,224,350,351,364,370,520}; L=pickle.load(open('vid/r.pkl','rb')); S=collections.defaultdict(dict)
for r in csv.DictReader(open('vid/spans_v4s.csv',encoding='utf8')):
    for f in range(int(r['first']),int(r['last'])+1): S[r['id']][f]=int(r['info'])
n=0
for x in json.load(open('vid/r_found.json',encoding='utf8')):
    for w in x['wrong']:
        if w['n'] in NO: continue
        i,_,a,b,_=L[w['n']]; v=lv(w['right_w'])<<8|lv(w['right_m'])<<16|cs(w['right_cats'].replace('+',' '))
        for f in range(a,b+1): S[i][f]=v
        n+=1
for i,a,b,v in(('m235',755,769,0x600),('s197',195,208,0x600)):   # a selfie shot no reader had: halter top, bare midriff behind
    for f in range(a,b+1): S[i][f]=S[i].get(f,0)|v
out=[]
for i,d in S.items():
    for b in range(24):                      # no flicker: gaps of up to 10 frames in a tag are closed
        q=sorted(f for f,v in d.items() if v>>b&1)
        for u,v in zip(q[:-1],q[1:]):
            if 1<v-u<=11:
                for f in range(u,v): d[f]=d.get(f,0)|1<<b
    fs=sorted(f for f,v in d.items() if v); k=0
    while k<len(fs):
        e=k
        while e+1<len(fs) and fs[e+1]==fs[e]+1 and d[fs[e+1]]==d[fs[k]]: e+=1
        out.append((i,fs[k],fs[e],d[fs[k]])); k=e+1
order=[r['id'] for r in csv.DictReader(open('../scenes/videos.csv',encoding='utf8'))]; out.sort(key=lambda r:(order.index(r[0]),r[1]))
g=csv.writer(open('vid/spans_v5.csv','w',newline='')); g.writerow(['id','first','last','info']); g.writerows(out); print('shots applied',n,'spans',len(out),'videos',len({r[0] for r in out}))
