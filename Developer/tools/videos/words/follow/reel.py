"""decode(video id) -> yields (frame, luma array W x H) ; planes in our own buffers"""
import ctypes as C,csv,os,numpy as np
S='C:/NPC-Work/Tools/stage2/scenes/'; G='C:/Game/'
dll=C.WinDLL(r'C:\Bink\bink2w64.dll'); dll.BinkOpen.restype=C.c_void_p; dll.BinkOpen.argtypes=[C.c_char_p,C.c_uint32]
for f in ['BinkDoFrame','BinkNextFrame','BinkClose']: getattr(dll,f).argtypes=[C.c_void_p]
for f in ['BinkGetFrameBuffersInfo','BinkRegisterFrameBuffers']: getattr(dll,f).argtypes=[C.c_void_p,C.c_void_p]
mv={int(r['offset'],16):int(r['size']) for r in csv.DictReader(open(S+'walk_movies.csv'))}; st={int(r['offset']):int(r['size']) for r in csv.DictReader(open(S+'story_bink_raw.csv'))}
V={r['id']:r for r in csv.DictReader(open(S+'videos.csv',encoding='utf-8'))}
def decode(v,last=None,colour=False):
    r=V[v]; off=int(r['offset'],16); p,n=(G+'movies.rpf',mv.get(off)) if r['archive']=='movies.rpf' else (G+'pack/story000/story000.rpf',st.get(off))
    with open(p,'rb') as h: h.seek(off); d=h.read(n)
    q='t_%s_%d.bk2'%(v,os.getpid()); open(q,'wb').write(d); h=dll.BinkOpen(q.encode(),0x400); W,H,N=(C.c_uint32*3).from_address(h)
    fb=(C.c_uint32*96)(); dll.BinkGetFrameBuffersInfo(h,fb); sets,yw,yh,cw,ch=list(fb)[:5]; b=C.addressof(fb)+0x18; A=[]
    for s in range(sets):
        for k,(w,hh) in enumerate([(yw,yh),(cw,ch),(cw,ch)]):
            pt=(w+127)&~127; a=np.zeros(pt*(hh+4)+256,np.uint8); at=(a.ctypes.data+127)&~127; o=at-a.ctypes.data
            C.c_uint64.from_address(b+80*s+16*k).value=at; C.c_uint32.from_address(b+80*s+16*k+12).value=pt
            m=a[o:o+pt*hh].reshape(hh,pt); A.append(m[:H,:W] if k==0 else m[:(H+1)//2,:(W+1)//2])
    dll.BinkRegisterFrameBuffers(h,fb); N=N if last is None else min(N,last+1)
    try:
        for i in range(N):
            dll.BinkDoFrame(h); s=fb[5]; yield (i,A[s*3]) if not colour else (i,A[s*3:s*3+3])
            if i<N-1: dll.BinkNextFrame(h)
    finally: dll.BinkClose(h); os.remove(q)
def rgb(p):
    from PIL import Image
    H,W=p[0].shape; return Image.merge('YCbCr',[Image.fromarray(p[0].copy()),Image.fromarray(p[2].copy()).resize((W,H)),Image.fromarray(p[1].copy()).resize((W,H))]).convert('RGB')
