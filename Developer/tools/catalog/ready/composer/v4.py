import sys; sys.path.insert(0,'C:/NPC-Work/tags/fix')
from eng import *
b=rd('kinds.bin'); n=u(b,0); K1={u(b,4+8*i):u(b,8+8*i) for i in range(n)}; o=4+8*n; m=u(b,o); K2={(u(b,o+4+12*i),u(b,o+8+12*i)):u(b,o+12+12*i) for i in range(m)}
kb=lambda i,w: K2.get((i,w)) or K1.get(i)
bad=[i for i in G if i in P and 1<=G[i][1]<=17 and kind(i,COMMON)!=kb(i,COMMON)]
print(len(K1),len(K2),len(bad)); print([('%08x'%i,'%08x'%kind(i,COMMON),'%08x'%(kb(i,COMMON) or 0),P[i]) for i in bad[:3]])
