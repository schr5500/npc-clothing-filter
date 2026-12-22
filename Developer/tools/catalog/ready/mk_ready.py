"""mk_ready.py SRC DEFINE : ready.bin, the ready-made substitutes of every outfit the filters can block.
u32 outfits, cells, lists, entries | (outfit u32, first cell u32 | flags<<24)* +1 | cell u32: level<<27 | list | list starts u32 +1 | entries u16 u16
level = upper*4+lower as blocked (upper 0-4 levels allowed from the covered end, lower 0-3). flags: 1 uniform, 2 poor.
entry: a = index in donors.bin | 0x8000 upper / 0x4000 lower comes off (both: both halves); b = second garment, 0xffff none,
0xff00|slot: only the layer of that slot comes off."""
import sys,struct,pickle,collections
S,D=sys.argv[1]+'/',sys.argv[2]+'/'
b=open(S+'donors.bin','rb').read(); n=struct.unpack_from('<4I',b,0); it=16+n[0]*20+n[3]*4; don={struct.unpack_from('<I',b,it+i*8)[0]:i for i in range(n[1])}
OT=pickle.load(open(D+'ot.pkl','rb')); G={}
g=open(S+'garments.bin','rb').read()
HOW={'top':0x8000,'bottom':0x4000,'top and bottom':0xc000,'one piece':0xc000,'bare half':0}
lists={}; order=[]; cells=[]; outs=[]; drop=collections.Counter(); R={}
import glob
for f in sorted(glob.glob(D+'full/ready_*.pkl')): R.update(pickle.load(open(f,'rb')))
slot=pickle.load(open(D+'gt.pkl','rb'))[0]
for s in sorted(R):
    o=OT[s]; fl=(1 if o['world'].startswith('uniform') else 0)|(2 if o['poor'] else 0); outs.append((s,len(cells)|fl<<24))
    for (t,l),(got,_,_) in sorted(R[s].items()):
        e=[]
        for x in got:
            how=x[8]
            if any(i not in don for i in x[0]) or how not in HOW and how!='one layer': drop[how]+=1; continue
            a=don[x[0][0]]; c=don[x[0][1]] if len(x[0])>1 else 0xffff
            if how=='one layer': c=0xff00|int(slot[x[2][0]]['slot'] or 0)
            elif how=='bare half': a|=0x8000 if int(slot[x[0][0]]['slot'])==8 else 0x4000
            elif how=='top and bottom' : a|=0xc000
            else: a|=HOW[how]
            e.append(struct.pack('<HH',a,c))
        if not e: drop['empty cell']+=1; continue
        e=b''.join(e)
        if e not in lists: lists[e]=len(order); order.append(e)
        cells.append((t*4+l)<<27|lists[e])
outs.append((0xffffffff,len(cells))); st=[0]
for e in order: st.append(st[-1]+len(e)//4)
assert len(order)<1<<27 and len(cells)<1<<24 and n[1]<1<<14
f=struct.pack('<4I',len(outs)-1,len(cells),len(order),st[-1])+b''.join(struct.pack('<II',*x) for x in outs)+struct.pack('<%dI'%len(cells),*cells)+struct.pack('<%dI'%len(st),*st)+b''.join(order)
open(S+'ready.bin','wb').write(f); print('outfits',len(outs)-1,'cells',len(cells),'lists',len(order),'entries',st[-1],'bytes',len(f),dict(drop))
