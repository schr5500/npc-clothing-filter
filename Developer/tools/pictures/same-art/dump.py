"""every exported picture with the tag the table gives it: tags.pkl {hash:(png,info)}"""
import sys,struct,re,csv,glob,pickle,collections
T='C:/NPC-Work/Tools/stage2/'; sys.path.insert(0,T+'images/world2/tools'); import ttpf
S='C:/NPC-Work/work/'
b=open('C:/NPC-Work/source/src/pictures.bin','rb').read(); n=struct.unpack_from('<I',b,8)[0]
K=dict(zip(struct.unpack_from('<%dQ'%n,b,24),struct.unpack_from('<%dI'%n,b,24+8*n)))
prof=[(p.replace('\\','/'),) for p in glob.glob(S+'stage2/images/world2/png/*/*.png')+glob.glob(S+'audpic/gap/png/*/*.png')]
P={}
for p in ttpf.files(): P[re.sub(r'\.ttpf$','',ttpf.relname(p)).replace('\\','/').replace('data/ttdb/','').replace('/','_')]=ttpf.TTPF(p)
def pack(d): return P.get(d) or next((P[k] for k in P if k.endswith(d) or d.endswith(k)),None)
out={}; st=collections.Counter(); used=set()
for x in prof:
    d,f=re.split(r'[\\/]',x[0])[-2:]; q=f[:-4].split('_'); i,h=int(q[-2]),q[-1]; t=pack(d)
    if t is None: st['no pack']+=1; continue
    cs,p0,p1=t.tex_chunks(i); ks=[c.off|(c.stored&0xffffff)<<40 for c in cs]; v={K.get(k,0)&0xffffff for k in ks}; used|={k for k in ks if k in K}
    st['chunks agree' if len(v)==1 else 'chunks differ']+=1; o=0
    for a in v: o|=a
    out[h]=(x[0],o)
print(len(prof),len(out),st,'tagged',sum(1 for a in out.values() if a[1]),'rows',n,'rows reached',len(used))
c=collections.Counter(a[1]&15 for a in out.values() if a[1]); print('cats',c); pickle.dump(out,open('tags.pkl','wb'))
