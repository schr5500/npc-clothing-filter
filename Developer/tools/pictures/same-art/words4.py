"""word tags from the readers (rev4) and the settled doubts, given to every copy of the same art: final4.pkl -> final5.pkl"""
import json,pickle,collections
from final import wb
C={'strong':1,'slur':2,'mild':4,'sexual':8}; F=pickle.load(open('final4.pkl','rb')); L=pickle.load(open('rev4_list.pkl','rb')); G=pickle.load(open('keys.pkl','rb')); Q,W=pickle.load(open('wd.pkl','rb'))
B={n:c for n,(t,c,s) in W.items()}; bits=lambda x:wb(x['text'])|sum(C[c] for c in set(x['cats']))
S={x['n']:x for r in json.load(open('rev4/settled.json',encoding='utf8')) for x in r['items']}; miss=[n for n,_ in Q if n not in S]; assert not miss,miss
for n,x in S.items(): B[n]=bits(x) if x['readable'] and x['text'] else 0
K={k:h for h,ks in G.items() for k in ks}; grp={}
for l in open('../../../Research175/source/fixtures/same_art.txt'):
    g=[K[int(k,16)] for k in l.split() if int(k,16) in K]
    for h in g: grp[h]=g
st=collections.Counter(); out=[]
for n,h in enumerate(L):
    b=B.get(n,0)
    for x in grp.get(h,[h]):
        o=F[x]>>4&15
        if o!=b: st['more' if b&~o else 'less']+=1; out.append((n,x[:6],f'{o:x}>{b:x}',S.get(n,{}).get('text') or W.get(n,('',))[0])) ; st['newly tagged']+=not F[x]
        F[x]=F[x]&~0xf0|b<<4
pickle.dump(F,open('final5.pkl','wb')); print(dict(st),'tagged',sum(1 for v in F.values() if v)); [print(*o) for o in out if int(o[2][0],16)&~int(o[2][2],16)]
