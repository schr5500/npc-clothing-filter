"""old measure against the grid on the game's own outfits"""
import struct,collections,numpy as np,pickle
def load(D):
    D+='/'; g=open(D+'garments.bin','rb').read(); G={struct.unpack_from('<I',g,k)[0]:g[k:k+32] for k in range(0,len(g),32)}; W={}
    for f in('worn.bin','ways.bin'):
        x=open(D+f,'rb').read()
        for k in range(4,len(x),28): W[struct.unpack_from('<II',x,k)]=x[k:k+28]
    m=open(D+'masks.bin','rb').read(); st=struct.unpack_from('<I',m,4)[0]; r=open(D+'regions.bin','rb').read(); rs=struct.unpack_from('<I',r,4)[0]; o=8+5*rs
    return G,W,lambda k:np.unpackbits(np.frombuffer(m[12+k*st:8+(k+1)*st],np.uint8))[:3872],np.unpackbits(np.frombuffer(r[o+4:o+rs],np.uint8))[:3872].astype(bool)
A=load('bak2'); C=load('C:/NPC-Work/source/src')
def sh(X,L):
    G,W,mk,p=X; a=np.zeros(3872,np.uint8)
    for i,w in L:
        r=W.get((i,w)) or G[i]; k=struct.unpack_from('<H',r,8)[0]
        if k!=0xffff and G[i][4]==1: a|=mk(k)
    return 100*(p&(a==0)).sum()/p.sum()
B=0x44e21c90
print('hoodie',sh(C,[(0xf053d9fc,B),(0x6884923e,B)]),'corset',sh(C,[(0x0f941aa9,B),(0x1ec13330,B)]))
T,IT=pickle.load(open('trim.pkl','rb')); nm=lambda i,w:(IT.get((i,w)) or IT.get((i,B)) or ('?',))[0]
tr=open('C:/NPC-Work/work/allsets/R2/trees.bin','rb').read(); at=0; H=collections.Counter(); ex=[];less=[]
while at<len(tr):
    s,c,m,n=struct.unpack_from('<4I',tr,at); r0=at+16+m*8; rows=[struct.unpack_from('<III',tr,r0+k*12) for k in range(n)]; at=r0+n*12
    L=[(i,w) for i,w,_ in rows if i in A[0] and A[0][i][4] in(1,2)]
    if not L or 2*sum(A[0][i][4]==1 for i,_ in L)<=len(L): continue
    x,y=sh(A,L),sh(C,L); H['was shown' if x>6 else 'was covered','0' if y==0 else '<=3' if y<=3 else '<=15' if y<=15 else '<=30' if y<=30 else '<=60' if y<=30 else '>60']+=1
    if x<=6 and y>3: ex.append((y,tuple(sorted(nm(i,w) for i,w in L if A[0][i][5] in range(1,18)))))
    if x>6 and y<=3: less.append((x,y,'%08x'%s,[nm(i,w) for i,w in L if A[0][i][5] in range(1,18)]))
for k in sorted(H): print(k,H[k])
import random; random.seed(3)
for y,l in random.sample(ex,12): print(round(y),l)
print('less',len(less)); [print(*l) for l in less[:6]]
pickle.dump(ex,open('ex.pkl','wb'))
