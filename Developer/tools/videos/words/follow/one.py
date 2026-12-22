"""one.py ID FROM TO STEP : frames of one video -> one/<id>_<frame>.png, first decoded frame = 0"""
import ctypes as C,csv,sys,numpy as np
from PIL import Image
S='C:/NPC-Work/Tools/stage2/scenes/'; G='C:/Game/'
v,a,z,s=sys.argv[1],*map(int,sys.argv[2:5])
dll=C.WinDLL(r'C:\Bink\bink2w64.dll'); dll.BinkOpen.restype=C.c_void_p; dll.BinkOpen.argtypes=[C.c_char_p,C.c_uint32]
for f in ['BinkDoFrame','BinkNextFrame','BinkClose']: getattr(dll,f).argtypes=[C.c_void_p]
dll.BinkCopyToBuffer.argtypes=[C.c_void_p,C.c_void_p,C.c_int32,C.c_uint32,C.c_uint32,C.c_uint32,C.c_uint32]
r=next(r for r in csv.DictReader(open(S+'videos.csv',encoding='utf-8')) if r['id']==v); off=int(r['offset'],16)
mv={int(r['offset'],16):int(r['size']) for r in csv.DictReader(open(S+'walk_movies.csv'))}; st={int(r['offset']):int(r['size']) for r in csv.DictReader(open(S+'story_bink_raw.csv'))}
rpf,n=(G+'movies.rpf',mv.get(off)) if r['archive']=='movies.rpf' else (G+'pack/story000/story000.rpf',st.get(off))
with open(rpf,'rb') as f: f.seek(off); open('one/t.bk2','wb').write(f.read(n))
h=dll.BinkOpen(b'one/t.bk2',0); W,H,N=(C.c_uint32*3).from_address(h); buf=C.create_string_buffer(W*H*4); print(W,H,N)
for i in range(min(N,z+1)):
    dll.BinkDoFrame(h)
    if i>=a and (i-a)%s==0: dll.BinkCopyToBuffer(h,buf,W*4,H,0,0,3); Image.fromarray(np.frombuffer(buf,np.uint8).reshape(H,W,4)[:,:,[2,1,0]]).save('one/%s_%05d.png'%(v,i))
    if i<N-1: dll.BinkNextFrame(h)
dll.BinkClose(h)
