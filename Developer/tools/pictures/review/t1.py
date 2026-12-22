import full,sys,time
from base import *
TXT,H,T=load()
for h in sys.argv[1:]:
    p=next(p for p in TXT if h in p); t=time.time(); print(full.job((p,'f_%s.jpg'%h)),full.full(p)[0].size,time.time()-t)
