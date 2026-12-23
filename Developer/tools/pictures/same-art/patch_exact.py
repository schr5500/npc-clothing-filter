"""patch_exact.py in.bin out.bin : every exported picture gets exactly the tags of final7.pkl (bits given and taken, rows added and dropped)"""
import sys,re,glob,struct,pickle,zlib,collections,csv
from PIL import Image
T='C:/NPC-Work/Tools/stage2/'; sys.path.insert(0,T+'images/world2/tools'); import ttpf
S='C:/NPC-Work/work/'
F=pickle.load(open('final7.pkl','rb')); P={}; allk=collections.Counter()
for p in ttpf.files():
    t=ttpf.TTPF(p); P[re.sub(r'\.ttpf$','',ttpf.relname(p)).replace('\\','/').replace('data/ttdb/','').replace('/','_')]=t
    for c in t.C: allk[c.off|(c.stored&0xffffff)<<40]+=1
def pack(d): return P.get(d) or next((P[k] for k in P if k.endswith(d) or d.endswith(k)),None)
FMT={0x38:1,0x39:1,0x3b:1,0x40:1,0x41:1,0x43:1,0x68:2,0x69:2,0x71:2,0x73:2,0x110:3,0x111:3,0x113:3,0x118:3,0x119:3,0x11b:3}
b=open(sys.argv[1],'rb').read(); v,n,*caps=struct.unpack_from('<5I',b,4); assert v==2
K=dict(zip(struct.unpack_from('<%dQ'%n,b,24),struct.unpack_from('<%dI'%n,b,24+8*n))); size={}; st=collections.Counter(); G=collections.defaultdict(list)
for x in sorted(glob.glob(S+'stage2/images/world2/png/*/*.png')+glob.glob(S+'audpic/gap/png/*/*.png')):
    d,f=re.split(r'[\\/]',x)[-2:]; q=f[:-4].split('_'); i,h=int(q[-2]),q[-1]; t=pack(d); w=F.get(h,0)
    if t is None: st['no pack']+=1; continue
    cs,p0,p1=t.tex_chunks(i); ks=[(c.off|(c.stored&0xffffff)<<40,c) for c in cs]
    if not w and not any(k in K for k,_ in ks): continue
    f0=FMT.get(t.D[i][1]&0x1ff)
    if w and f0 is None: st['format unknown']+=1; print('format',hex(t.D[i][1]&0x1ff),h); continue
    kind=None; own=0
    for k,c in ks:
        size[k]=c.vbytes
        if not c.stored or c.page+(c.vbytes>>12)>p1 or allk[k]!=1: st['shared chunk left']+=1; continue
        own=1
        if not w:
            if K.pop(k,None) is not None: st['rows out']+=1
            continue
        G[h].append(k); o=K.get(k)
        if o is None:
            if kind is None:
                a=Image.open(x); g=a.getchannel('A').histogram() if a.mode=='RGBA' else [0]*16+[1]; kind=f0+(3 if sum(g[:16])/sum(g)>=.05 else 0)
            K[k]=w|kind<<24; st['rows new']+=1
        elif o&0xffffff!=w: K[k]=o&0xff000000|w; st['rows changed']+=1
        else: st['rows same']+=1
    if w and not own: st['no chunk of its own']+=1; print('no own chunk',h)
def bc7(c,a): return (1<<6|sum((c if k<6 else a)<<(7+7*k) for k in range(8))|3<<63).to_bytes(16,'little')
BLOCK={1:None,2:None,3:bc7(64,127),4:None,5:bytes(8)+bytes.fromhex('1084108400000000'),6:bc7(64,0)}
m,=struct.unpack_from('<I',b,24+n*12); big={(f,s) for f,s,_,_ in (struct.unpack_from('<4I',b,28+n*12+16*i) for i in range(m))}; old=set(big)
for k,s in size.items():
    if k in K and s>caps[((K[k]>>24)-1)%3]: big.add((K[k]>>24,s))
Z=[]
for f,s in sorted(big): assert BLOCK[f] and s%16==0,(f,s); Z.append((f,s,zlib.compress(BLOCK[f]*(s//16),9)))
ks=sorted(K); at=28+len(ks)*12+16*len(Z); head=body=b''
for f,s,z in Z: head+=struct.pack('<4I',f,s,at+len(body),len(z)); body+=z
open(sys.argv[2],'wb').write(b'PICS'+struct.pack('<5I',2,len(ks),*caps)+struct.pack('<%dQ'%len(ks),*ks)+struct.pack('<%dI'%len(ks),*(K[k] for k in ks))+struct.pack('<I',len(Z))+head+body)
pickle.dump(dict(G),open('keys.pkl','wb')); print(dict(st),'rows',n,'->',len(ks),'streams',len(old),'->',len(big))
