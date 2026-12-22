import sys; from big import big; from base import *
TXT,H,T=load(); X=[]
for k in sys.argv[2:]:
    p=next(p for p in TXT if k in p); X.append((k,p,0))
big(X,sys.argv[1],3,640)
