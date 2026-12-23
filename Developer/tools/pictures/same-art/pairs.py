"""settled pairs of pictures that share art (chk/df_found.json), for every copy: final6.pkl -> final7.pkl"""
import json,pickle,os
from merge1 import lv,cs
from rest import wd,grp
F=pickle.load(open('final6.pkl','rb')); Q=pickle.load(open('chk/df_first.pkl','rb')); SEAL={47,48,56}   # the tiny figure of a town seal on a police badge: left without a tag
def put(h,v):
    n=0
    for x in grp.get(h,[h]): n+=F[x]!=v; F[x]=v
    return n
n=0; done={}
for r in json.load(open('chk/df_found.json',encoding='utf8')):
    for c in r['changes']:
        if c['pair'] in SEAL: continue
        a,b,_=Q[c['pair']]; h=a if c['side']=='a' else b; t=c['right']; v=lv(t['w'])<<8|lv(t['m'])<<16|cs(t['cats'])|wd(t['words'])<<4
        if h in done and done[h]!=v: print('two answers',c['pair'],h[:6],'%06x %06x'%(done[h],v)); v|=done[h]
        done[h]=v; n+=put(h,v)
if os.path.exists('pairs_more.py'):
    from pairs_more import MORE,ONE
    for k,v in MORE.items():
        for h in [x for x in F if x.startswith(k)]: n+=put(h,v)
for k,v in ONE.items():
    for h in [x for x in F if x.startswith(k)]: n+=F[h]!=v; F[h]=v
pickle.dump(F,open('final7.pkl','wb')); print('changed',n,'tagged',sum(1 for v in F.values() if v))
