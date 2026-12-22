"""nscan.py k K : exposure detector over full-size pictures in overlapping parts, four directions -> ns_<k>.csv"""
import sys,pickle,re,csv,os,numpy as np; import full,ttpf; from PIL import Image
import onnxruntime as ort
k,K=int(sys.argv[1]),int(sys.argv[2]); so=ort.SessionOptions(); so.intra_op_num_threads=1; so.inter_op_num_threads=1
S=ort.InferenceSession('C:/NPC-Work/work/stage2/scenes/pipdl/nudenet/320n.onnx',so,providers=['CPUExecutionProvider']); I=S.get_inputs()[0].name
def run(im):
    a=np.asarray(im,dtype=np.float32)/255; r=S.run(None,{I:a.transpose(2,0,1)[None]})[0][0][4:]; return r.max(1)
P=pickle.load(open('todo.pkl','rb'))[int(sys.argv[3])]; fo=open('ns%s_%d.csv'%(sys.argv[3],k),'w',newline=''); out=csv.writer(fo); n=0
for p in P[k::K]:
    d,f=re.split(r'[\\/]',p)[-2:]
    try:
        x=ttpf.desc(full.T(full.pack(d)).D[int(f.split('_')[-2])])
        if max(x['w'],x['h'])<=512 or min(x['w'],x['h'])<128: continue
        im,_,_=full.full(p); im=im.convert('RGB')
    except Exception as e: continue
    if max(im.size)>1024: im.thumbnail((1024,1024),Image.BOX)
    W,H=im.size
    if np.asarray(im.resize((64,64))).std()<8: continue
    best=np.zeros((4,18),np.float32); at=[None]*4
    def at_(t,W,H):
        st=t*7//10; xs=[0] if W<=t else list(range(0,W-t+1,st))+[W-t]; ys=[0] if H<=t else list(range(0,H-t+1,st))+[H-t]
        return [(x,y) for x in sorted(set(xs)) for y in sorted(set(ys))]
    for t,R in ((512,(0,)),(640,(1,2,3))):
        for x0,y0 in at_(t,W,H):
            c=im.crop((x0,y0,x0+t,y0+t)).resize((320,320),Image.BILINEAR)
            if np.asarray(c.resize((40,40))).std()<10: continue
            for r in R:
                s=run(c.rotate(90*r)); m=s[[0,2,3,4,5,6,11,13,14,16,17]].max()
                if at[r] is None or m>at[r][0]: at[r]=(float(m),x0,y0,t)
                best[r]=np.maximum(best[r],s)
    out.writerow([p[-20:-4]]+[a and '%.2f:%d:%d:%d'%a for a in at]+['%.2f'%v for v in best.max(0)]); n+=1
    fo.flush()
print(k,n)
