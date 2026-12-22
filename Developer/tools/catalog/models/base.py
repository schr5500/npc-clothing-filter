exec(open(r"C:\NPC-Work\link2\a.py").read().split("print('drawable families'")[0])
g=open(M+r'\source\src\garments.bin','rb').read()
G={u(g,o):(g[o+4],g[o+5],g[o+6],g[o+7],struct.unpack_from('<H',g,o+8)[0],u(g,o+12)) for o in range(0,len(g),32)}
P=[i for i in G if G[i][2]&32]
byi=collections.defaultdict(list)
for (p,i),r in recs.items():byi[i].append(p)
PLACE={0x13b3a5b916ac7f30}
def chain(p,i):
 h=i;s=[];seen=set()
 while h and (p,h) in recs and h not in seen:
  seen.add(h);par,c,t,q=recs[p,h];s.append((h,c,t,q));h=par
 return s
