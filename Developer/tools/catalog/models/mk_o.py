S=r'C:\NPC-Work\link2'+'\\'
exec(open(S+'orph.py').read().split("usedq=")[0])
O=set(pickle.load(open(S+'orph.pkl','rb')));W={}
allq={v for r in recs.values() if r[3] for v in r[3]};use=collections.Counter()
for off,(n,g_,e,t,f) in da.items():
 if core(n) in O:
  for p,k,v in e:use[v]+=1;W.setdefault(v,('O',2 if v in allq else 0,core(n)))
print('orphan ids',len(W),'in item records',sum(v in allq for v in W),use.most_common(4))
W.pop(0x5d7a3a87cc19967d,None);W={k:v for k,v in W.items() if use[k]<200 and k>>40}
pickle.dump(W,open(S+'w123o.pkl','wb'));print(len(W))
