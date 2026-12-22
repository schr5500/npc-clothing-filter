import tab,collections,json; from base import *
TXT,H,T=load(); pr={x[0]:x for x in pickle.load(open('prof.pkl','rb'))}
tg={r['hash']:i for i,r in enumerate(T)}
R=[];C=collections.Counter()
for p in TXT:
    try: v=[x for x in tab.info(p) if x is not None]
    except Exception as e: C['err']+=1; continue
    if not v: continue
    see=(v[0]>>24)>3; c=pr[p][4]; C[see,c>=.05]+=1
    if see!=(c>=.05) or len({x>>24 for x in v})>1: R.append((p,see,c,p[-20:-4] in tg,v[0]))
print(C); json.dump(R,open('flags.json','w'))
for p,s,c,t,v in sorted(R,key=lambda r:(r[1],-r[2])): print(int(s),'%.3f'%c,'words' if t else '-',p.split('\\')[-1][:-21],'%x'%v)
