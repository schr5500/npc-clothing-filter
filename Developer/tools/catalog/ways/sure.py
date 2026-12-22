# each revealing sort of garment worn alone (with a plain long skirt or T-shirt for the other half) must be blocked at the user's setting; list the ones that are not
exec(open('inv.py').read().split("print('garments'")[0])
U=0x3010ea; seen=collections.defaultdict(list); ways=collections.defaultdict(set)
for v in mem.values():
    for x in v: ways[x[0]].add(x[1])
tot=collections.Counter()
for i in row:
    r=row[i]
    if r[4]!=1 or r[27] not in(1,20,21,46,47,3,4,5,40,22,33): continue
    for w in ways[i] or {0}:
        tot[r[27]]+=1; b=bits([(i,w)],1)
        part={1:0x200000|8|32|64,3:8,4:8,5:8,40:8,20:0x100000,21:0x100000|2,22:2,33:2,46:8|0x200000,47:8|0x200000}[r[27]]
        if not b&part: seen[r[27]].append((fam(i),'%x'%b,list(r[16:27]),use[i]))
for k in sorted(tot):
    q=collections.defaultdict(lambda:[0,0,None,None])
    for f,b,e,u in seen[k]: a=q[f]; a[0]+=1; a[1]+=u; a[2]=b; a[3]=e
    print('== kind',k,'pairs',tot[k],'not blocked',len(seen[k]))
    for f,a in sorted(q.items(),key=lambda x:-x[1][1])[:12]: print('   ',f,*a)
