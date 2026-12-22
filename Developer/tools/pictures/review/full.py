"""full-size re-export of a list of pictures (jpg, max 2048), transparent ones on a contrasting ground"""
import sys,os,re,pickle,select,selectors,socket,glob,bisect,zlib,csv,time,math,tempfile,hashlib,subprocess,multiprocessing.pool; sys.dont_write_bytecode=True
W='C:/NPC-Work/Tools/stage2/images/'
sys.path.insert(0,W+'world2/tools'); sys.path.insert(0,W+'tools')
import ttpf,tdec
for b in (W+'bcp/target/release/bcp.exe','C:/NPC-Work/work/stage2/images/bcp/target/release/bcp.exe'):
    if os.path.exists(b): tdec.BCP=b
import export; from PIL import Image; import numpy as np
P={re.sub(r'\.ttpf$','',ttpf.relname(p)).replace('data/ttdb/','').replace('/','_'):p for p in ttpf.files()}
def pack(d): return P.get(d) or next(P[x] for x in P if x.endswith(d) or d.endswith(x))
_T={}
def T(p):
    if p not in _T: _T[p]=ttpf.TTPF(p)
    return _T[p]
def full(png):
    d,f=re.split(r'[\\/]',png)[-2:]; i=int(f.split('_')[-2]); p=pack(d); t=T(p); x=ttpf.desc(t.D[i]); kind,eb=tdec.FMT[x['fmt']>>3]; blk=4 if kind.startswith('bc') else 1
    cs,p0,p1=t.tex_chunks(i); span=(p1-p0)<<12; L,swz,m=export.find_layout(x,span,kind,eb,blk)
    r=export.mip_range(L,0,eb); buf=bytearray(span)
    for c in cs:
        o=(c.page-p0)<<12
        if r and (o+c.vbytes<=r[0] or o>=r[1]): continue
        b=tdec.chunk_data(t,c); buf[o:o+len(b)]=b[:span-o]
    raw=L.detile(bytes(buf),0); mi=L.mipinfo[0]; im=tdec.to_image(kind,raw,mi['w']*blk,mi['h']*blk); im=im.crop((0,0,x['w'],x['h']))
    return im,x,i
def job(a):
    png,out=a
    try:
        im,x,i=full(png)
        if im.mode=='RGBA':
            A=np.asarray(im); al=A[...,3].astype(np.float32)/255
            if (al<.06).mean()>=.03 and al.max()>.12:
                l=A[...,:3].mean(2); m=(l*al).sum()/max(al.sum(),1); bg=0. if m>=128 else 255.
                im=Image.fromarray((A[...,:3]*al[...,None]+bg*(1-al[...,None])).astype(np.uint8))
            else: im=im.convert('RGB')
        im=im.convert('RGB')
        if max(im.size)>2048: im.thumbnail((2048,2048))
        elif max(im.size)<=512: im=im.resize((im.width*2,im.height*2),Image.LANCZOS)
        im.save(out,quality=90); return None
    except Exception as e: return png,repr(e)[:150]
