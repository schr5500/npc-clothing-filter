"""build_worn.py : what a garment covers in the ways the game's own way pass (0x2790C00) puts it in because of ANOTHER garment.
Those ways have their own measured model. worn.bin has the format of ways.bin; the new masks go to the end of masks.bin.
Only what the two models differ in changes on the garment's own mask."""
import sys; sys.argv=['x']
_p=print
import io,contextlib
with contextlib.redirect_stdout(io.StringIO()): exec(open('C:/NPC-Work/dress/expo.py').read())
b=bytearray(open(SRC+'masks.bin','rb').read()); nm,st=struct.unpack_from('<II',b); N0=nm
raw=[bytes(b[8+i*st:8+(i+1)*st]) for i in range(nm)]; idx={x:i for i,x in enumerate(raw)}; CN=st-4
P=lambda x:np.unpackbits(np.frombuffer(x[4:],np.uint8)).astype(bool)[:NB]
same=tot=0
for (i,x),(fa,fb,d) in done.items():
    q=struct.unpack_from('<H',G[i],8)[0]
    if q!=0xffff: tot+=1; same+=(P(raw[q])==cov(fa)).mean()>.97
_p('own mask is the measured model',same,'of',tot,'mask bytes',CN,'points',NB)
out={}; stat=collections.Counter()
for (i,x),(fa,fb,d) in done.items():
    r=bytearray(G[i]); s=r[4]; q=struct.unpack_from('<H',r,8)[0]
    if r[6]&2 or q==0xffff or s not in(1,2): stat['see-through or unmeasured']+=1; continue
    m0=P(raw[q]); ca,cb=cov(fa),cov(fb); m=(m0&~(ca&~cb))|(cb&~ca)
    if (m==m0).all(): stat['same']+=1; continue
    k=bytes([s,0,0,0])+np.packbits(m).tobytes(); k+=bytes(st-len(k)); assert len(k)==st
    if k not in idx: idx[k]=len(raw); raw.append(k)
    bits=struct.unpack_from('<I',r,12)[0]; was=bits; e=list(r[16:27])
    for n in range(11):
        t,bt,p=R[s,n]
        mine=(n<7)==(r[5] in(1,2,3,8,10,14,18)) or r[5] in(7,12,13,16,17) # only the half the garment is for, as in its own row
        if mine and p.any() and (p&(m^m0)).any():
            sh=int(100*(p&~m).sum()/p.sum()); e[n]=sh
            if bt<32 and n!=8: bits=bits|1<<bt if sh>t*100 else bits&~(1<<bt)
    out[i,x]=struct.pack('<II',i,x)+struct.pack('<H',idx[k])+bytes([r[6],0])+struct.pack('<I',bits)+bytes(e)+b'\0'
    stat['shows more' if bits&~was else 'shows less' if was&~bits else 'other cover, same level']+=1
W=open(SRC+'ways.bin','rb').read(); have={struct.unpack_from('<II',W,4+j*28) for j in range(struct.unpack_from('<I',W)[0])}
assert not have&set(out)
_p(dict(stat),'masks',N0,'->',len(raw),'rows',len(out))
D=sys.path[0]+'/new/'; import os; os.makedirs(D,exist_ok=True)
open(D+'worn.bin','wb').write(struct.pack('<I',len(out))+b''.join(out[k] for k in sorted(out)))
struct.pack_into('<I',b,0,len(raw)); open(D+'masks.bin','wb').write(bytes(b[:8])+b''.join(raw))
