import pickle,json,collections
from cmp import rd,T,L
A,B=rd('a'),rd('b'); auto={}; arb=[]; c=collections.Counter()
for n,g in enumerate(L):
    v=T[g[0]][1]; cu=(v>>8&255,v>>16&255,v&15); a,b=A[n][:3],B[n][:3]
    if a==b:
        gone=(cu[0]&~a[0],cu[1]&~a[1],cu[2]&~a[2]&~(4 if a[2]&8 else 0))
        if not any(gone): auto[n]=a; c['agreed, same as now' if a==cu else 'agreed, adds or moves']+=1; continue
        c['agreed, would take away']+=1
    else: c['readers differ']+=1
    arb.append(n)
print(c); pickle.dump(auto,open('rev/auto.pkl','wb')); f=lambda x:'w[%s] m[%s] %s'%(' '.join(str(i) for i in range(8) if x[0]>>i&1),' '.join(str(i) for i in range(8) if x[1]>>i&1),' '.join(k for i,k in enumerate(('hug','kiss','sexual','hint')) if x[2]>>i&1) or '-')
P=open('rev/paths.txt').read().split('\n'); K=6
for k in range(K):
    with open(f'rev/arb_{k}.txt','w',encoding='utf8') as o:
        for n in arb[k*len(arb)//K:(k+1)*len(arb)//K]:
            v=T[L[n][0]][1]; cu=(v>>8&255,v>>16&255,v&15); o.write(f'{n}\tnow: {f(cu)}\tA: {f(A[n][:3])} ({A[n][4]})\tB: {f(B[n][:3])} ({B[n][4]})\t{P[n].split(chr(9))[1]}\n')
print(len(arb))
