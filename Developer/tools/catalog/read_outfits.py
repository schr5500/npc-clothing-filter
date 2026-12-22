# One-time extract so later checks are instant: item->variant tags, outfit->members, adult/child body per item.
import sys;sys.dont_write_bytecode=True;import time;t=time.time()
import sqlite3,pickle,collections,re,json
A=r'C:/NPC-Work';S=r"C:\NPC-Work"
con=sqlite3.connect(f'file:{A}/Research164/garments.sqlite?mode=ro',uri=True)
var={}
for i,v in con.execute('select item,variant from item'):var.setdefault(i,v)
print('items',len(var),'%.0fs'%(time.time()-t),flush=True)
need=set(var.values());tag=collections.defaultdict(list)
for v,a,b in con.execute('select variant,attr,value from tag'):
 if v in need:tag[v].append((a,b))
print('tags',len(tag),'%.0fs'%(time.time()-t),flush=True)
mem=collections.defaultdict(set)
for o,i,l,c in con.execute('select outfit,item,library,category from member'):mem[o].add((i,l,c))
print('sets',len(mem),'%.0fs'%(time.time()-t),flush=True)
pickle.dump(({i:tag.get(v,[]) for i,v in var.items()},dict(mem)),open(S+r'\suits\db.pkl','wb'),4);print('%.0fs'%(time.time()-t))
