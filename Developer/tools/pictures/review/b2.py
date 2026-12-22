import sys,json; from big import big
M=json.load(open(sys.argv[1])); out=sys.argv[2]; S=[int(x) for x in sys.argv[3].split(',')]; n=int(sys.argv[4]) if len(sys.argv)>4 else 12
X=[('%d %s'%(i,M[i][0].split('\\')[-1][:-21]),M[i][0],0 if '_ui_' in M[i][0] else int([r for b in M[i][3].values() for w,r in b][0])) for i in S]
for k in range(0,len(X),n): big(X[k:k+n],'%s%d.jpg'%(out,k//n))
