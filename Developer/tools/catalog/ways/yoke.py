# shirts whose measured shape has no collar or yoke (the upper back, above the shoulder blades, bare) though the sort always has one
from draw import *
import json
J=[json.loads(l) for l in open('C:/NPC-Work/Stress/atlas/atlas.jsonl')]
pic=collections.defaultdict(list)
for j in J:
    for x in j['worn']: pic[fam(int(x,16))].append('p%03d/%d'%(j['pic'],j['pos']))
A_={}
for s in(1,2):
    p=B_[s]; x=p[:,0]; t=x[RG[s,2]].max(); A_[s]=(x>t-.10)&(x<t+.02)&(abs(p[:,1])<.10)&(p[:,2]>0)
c=collections.defaultdict(list)
for i in row:
    r=row[i]
    if r[27] in(25,26,27,28,29,30,31,32) and r[4] in(1,2) and G[i][4]!=0xffff and r[6]&1 and not r[6]&2 and MS[G[i][4]]==r[4]:
        m=ptsof(MK[G[i][4]],r[4]); c[r[4],fam(i)].append((round(100*(~m[A_[r[4]]]).mean()),r[18],use[i],i))
for k,v in sorted(c.items(),key=lambda t:-sum(x[2] for x in t[1])):
    b=[x for x in v if x[0]>50]
    if b: print(k,'items',len(v),'bare upper back',len(b),'%d%%'%b[0][0],'shoulders',b[0][1],'uses',sum(x[2] for x in b),pic.get(k[1],[])[:3],'%08x'%b[0][3])
