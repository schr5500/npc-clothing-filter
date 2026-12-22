import sys; sys.path.insert(0,'C:/NPC-Work/tags/fix')
from eng import *
OUT=pickle.load(open('out0.pkl','rb')); b=rd('kinds.bin'); n=u(b,0); K1={u(b,4+8*i):u(b,8+8*i) for i in range(n)}; o=4+8*n; m=u(b,o); K2={(u(b,o+4+12*i),u(b,o+8+12*i)):u(b,o+12+12*i) for i in range(m)}
kb=lambda i,w: K2.get((i,w)) or K1.get(i)
x=CC(); 
for i in G:
    if i in P and 1<=G[i][1]<=17: x[kind(i,COMMON)==kb(i,COMMON)]+=1
print('kinds agree at the common way',x, 'way rows',len(K2),CC(kind(i,w)==v for (i,w),v in K2.items()))
q=CC(); k=0
for s,(sx,L,on,K,W,a,bb,pr,un) in OUT.items():
    if on.count(False) and k<4 and any(kind(i,w)==0xe067789f and not o for (i,w,_),o in zip(L,on)):
        k+=1; print('%08x'%s); 
        for j,((i,w,l),o) in enumerate(zip(L,on)):
            if i in G or not o: print('   ',j,'%08x %08x'%(i,w),o,'slot',G[i][1] if i in G else None,'kind %08x'%kind(i,w),'kb %08x'%(kb(i,w) or 0), 'conf with',[jj for jj,(ii,ww,_) in enumerate(L) if kind(ii,ww) in LISTS.get(kind(i,w),())],'lock',l)
