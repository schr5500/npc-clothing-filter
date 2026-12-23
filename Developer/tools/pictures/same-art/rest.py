"""corrections of the last reading (chk/rest.json) and of the copies compared at the end, for every copy: final5.pkl -> final6.pkl"""
import json,pickle,collections,re
from merge1 import lv,cs
from final import wb
F=pickle.load(open('final5.pkl','rb')); A=pickle.load(open('wl.pkl','rb')); G=pickle.load(open('keys.pkl','rb')); K={k:h for h,ks in G.items() for k in ks}; grp={}
WB={'strong':1,'slur':2,'mild':4,'sextalk':8}; wd=lambda s:sum(WB[x] for x in set(re.split(r'[ ,+]+',s.strip())) if x in WB)
for l in open('chk/same_art_before.txt'):
    g=[K[int(k,16)] for k in l.split() if int(k,16) in K]
    for h in g: grp[h]=g
try: from rest_no import NO,FIX,HASH,SURE
except ImportError: NO,FIX,HASH=set(),{},{}
st=collections.Counter(); out=[]
def put(h,v):
    for x in grp.get(h,[h]):
        if F[x]!=v: out.append((x[:6],'%06x>%06x'%(F[x],v))); st['changed']+=1; st['emptied']+=not v
        F[x]=v
for r in json.load(open('chk/rest.json',encoding='utf8')):
    for w in r['wrong']:
        n=w['n']
        if n in NO: continue
        o=F[A[n]]; v=lv(w['right_w'])<<8|lv(w['right_m'])<<16|cs(w['right_cats'])|wd(w['right_words'])<<4
        if not w['sure'] and n not in SURE: v|=o&0xc8c80f           # an unsure reader never takes away a strong level or an act
        put(A[n],v)
for n,v in FIX.items(): put(A[n],v)
for h,v in HASH.items():
    for x in F:
        if x.startswith(h): put(x,v)
if __name__=='__main__': pickle.dump(F,open('final6.pkl','wb')); print(dict(st),'tagged',sum(1 for v in F.values() if v))
