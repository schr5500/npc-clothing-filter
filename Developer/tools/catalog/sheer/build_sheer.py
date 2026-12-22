"""Marks garments as see-through by their model record, not by a fabric name (the game gives most of them no fabric name).
Usage: build_sheer.py SRC OUT   reads SRC/garments.bin, masks.bin; sheer_records.txt: one model record a line (texture, model, second texture), each seen see-through in the game.
Every colour of such a garment shares the record, so all of them are marked; other fabrics of the same cut have another record and stay as they are."""
import sys,struct,pickle,os
SHEER,PROXY=2,32
Z=r'C:/NPC-Work/sheer/'
src=open(Z+'who2.py').read().split("P=collections.defaultdict")[0]; exec(src.replace('who2','')); from ana import R,pc,MK,MS
SRC_,OUT_=sys.argv[1:3]; HERE_=os.path.dirname(os.path.abspath(__file__))
want={tuple(int(x,16) for x in l.split('#')[0].split()) for l in open(HERE_+'/sheer_records.txt') if l.split('#')[0].strip()}
g=bytearray(open(SRC_+'/garments.bin','rb').read()); mk_=open(SRC_+'/masks.bin','rb').read(); nm,st=struct.unpack_from('<II',mk_)[0],(len(mk_)-8)//struct.unpack_from('<I',mk_)[0]
assert mk_==open(D+'masks.bin','rb').read() or len(MK)>=nm
R.update({(s_,k_):(b_[8+((s_-1)*11+k_)*u_],)+R[s_,k_][1:] for b_ in [open(SRC_+'/regions.bin','rb').read()] for u_ in [struct.unpack_from('<I',b_,4)[0]] for s_ in(1,2) for k_ in range(11)})
G={struct.unpack_from('<I',g,o)[0]:(g[o+4],g[o+5],g[o+6],g[o+7],struct.unpack_from('<H',g,o+8)[0],struct.unpack_from('<I',g,o+12)[0]) for o in range(0,len(g),32)}
del MK[nm:],MS[nm:]
rows={struct.unpack_from('<I',g,o)[0]:o for o in range(0,len(g),32)}
empty={mk_[8+i*st]:i for i in range(nm) if not any(mk_[12+i*st:8+(i+1)*st])}
like={}
for o in rows.values():
    if g[o+6]&SHEER and struct.unpack_from('<H',g,o+8)[0]==empty.get(g[o+4]) and all(x==100 for x in g[o+16:o+26]): like.setdefault(g[o+4],bytes(g[o:o+32]))
print('empty masks',empty,'example rows',{k:v.hex(' ',4) for k,v in like.items()}); done=0
for i,o in rows.items():
    a,q=rec(i)
    if not any(tuple(x[2:5]) in want for x in q): continue
    s=g[o+4]; g[o+6]=(g[o+6]|SHEER)&~PROXY; struct.pack_into('<H',g,o+8,empty[s]); g[o+12:o+27]=like[s][12:27]; done+=1; print('see-through %08x %s use %d'%(i,short(i),use[i]))
print('marked',done); os.makedirs(OUT_,exist_ok=True); 
# Skirts and dresses with a slit up the thigh, seen in the game. Their model has it shut, the cloth opens it when worn:
# what the measured open slit of SLIT_LIKE leaves bare of the thigh and the knee is bare on them too.
SLIT=('skirttube_fr1_001','dresssun_fr1_005','dresscocktail_fr1_008'); SLIT_LIKE='skirttube_fr1_004'
mk=[mk_[8+i*st:8+(i+1)*st] for i in range(nm)]; idx={b:i for i,b in enumerate(mk)}
qs=collections.Counter(struct.unpack_from('<H',g,o+8)[0] for i,o in rows.items() if (short(i) or '').startswith(SLIT_LIKE)); model=mk[qs.most_common(1)[0][0]]
legs=R[1,9][2]|R[1,10][2]; I_=lambda b:int.from_bytes(b[4:488],'little'); open_=legs&~I_(model); slit=0
for i,o in rows.items():
    if not (short(i) or '').startswith(SLIT) or g[o+6]&SHEER: continue
    q_=struct.unpack_from('<H',g,o+8)[0]
    if q_==0xffff or g[o+4]!=1: continue
    b=mk[q_]; v=(I_(b)&~open_).to_bytes(484,'little'); b=b[:4]+v+b[488:]
    if b not in idx: idx[b]=len(mk); mk.append(b); MK.append(I_(b)); MS.append(1)
    struct.pack_into('<H',g,o+8,idx[b]); slit+=1
    for k_ in(9,10): g[o+16+k_]=int(pc(1,k_,I_(b))/R[1,k_][3])
print('slit garments',slit,'masks',nm,'->',len(mk))
open_mk=struct.pack('<I',len(mk))+mk_[4:8]+b''.join(mk)
# Limits that sat on a wrong side of a clear gap, seen in the game: (sex, region, new limit %)
LIMITS=[(1,9,10)] # a woman's thigh: the hip-high slit skirts (10.8% bare) are above it, torn jeans (9.3%) and all else below; was 12
rg=bytearray(open(SRC_+'/regions.bin','rb').read()); rn_,rs_=struct.unpack_from('<II',rg); R0=dict(R); R1=dict(R)
for s_,k_,v_ in LIMITS:
    a_=8+((s_-1)*rn_+k_)*rs_; print('limit',s_,k_,rg[a_],'->',v_); R1[s_,k_]=(v_,)+R[s_,k_][1:]; lo,hi=v_,rg[a_]; rg[a_]=v_; more=0
    for i,o in rows.items():
        q_=struct.unpack_from('<H',g,o+8)[0]
        if g[o+4]!=s_ or g[o+6]&SHEER or q_==0xffff or MS[q_]!=s_ or g[o+5] not in(3,4,5,6,7): continue
        if lo<pc(s_,k_,MK[q_])/R[s_,k_][3]<=hi: struct.pack_into('<I',g,o+12,struct.unpack_from('<I',g,o+12)[0]|1<<R[s_,k_][1]); more+=1
    print('garments over the new limit',more)
open(OUT_+'/masks.bin','wb').write(open_mk); open(OUT_+'/regions.bin','wb').write(rg); open(OUT_+'/garments.bin','wb').write(g)
# exposure.bin (what each whole outfit shows): only what the see-through garments change is applied
new={i for i,o in rows.items() if any(tuple(x[2:5]) in want for x in rec(i)[1])}
e=bytearray(open(SRC_+'/exposure.bin','rb').read()); at={struct.unpack_from('<I',e,o)[0]:o for o in range(0,len(e),8)}
ch=0; was=collections.Counter(); why=collections.Counter(); blocked=[]
G0=dict(G); G1=dict(G)
for i,o in rows.items(): G1[i]=(g[o+4],g[o+5],g[o+6],g[o+7],struct.unpack_from('<H',g,o+8)[0],struct.unpack_from('<I',g,o+12)[0])
import ana
for k,ids in mem.items():
    ids=[x[0] for x in ids]
    if k not in at: continue
    s=sex(ids)
    if s not in(1,2): continue
    ana.G,ana.R=G0,R0; p=bits(ids,s); ana.G,ana.R=G1,R1; b=bits(ids,s)
    if p==b: continue
    for f_ in {short(i)[:18] for i in ids if i in G1 and G1[i]!=G0.get(i)}: why[f_]+=not p&0x3010ea and b&0x3010ea!=0
    old=struct.unpack_from('<I',e,at[k]+4)[0]; q=((old|b&~p)&~(p&~b))&0xfffff
    was['outfits']+=1; was['shows more' if q!=old else 'same']+=1
    if not p&0x3010ea and b&0x3010ea: blocked.append('%08x'%k)
    struct.pack_into('<I',e,at[k]+4,q)
open(OUT_+'/exposure.bin','wb').write(e); print('outfits',dict(was),'newly blocked at the default level',len(blocked),dict(why))
