exec(open(r"C:\NPC-Work\link2\base.py").read())
S=OUT+r'..\link2'+'\\';sol,un=pickle.load(open(S+'sol.pkl','rb'));out,Q,fams=pickle.load(open(S+'cand.pkl','rb'));new=pickle.load(open(S+'variants.pkl','rb'))
SC=OUT+'..\\';C1=pickle.load(open(SC+r'geo\classified.pkl','rb'));C2=pickle.load(open(SC+r'suits\classified_suits.pkl','rb'))
def field(q):
 if Q.get(q):return sorted(Q[q]),'exact'
 if q in out:
  s,c,u=out[q];r=u or c
  if r:return r,'exact' if len(r)==1 else 'same name'
 return None,'no file'
M_={};why=collections.Counter()
u2={i:q for q,l in un.items() for i in l}
for i in P:
 if i in sol:M_[i]=(sol[i],'exact')
 elif i in u2:
  f,w=field(u2[i]);
  if f:M_[i]=(f,w)
  else:why['no file for the model']+=1
 elif i in new:
  f,w=(new[i],'exact') if isinstance(new[i],list) else field(new[i])
  if f:M_[i]=(f,w)
  else:why['variant, no file']+=1
 else:
  r=[f for p in byi.get(i,()) for h,c,t,q in chain(p,i)[:1] if q and q[2] in V for f in V[q[2]]] if byi.get(i) else []
  if r:M_[i]=(sorted(set(r)),'exact')
  else:why['no record' if not byi.get(i) else 'other']+=1
print('estimated',len(P),'linked',len(M_),collections.Counter(w for _,w in M_.values()),'left',dict(why))
F_=sorted({f for fs,_ in M_.values() for f in fs});st=collections.Counter()
def meas(f):
 o=C1.get(f) or C2.get(f)
 return 'none' if o is None else 'ok' if o.get('how')=='id' and o['score']<.05 else 'how=%s'%o.get('how')
for f in F_:
 m=re.search(r'_([fm][a-z]\d)_',f);st[m[1] if m else '?',meas(f)]+=1
print('files',len(F_),sorted(st.items()))
ni=collections.Counter('all measured' if all(meas(f)=='ok' for f in fs) else 'some' if any(meas(f)=='ok' for f in fs) else 'none' for fs,_ in M_.values());print('items by file state',ni)
no=[f for f in F_ if meas(f)!='ok'];print(len(no),[(f,meas(f),round((C1.get(f) or C2.get(f) or {'score':-1})['score'],3)) for f in no[::max(1,len(no)//25)]])
pickle.dump((M_,no),open(S+'final.pkl','wb'))
