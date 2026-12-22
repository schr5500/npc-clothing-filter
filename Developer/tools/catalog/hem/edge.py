exec(open('cmp.py').read().split("print('hoodie'")[0]); B=0x44e21c90
T,IT=pickle.load(open('trim.pkl','rb')); nm=lambda i,w=B:(IT.get((i,w)) or IT.get((i,B)) or ('?',))[0]
c=collections.Counter(); 
for i,r in A[0].items():
    q=C[0][i]
    if r[4]==1 and r[12]>>1&1 and not q[12]>>1&1: c[nm(i),r[21],q[21]]+=1
print('no longer'); [print('  ',*k,n) for k,n in c.most_common(30)]
tr=open('C:/NPC-Work/work/allsets/R2/trees.bin','rb').read(); at=0; H=collections.Counter(); Z=collections.Counter(); W=collections.Counter()
while at<len(tr):
    s,cc,m,n=struct.unpack_from('<4I',tr,at); r0=at+16+m*8; rows=[struct.unpack_from('<III',tr,r0+k*12) for k in range(n)]; at=r0+n*12
    L=[(i,w) for i,w,_ in rows if i in A[0] and A[0][i][4] in(1,2)]
    if not L or 2*sum(A[0][i][4]==1 for i,_ in L)<=len(L): continue
    y=sh(C,L)
    if 0<y<=9:
        a=np.zeros(3872,np.uint8)
        for i,w in L:
            r=C[1].get((i,w)) or C[0][i]; k=struct.unpack_from('<H',r,8)[0]
            if k!=0xffff and C[0][i][4]==1: a|=C[2](k)
        g=np.flatnonzero(a[3627:3809]==0); H[len(g)]+=1
        for q in g: Z[q//13]+=1; 
        if len(g)>=6: W[tuple(sorted(nm(i,w) for i,w in L if A[0][i][5] in range(1,18) and 'undies' not in nm(i,w)))]+=1
print('points bare',sorted(H.items())); print('by row',sorted(Z.items())); [print(n,*k) for k,n in W.most_common(30)]
