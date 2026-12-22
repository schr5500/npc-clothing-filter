"""category (+24) of every piece, read only from the game's pack records, with the project's own reader"""
import sys,pickle,time
src=open('C:/NPC-Work/Catalog/tools/compat/build_kinds.py',encoding='utf-8').read().split('def chain(i)')[0]
sys.argv=['x','C:/Game/packs.rpf','C:/NPC-Work','C:/NPC-Work/source/src/garments.bin','NUL']
t=time.time(); exec(src)
pickle.dump(P,open('C:/NPC-Work/tags/fix/pcat.pkl','wb')); print(len(P),bad,sum(1 for v in P.values() if v[1]),'%.0fs'%(time.time()-t))
