"""frames of the unseen shots -> vid/f2/<id>_<frame>.jpg ; then sheets vid/r_NN.jpg with today's tags"""
import ctypes as C,csv,os,sys,pickle,collections
from multiprocessing import Pool
import numpy as np
from PIL import Image,ImageDraw
S='C:/NPC-Work/work/stage2/scenes/'; G='C:/Game/'
def job(a):
    i,fs=a; dll=C.WinDLL(r'C:/Tools/bink2w64.dll'); dll.BinkOpen.restype=C.c_void_p; dll.BinkOpen.argtypes=[C.c_char_p,C.c_uint32]
    for f in ['BinkDoFrame','BinkNextFrame','BinkClose']: getattr(dll,f).argtypes=[C.c_void_p]
    dll.BinkCopyToBuffer.argtypes=[C.c_void_p,C.c_void_p,C.c_int32]+[C.c_uint32]*4
    r=V[i]; off=int(r['offset'],16)
    if r['archive']=='movies.rpf': rpf,n=G+'movies.rpf',mv.get(off)
    else: rpf,n=G+'pack/story000/story000.rpf',st.get(off)
    if not n: return i,'no size'
    with open(rpf,'rb') as f: f.seek(off); data=f.read(n)
    p=f'vid/f2/{i}.bk2'; open(p,'wb').write(data); h=dll.BinkOpen(p.encode(),0)
    if not h: os.remove(p); return i,'open fail'
    W,H,NF=(C.c_uint32*3).from_address(h); buf=C.create_string_buffer(W*H*4); want=set(fs); last=max(fs); k=0
    for x in range(min(NF,last+1)):
        dll.BinkDoFrame(h)
        if x in want:
            dll.BinkCopyToBuffer(h,buf,W*4,H,0,0,FLAG); im=Image.frombuffer('RGBA',(W,H),buf,'raw',MODE,0,1).convert('RGB'); im.thumbnail((640,640)); im.save(f'vid/f2/{i}_{x}.jpg',quality=88); k+=1
        dll.BinkNextFrame(h)
    dll.BinkClose(h); os.remove(p); return i,k
V={r['id']:r for r in csv.DictReader(open(S+'videos.csv',encoding='utf8'))}
mv={int(r['offset'],16):int(r['size']) for r in csv.DictReader(open(S+'walk_movies.csv'))}; st={int(r['offset']):int(r['size']) for r in csv.DictReader(open(S+'story_bink_raw.csv'))}
FLAG,MODE=3,'BGRA'
if __name__=='__main__':
    os.makedirs('vid/f2',exist_ok=True); Q=pickle.load(open('vid/shots2.pkl','rb')); T=collections.defaultdict(list)
    for i,m,x,y in Q:
        T[i]+=[m] if y-x<45 else [x+(y-x)//4,x+3*(y-x)//4]
    J=sorted(T.items(),key=lambda t:-max(t[1])); 
    if len(sys.argv)>1: J=J[-3:]
    with Pool(12) as p: R=p.map(job,J,1)
    print(sum(isinstance(k,int) and k for _,k in R),'of',sum(map(len,T.values())),[r for r in R if not isinstance(r[1],int)])
