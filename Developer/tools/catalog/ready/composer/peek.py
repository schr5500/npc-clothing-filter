from guard import *; import random
R_=pickle.load(open(O+'ready_0.pkl','rb')); random.seed(int(sys.argv[1]) if len(sys.argv)>1 else 1)
d=lambda i:GT[i]['colour']+' '+GT[i]['type']+(' '+GT[i]['fit'] if GT[i]['fit']=='disheveled' else '')
n=[len(c[0]) for v in R_.values() for c in v.values()]; print('cells',len(n),'K dist',sorted(CC(n).items())[:5],CC(n).most_common(3),'none',sum(x==0 for x in n)); rf=CC()
for v in R_.values():
    for g,t,r in v.values(): rf.update(r)
print(rf,'tried mean',sum(c[1] for v in R_.values() for c in v.values())/len(n)); print('guard second choice among first',sum(c[0][0][7]==1 for v in R_.values() for c in v.values() if c[0]))
for s in random.sample(list(R_),9):
    o=OT[s]; print('%08x'%s,o['wearer'][:40],'|',o['person'],o['place'],o['occasion'],o['means'],o['condition'],o['world']); print('   wears',[d(int(h,16)) for f in('full','top','bottom','under','layer') for h in o[f].split()],'level',o['level_upper'],o['level_lower'])
    for (t,b),(g,tr,rj) in list(R_[s].items())[::7][:2]: print('    allowed up to',t,b,':',' ; '.join('+'.join(d(i) for i in e[0])+' [%s %.1f/%.1f g%d l%d]'%(e[8],e[4],e[5],e[7],e[6]) for e in g[:4]),len(g))
