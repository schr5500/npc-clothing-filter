src=open(r"C:\NPC-Work\link2\sig.py").read().split("# known pairs:")[0];exec(src)
M_,no=pickle.load(open(S+'final.pkl','rb'));out,Q2,_=pickle.load(open(S+'cand.pkl','rb'));nr,sib=pickle.load(open(S+'nor3.pkl','rb'));new=pickle.load(open(S+'variants.pkl','rb'))
TAG,mem=pickle.load(open(OUT+r'..\suits\db.pkl','rb'));use=collections.Counter(i for x in mem.values() for i in {k for k,_,_ in x})
L=pickle.load(open(OUT+'all-items-link.pkl','rb'))
allf=sorted({re.sub(r'_(full|high|low|med|medium|vlow)$','',v[0]) for v in da.values() if v[0].endswith('_full')})
for f in allf:
 m=RX.match(f)
 if m:
  for k in range(2,len(m[1])-2):N.setdefault(joaat(m[1][k:]),m[1][k:])
print('1765:',[N.get(h) for h in (0x6d368e37,0xcec86bca,0x95479678,0x09b679f7)])
free=lambda rx:[f for f in allf if re.match(rx,f) and f not in linked]
E={int(a,16):f for a,f in {'8fc05a84ff9bf08d':['giletcasual_fr1_004_regular_c'],'1765b96babae2526':[f for f in free(r'gilet[a-z]+_mr1_\d+_regular_c$') if N.get(0x6d368e37) and N[0x6d368e37] in f],
 '727db1bf68e89e12':free(r'fullbodyboilersuit_mr1'),'26db7968bf326786':free(r'dressuniform_fr1'),'37a7468ca21740aa':free(r'dresstunic_fr1'),'ada5371cfaa83047':free(r'tshirtcrewneck_mr1_\d+_\w+_cc_\w+$'),
 '67fc810d2bfb3db9':free(r'pants[a-z]+_mr1_\d+_regular_mw_long$'),'e6723b83aa3404cf':[]}.items()}
for q,f in E.items():
 print('%016x'%q,f)
 if f:
  for i in un.get(q,()):M_[i]=(f,'exact' if len(f)==1 else 'same name')
  for i,v in new.items():
   if v==q:M_[i]=(f,'exact' if len(f)==1 else 'same name')
# colour variants: through their parent, or the items that share that parent
good=lambda i:M_[i][0] if i in M_ else ([f for f in L[i][1]] if i in L and i in G and not G[i][2]&32 and L[i][1] else None)
kids=collections.defaultdict(list);H=pickle.load(open(OUT+r'..\story\hits_packs.pkl','rb'))
for (p,i),r in recs.items():
 if r[0]:kids[r[0]].append(i)
for _ in range(4):
 n=0
 for v in nr:
  if v in M_:continue
  for p,c in sib.get(v,()):
   f=good(p) if p else None
   if not f and p:
    s={tuple(good(k)) for k in kids.get(p,()) if k in G and good(k)}|{tuple(good(k)) for k in nr if any(x[0]==p for x in sib.get(k,())) and good(k)}
    f=list(next(iter(s))) if len(s)==1 else None
   if f:M_[v]=(sorted(f),'exact');n+=1;break
 print('variants resolved',n)
 if not n:break
left=[i for i in P if i not in M_]
print('linked',len(M_),collections.Counter(w for _,w in M_.values()),'left',len(left),'of them used',sum(use[i]>0 for i in left),'body garments',sum(G[i][1]!=0 for i in left));print(collections.Counter(G[i][:2] for i in left).most_common(20))
C1=pickle.load(open(OUT+r'..\geo\classified.pkl','rb'));o2=pickle.load(open(S+'meas2.pkl','rb'))[0]
need=sorted({f for fs,_ in M_.values() for f in fs if f not in o2 and not(f in C1 and C1[f]['how']=='id' and C1[f]['score']<.05) and not re.search('_[fm][kic]1_',f)});print('more to measure',len(need),need[:12])
pickle.dump((M_,need),open(S+'final2.pkl','wb'));pickle.dump(N,open(S+'names.pkl','wb'))
