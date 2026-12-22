from base import *; import collections
TXT,H,T=load(); W="C:/NPC-Work/Tools/stage2/images/world2/"
S={}
for f in ('tier_A','tier_B','tier_C','tier_G'):
    for r in csv.DictReader(open(W+f+'.csv',encoding='utf8')):
        if r['png']: S[r['png'].replace('\\','/').split('/')[-1]]=r
pr={x[0]:x for x in pickle.load(open('prof.pkl','rb'))}
nf=0; c=collections.Counter(); sel=[]
for p,t in TXT.items():
    r=S.get(p.replace('\\','/').split('/')[-1])
    if not r: nf+=1; c['nf '+p.replace('\\','/').split('/')[-2]]+=1; continue
    m=max(int(r['w']),int(r['h'])); k=('text' if len(re.sub(r'[^A-Za-z]','',t))>=3 else 'none')
    c[(k,m)]+=1
    sel.append((p,r['archive'],int(r['tex_index']),m,k))
print(nf,sorted(c.items(),key=str)); pickle.dump(sel,open('sel.pkl','wb'))
