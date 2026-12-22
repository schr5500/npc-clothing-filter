"""fit.py DIR... : how well each replacement fits: level, setting, person, and how varied. Independent of the mod's code (levels from the masks' own bits)."""
exec(open('inv.py').read().split("print('garments'")[0])
import sys; fam_=fam; _c={}
def fam(i):
    if i not in _c: _c[i]=fam_(i)
    return _c[i]
pb=open('ways/people.bin','rb').read(); nS,nP=struct.unpack_from('<II',pb); per={}
for i in range(nS): s,p=struct.unpack_from('<IH',pb,8+i*6); per[s]=p
OFF=struct.unpack_from('<%dI'%(nP+1),pb,8+nS*6); ENT=struct.unpack_from('<%dH'%OFF[-1],pb,8+nS*6+(nP+1)*4)
near=[{x for x in ENT[OFF[i]:OFF[i+1]] if x<0x8000} for i in range(nP)]; far=[{x&0x7fff for x in ENT[OFF[i]:OFF[i+1]] if x>=0x8000} for i in range(nP)]
g2=open('ways/garments.bin','rb').read(); GR={struct.unpack_from('<I',g2,o)[0]:g2[o:o+32] for o in range(0,len(g2),32)}
fa=lambda i:struct.unpack_from('<H',GR[i],30)[0]
side=lambda s:'U' if s in(1,2,3,8,14) else 'L' if s in(4,5,6,9,11,15) else 'F'
LV={1:{'U':[1,0,1,1]}}
s2k={}
for (k,f),r in W.items():
    for i,s in r.items(): s2k[s]=k
# outfits of the game: which tops are worn with which bottoms, by model family
pair=set()
for v in mem.values():
    tops_=[fam(x[0]) for x in v if x[0] in row and side(row[x[0]][5])=='U' and row[x[0]][5]!=8]; bots_=[fam(x[0]) for x in v if x[0] in row and side(row[x[0]][5])=='L' and row[x[0]][5]!=9]
    pair|={(a,b) for a in tops_ for b in bots_}
for d in sys.argv[1:]:
  for K in sorted({l.split()[1] for l in open('../allsets/%s/all.txt'%d)}):
    B=int(K,16); c=collections.Counter(); person=collections.defaultdict(list); pc_=collections.Counter(); poss=collections.Counter(); crowd=collections.Counter()
    for l in open('../allsets/%s/all.txt'%d):
        o,ma,v,gone,new=l.split()[:5]
        if ma!=K or v!='R' or new=='-': continue
        o=int(o,16); p=per.get(o); ni=[int(x,16) for x in new.split(',') if int(x,16) in row and row[int(x,16)][5] not in(0,8,9,10,18)]
        gs={int(x,16) for x in gone.split(',')} if gone!='-' else set()
        if o in s2k and ni: person[s2k[o]].append(tuple(sorted(ni)))
        for i in ni:
            c['n']+=1; crowd[i]+=1
            if p is not None: c['close' if fa(i) in near[p] else 'further' if fa(i) in far[p] else 'stranger']+=1
        st=[x[0] for x in mem[o] if x[0] not in gs and x[0] in row]+ni
        tops_=[fam(x) for x in st if side(row[x][5])=='U' and row[x][5]!=8]; bots_=[fam(x) for x in st if side(row[x][5])=='L' and row[x][5]!=9]
        if tops_ and bots_: pc_['n']+=1; pc_['ok']+=any((a,b) in pair for a in tops_ for b in bots_)
    n=c['n']
    if not n or not pc_['n']: print(d,K,'nothing replaced'); continue
    big=[v for v in person.values() if len(v)>=8]; dif=sorted(100*len(set(v))/len(v) for v in big); top=sorted(max(collections.Counter(x for t in v for x in t).values())/len(v)*100 for v in big)
    print(d,K,n,{k:'%.0f%%'%(100*c[k]/n) for k in('close','further','stranger')},'worn together in the game %.0f%%'%(100*pc_['ok']/pc_['n']),'| different per 100 of a person: median %d worst tenth %d | commonest piece of a person %d%% worst tenth %d%% | pieces used %d top %.1f%%'%(dif[len(dif)//2],dif[len(dif)//10],top[len(top)//2],top[len(top)*9//10],len(crowd),100*crowd.most_common(1)[0][1]/n))
