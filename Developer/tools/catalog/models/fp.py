exec(open(r"C:\NPC-Work\link2\pso.py").read().split("if __name__")[0])
import pickle
S=OUT+r'..\link2'+'\\';T=pickle.load(open(S+'want.pkl','rb'));sol,un=pickle.load(open(S+'sol.pkl','rb'))
starts=[x['offset'] for x in IDX if x['type']=='aaaaaaaa' and x['first']=='5053494e']
FP=collections.defaultdict(dict);IDS={}
for s in starts:
 o,b,sp=container(s,40);n=be(b,4)
 if n>len(b):continue
 bl=[];i=8
 while b[i+8:i+16]==b'\xaa'*8:bl.append(struct.unpack_from('<II',b,i));i+=16
 # blocks numbered from 1, in order; the last header row is the root
 of=[];z=i
 for a,c in bl:of.append((z,c));z+=c
 a=struct.unpack('<%dQ'%(n//8),b[:n//8*8])
 for p in range(i//8,n//8-9):
  if a[p] in T and a[p+1]==1 and a[p+4]==a[p]:
   ptr=a[p+2];c=a[p+3]&0xffff;k=ptr&0xfff
   if not 1<=k<=len(of):continue
   e0=of[k-1][0]+(ptr>>23)*8;L={}
   for j in range(c):
    if e0+24*j+24>n:break
    q,key,m=struct.unpack_from('<QQQ',b,e0+24*j);kk=q&0xfff
    if not 1<=kk<=len(of) or key>>32:L={};break
    y=of[kk-1][0]+(q>>22)*4 if 0 else of[kk-1][0]+(q>>23)*8;m&=0xffff
    if y+4*m<=n:L[key]=struct.unpack_from('<%dI'%m,b,y)
   if L:FP[a[p]].update(L);IDS[a[p]]=a[p+5:p+8]
print('models with a list',len(FP),'unknown among them',sum(q in FP for q in un),'of',len(un))
print(collections.Counter('%08x'%k for l in FP.values() for k in l).most_common(12))
hc=collections.Counter(h for l in FP.values() for v in l.values() for h in set(v));print('distinct hashes',len(hc),[('%08x'%h,n) for h,n in hc.most_common(8)])
pickle.dump((dict(FP),IDS),open(S+'fp.pkl','wb'))
D_,I=pickle.load(open(S+'tok.pkl','rb'));recs=pickle.load(open(OUT+'models.pkl','rb'));da=pickle.load(open(OUT+'drall.pkl','rb'))
print('id3 word',collections.Counter(hex(v[2]) for v in IDS.values()).most_common(5))
al=set().union(*(t for _,_,t in D_));print('hashes that occur in some drawable',sum(h in al for h in hc))
for q in list(FP)[:2]:print('%016x'%q,{'%08x'%k:['%08x'%x for x in v] for k,v in FP[q].items()})
