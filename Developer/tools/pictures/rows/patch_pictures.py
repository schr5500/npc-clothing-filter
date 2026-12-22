"""patch_pictures.py in.bin out.bin rows.csv : the corrections of the full-size reading on top of a version 2 pictures.bin.
1. words and hint bits given, taken back or set exactly, per picture; 2. every row gets its see-through kind from the picture's own measured alpha."""
import sys,csv,json,pickle,re,struct,zlib,collections
D='../rev_pictures/'; sys.path.insert(0,D); import os; here=os.getcwd()
T='C:/NPC-Work/Tools/stage2/'; sys.path.insert(0,T+'images/world2/tools'); import ttpf
P={}; allk=collections.Counter()
for p in ttpf.files():
    t=ttpf.TTPF(p); P[re.sub(r'\.ttpf$','',ttpf.relname(p)).replace('data/ttdb/','').replace('/','_')]=t
    for c in t.C: allk[c.off|(c.stored&0xffffff)<<40]+=1
def pack(d): return P.get(d) or next((P[k] for k in P if k.endswith(d) or d.endswith(k)),None)
def split(png): d,f=re.split(r'[\\/]',png)[-2:]; f=f[:-4].split('_'); return d,int(f[-2]),f[-1]
def keys(d,i):
    t=pack(d); cs,p0,p1=t.tex_chunks(i); assert cs[0].page==p0
    for c in cs:
        k=c.off|(c.stored&0xffffff)<<40
        if not c.stored or c.page+(c.vbytes>>12)>p1 or allk[k]!=1: yield None,c.vbytes
        else: yield k,c.vbytes
FMT={0x38:1,0x39:1,0x3b:1,0x40:1,0x41:1,0x43:1,0x68:2,0x69:2,0x71:2,0x73:2,0x110:3,0x111:3,0x113:3,0x118:3,0x119:3,0x11b:3}
b=open(sys.argv[1],'rb').read(); v,n,*caps=struct.unpack_from('<5I',b,4); assert v==2
K=dict(zip(struct.unpack_from('<%dQ'%n,b,24),struct.unpack_from('<%dI'%n,b,24+8*n))); size={}
prof=pickle.load(open(D+'prof.pkl','rb')); path={x[0][-20:-4]:x[0] for x in prof}; clear={x[0]:x[4] for x in prof}; st=collections.Counter()
for r in csv.DictReader(open(sys.argv[3],encoding='utf-8')):
    d,i,h=split(path[r['hash']]); add,take=int(r['add']),int(r['take']); f=FMT[pack(d).D[i][1]&0x1ff]; seen=0
    for k,vb in keys(d,i):
        if k is None: st['chunk left']+=1; continue
        size[k]=vb; seen=1
        o=K.get(k); x=((o or f<<24)&~(take<<4&0xf0|(take>>4)<<3))|(add&15)<<4|(add>>4)<<3
        if x&0xffffff: K[k]=x; st['chunks new' if o is None else 'chunks changed' if x!=o else 'chunks same']+=1
        elif o is not None: del K[k]; st['chunks out']+=1
    st['pictures']+=seen
    if not seen: print('no chunk of its own',r)
for p,c in clear.items():
    d,i,h=split(p); 
    if pack(d) is None: continue
    for k,vb in keys(d,i):
        if k in K:
            size[k]=vb; f=K[k]>>24; w=(f-1)%3+1+(3 if c>=.05 else 0)
            if w!=f: K[k]=K[k]&0xffffff|w<<24; st['see-through on' if w>f else 'see-through off']+=1
            st['measured']+=1
def bc7(c,a): return (1<<6|sum((c if k<6 else a)<<(7+7*k) for k in range(8))|3<<63).to_bytes(16,'little')
BLOCK={1:None,2:None,3:bc7(64,127),4:None,5:bytes(8)+bytes.fromhex('1084108400000000'),6:bc7(64,0)}
m,=struct.unpack_from('<I',b,24+n*12); big={(f,s) for f,s,_,_ in (struct.unpack_from('<4I',b,28+n*12+16*i) for i in range(m))}; old=set(big)
for k,s in size.items():
    if k in K and s>caps[((K[k]>>24)-1)%3]: big.add((K[k]>>24,s))
Z=[]
for f,s in sorted(big): assert BLOCK[f],(f,s); z=zlib.compress(BLOCK[f]*(s//16),9); assert s%16==0; Z.append((f,s,z))
ks=sorted(K); at=28+len(ks)*12+16*len(Z); head=body=b''
for f,s,z in Z: head+=struct.pack('<4I',f,s,at+len(body),len(z)); body+=z
open(sys.argv[2],'wb').write(b'PICS'+struct.pack('<5I',2,len(ks),*caps)+struct.pack('<%dQ'%len(ks),*ks)+struct.pack('<%dI'%len(ks),*(K[k] for k in ks))+struct.pack('<I',len(Z))+head+body)
print(dict(st),'rows',n,'->',len(ks),'streams',len(old),'->',len(big))
