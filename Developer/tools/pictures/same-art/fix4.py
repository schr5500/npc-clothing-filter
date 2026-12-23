"""the mistakes the checkers found (chk/found.json), settled, given to every copy of the same art -> final4.pkl, vid/fix.pkl"""
import json,pickle,glob,collections
from merge1 import lv,cs
F=pickle.load(open('final3.pkl','rb')); T=pickle.load(open('tags.pkl','rb')); G=pickle.load(open('keys.pkl','rb')); L=pickle.load(open('chk/list.pkl','rb')); R=json.load(open('chk/found.json',encoding='utf8'))
K={k:h for h,ks in G.items() for k in ks}; grp={}
for l in open('../../../Research175/source/fixtures/same_art.txt'):
    g=[K[int(k,16)] for k in l.split()]
    for h in g: grp[h]=g
NO={84,132,821,340}; M=0xc8c800; done=collections.Counter()
def put(n,v,cats):
    for h in grp.get(L[n],[L[n]]): F[h]=F[h]&~(M|15)|v&M|cats; done['pictures']+=1
fixed=set()
for x in R[:6]:
    for w in x['wrong']:
        if w['n'] in NO: continue
        c=cs(w['right_cats']); n=w['n']; c|={832:8}.get(n,0); put(n,lv(w['right_w'])<<8|lv(w['right_m'])<<16,c); fixed.add(n)
def bits(ns,b):
    for n in ns:
        for h in grp.get(L[n],[L[n]]): F[h]|=b
bits((160,164,490,505,105,239,244,344,477,589,644),1); bits((774,854,1281,80,201,222,731,733,868),8); bits((573,556),1); bits((531,604,628,647),1); bits((488,686),8); bits((201,222),0x800|0x80000); bits((306,352,392),0x80000); bits((558,570,604,628),0x280000); bits((332,431,477),0x800); bits((976,1127,1146,1182,1109,114,180),0x8000)
for h in F:
    if h.startswith('575fca'): F[h]&=~8
pickle.dump(F,open('final4.pkl','wb')); print(done)
fx={}
for x in R[6:]:
    for w in x['wrong']:
        if w['n'] not in (1915,8825): fx[w['n']]=(lv(w['right_w'])<<8|lv(w['right_m'])<<16,cs(w['right_cats']))
pickle.dump(fx,open('vid/fix.pkl','wb')); print(len(fx))
O=[]
for f in ['areas.pkl',*glob.glob('b_*.pkl')]: O+=pickle.load(open(f,'rb'))
bad=[]
for o in O:
    for a,b,sa,sb in((o[0],o[1],o[3],o[4]),(o[1],o[0],o[4],o[3])):
        if sa[0]>.85 and sa[2]>.15 and F[a]&~F[b]&0xc8c80f and F[a]!=T[a][1]: bad.append((a[:6],b[:6],'%06x'%F[a],'%06x'%F[b],round(sa[0],2),round(sb[0],2)))
print(len(bad)); [print(*b) for b in sorted(set(bad),key=lambda t:t[1])[:60]]
