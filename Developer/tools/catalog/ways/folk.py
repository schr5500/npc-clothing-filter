"""Who resembles whom: tags and names the game gives its people + the clothes they wear. Tested by hiding half of each person's looks."""
exec(open('inv.py').read().split("print('garments'")[0])
import csv,random,numpy as np,sys
from scipy import sparse as sp
PP={int(r['model_key'],16):r for r in csv.DictReader(open('C:/NPC-Work/population-profiles.csv',encoding='utf-8-sig'))}
KS=sorted(W,key=lambda t:t[0]); looks=[]; msex=[]
for kf in KS:
    v=[]; sx=collections.Counter()
    for i,s in W[kf].items():
        ids=[x[0] for x in mem.get(s,()) if x[0] in row and row[x[0]][5] not in(0,8,9,18)]
        for x in ids: sx[row[x][4]]+=1
        v.append((s,{fam(x) for x in ids}))
    looks.append(v); msex.append(max((1,2),key=lambda s:sx[s]) if sx[1]+sx[2] else 0)
def feats(k):
    r=PP.get(k); o=set()
    if not r: return o
    o|={'t:'+t for t in r['tags'].split() if t not in('male','female')}
    n=r['model']; p=n.split('_')
    if len(p)>6 and p[0]=='a': o|={'age:'+p[2],'area:'+p[3],'who:'+p[4],'st:'+p[5],'m:'+p[-2]}
    elif len(p)>=5 and p[0] in'sgm': o|={'who:'+p[4]} if p[0]!='g' else {'gang:'+p[3]}
    elif ' ' in n: o|={'w:'+w for w in re.findall(r'[A-Za-z]{3,}',n) if w not in('NPC',)}
    return o
Ft=[feats(k) for k,_ in KS]
def mat(rows):
    voc={}; I=[];J=[]
    for i,s in enumerate(rows):
        for x in s: I.append(i); J.append(voc.setdefault(x,len(voc)))
    M=sp.csr_matrix((np.ones(len(I)),(I,J)),(len(rows),len(voc))); df=np.asarray((M>0).sum(0)).ravel(); M=M@sp.diags(np.log((len(rows)+1)/(df+.5))); nr=np.sqrt(np.asarray(M.multiply(M).sum(1)).ravel()); nr[nr==0]=1
    return sp.diags(1/nr)@M
sxv=np.array(msex)
def sim(clothes,a):
    A=mat(Ft); B=mat(clothes); S=(1-a)*(A@A.T).toarray()+a*(B@B.T).toarray(); S[sxv[:,None]!=sxv[None,:]]=-1; np.fill_diagonal(S,-1); return S
if __name__=='__main__':
    rng=random.Random(5); half=[];hid=[]
    for v in looks:
        v=list(v); rng.shuffle(v); h=len(v)//2; half.append(set().union(*[f for _,f in v[h:]]) if v[h:] else set()); hid.append(v[:h])
    pop={s:collections.Counter(f for i,h in enumerate(half) if msex[i]==s for f in h) for s in(0,1,2)}
    print('people',len(KS),collections.Counter(msex),'with features',sum(bool(f) for f in Ft))
    for a in(0,.3,.5,.7,1):
        S=sim(half,a); o=[]
        for K in(5,10,20,40):
            hit=tot=base=0; size=[]
            for i in range(len(KS)):
                if len(looks[i])<6: continue
                nb=[j for j in np.argsort(-S[i])[:K] if S[i,j]>0.02]; t=half[i].union(*[half[j] for j in nb]) if nb else half[i]; size.append(len(t))
                top={f for f,_ in pop[msex[i]].most_common(len(t))}
                for _,fs in hid[i]:
                    for f in fs: tot+=1; hit+=f in t; base+=f in top
            o.append('K%d hit %.0f%% popular %.0f%% families %d'%(K,100*hit/tot,100*base/tot,np.median(size)))
        print('clothes weight',a,' | '.join(o))
