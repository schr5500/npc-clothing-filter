"""every 12th frame of every video (skipping frames that look like the last kept one) -> f/<id>_<frame>.jpg"""
import ctypes as C,csv,os,sys,numpy as np
from PIL import Image
S='C:/NPC-Work/Tools/stage2/scenes/'; G='C:/Game/'
C.windll.kernel32.SetPriorityClass(C.c_void_p(-1),0x40)
dll=C.WinDLL(r'C:\Bink\bink2w64.dll'); dll.BinkOpen.restype=C.c_void_p; dll.BinkOpen.argtypes=[C.c_char_p,C.c_uint32]
for f in ['BinkDoFrame','BinkNextFrame','BinkClose']: getattr(dll,f).argtypes=[C.c_void_p]
dll.BinkCopyToBuffer.argtypes=[C.c_void_p,C.c_void_p,C.c_int32,C.c_uint32,C.c_uint32,C.c_uint32,C.c_uint32]
k,K=int(sys.argv[1]),int(sys.argv[2]); v=list(csv.DictReader(open(S+'videos.csv',encoding='utf-8')))
mv={int(r['offset'],16):int(r['size']) for r in csv.DictReader(open(S+'walk_movies.csv'))}; st={int(r['offset']):int(r['size']) for r in csv.DictReader(open(S+'story_bink_raw.csv'))}
import json; PL=json.load(open('plan.json')); v=[r for r in v if r['id'] in PL]; v.sort(key=lambda r:-max(PL[r['id']]))
for r in v[k::K]:
    if os.path.exists('g/%s.done'%r['id']): continue
    off=int(r['offset'],16); rpf,n=(G+'movies.rpf',mv.get(off)) if r['archive']=='movies.rpf' else (G+'pack/story000/story000.rpf',st.get(off))
    if not n: print('no size',r['id'],flush=True); continue
    with open(rpf,'rb') as f: f.seek(off); data=f.read(n)
    p='g/d%s.bk2'%r['id']; open(p,'wb').write(data); h=dll.BinkOpen(p.encode(),0)
    if not h: print('open fail',r['id'],flush=True); os.remove(p); continue
    W,H,NF=(C.c_uint32*3).from_address(h); buf=C.create_string_buffer(W*H*4); last=None
    want=set(PL[r['id']]); open('g/%s.size'%r['id'],'w').write('%d %d %d'%(W,H,NF))
    for i in range(min(NF,max(want)+1)):
        dll.BinkDoFrame(h)
        if i in want:
            dll.BinkCopyToBuffer(h,buf,W*4,H,0,0,3); a=np.frombuffer(buf,np.uint8).reshape(H,W,4)[:,:,[2,1,0]]
            I=Image.fromarray(a)
            if W<1000: I=I.resize((W*2,H*2),Image.BICUBIC)
            elif W>1920: I=I.resize((1920,H*1920//W),Image.BOX)
            I.save('g/%s_%05d.jpg'%(r['id'],i),quality=90)
        if i<NF-1: dll.BinkNextFrame(h)
    dll.BinkClose(h); os.remove(p); open('g/%s.done'%r['id'],'w').close()
print('END',k,flush=True)
