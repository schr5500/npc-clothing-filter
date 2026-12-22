"""Is the replacement at the closest allowed level? Level of each half before and after, judged by the whole outfit."""
import sys
exec(open('inv.py').read().split("print('garments'")[0])
from ana import child
LEV={1:[1<<4,1|1<<13|1<<14,1<<1,1<<20,1<<2,1<<3,1<<5|1<<21],2:[1<<15,1<<8|1<<17|1<<19,1<<18,0,1<<16,1<<9,1<<10|1<<22]}
LEV={1:[1<<4,1|1<<13|1<<14,1<<1,1<<20,1<<2,1<<3,1<<5|1<<21,1<<6|1<<7],2:[1<<15,1<<8|1<<17|1<<19,1<<18,1<<16,1<<9,1<<10,1<<11|1<<22,1<<12]}
NM=['long sleeves','short sleeves','tank','crop','bra']; NL=['long','knee','thigh','underwear']
def lv(b,s,ch): 
    ks=[k for k in ch if LEV[s][k]&b]; return max(ks)-ch[0]+1 if ks else 0
for d in sys.argv[1:]:
  for K in sorted({l.split()[1] for l in open('../allsets/%s/all.txt'%d)}):
    B=int(K,16); c=collections.Counter(); off=collections.Counter(); ex={}
    for l in open('../allsets/%s/all.txt'%d):
        o,ma,v,gone,new,ways=(l.split()+['-'])[:6]
        if ma!=K or v!='R' or new=='-': continue
        w=[(x[0],x[1]) for x in mem[int(o,16)]]; ids=[x[0] for x in w]; s=sex(ids)
        if s not in(1,2) or set(ids)&child: continue
        gs={int(x,16) for x in gone.split(',')} if gone!='-' else set(); nw=[tuple(int(y,16) for y in x.split(':')) for x in ways.split(',')] if ways!='-' else []
        b0=bits(w,s); b1=bits([x for x in w if x[0] not in gs]+nw,s)
        for nm,ch in(('up',range(0,4)),('low',range(4,7))):
            a,z=lv(b0,s,ch),lv(b1,s,ch)
            bl=[k-ch[0]+1 for k in ch if LEV[s][k]&B]
            if not bl or a<min(bl): 
                c[nm,'was allowed, '+('same' if a==z else 'covered more' if z<a else 'shows more')]+=1; continue
            want=max([k for k in range(0,min(a+1,9)) if k not in bl])
            # an open jacket or a coat over it hides the level: then the garment itself counts
            own=[lv(struct.unpack_from('<I',row[i],12)[0],s,ch) for i,_ in nw if i in row]
            if z!=want and want in own: z=want
            if z!=want and any(row[i][5]==7 for i,_ in nw if i in row): c[nm,'dress of the next length']+=1; continue
            c[nm,'closest level' if z==want else 'one further' if abs(z-want)==1 else 'two+ further']+=1
            if z!=want: off[s,nm,(NM if nm=='up' else NL)[want],(NM if nm=='up' else NL)[z]]+=1; ex.setdefault((s,nm,want,z),o)
    for nm in('up','low'):
        q={k[1]:n for k,n in c.items() if k[0]==nm and not k[1].startswith('was')}; t=sum(q.values()); print(d,K,nm,t,{k:'%.1f%%'%(100*n/t) for k,n in q.items()},{k[1]:n for k,n in c.items() if k[0]==nm and k[1].startswith('was')})
    print('    ',off.most_common(5),list(ex.items())[:4])
