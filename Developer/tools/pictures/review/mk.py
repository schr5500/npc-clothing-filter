from base import *
TXT,H,T=load(); pr={x[0]:x for x in pickle.load(open('prof.pkl','rb'))}
A=[p for p,t in TXT.items() if len(re.sub(r'[^A-Za-z]','',t))>=3 or '\\ui_ttdb_ui\\' in p or 'world_ui' in p or 'world001_ui' in p]
print(len(A)); pickle.dump(A,open('A.pkl','wb')); pickle.dump(A[:80],open('A0.pkl','wb'))
C=[p for p,t in TXT.items() if p not in set(A)] if 0 else None
S=set(A); C=[p for p in TXT if p not in S and pr[p][4]>=.05]; print('clear, no text',len(C)); pickle.dump(C,open('C.pkl','wb'))
D_=[p for p in TXT if p not in S and pr[p][4]<.05]; print('rest',len(D_)); pickle.dump(D_,open('D.pkl','wb'))
