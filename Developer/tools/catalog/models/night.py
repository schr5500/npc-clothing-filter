import sys;sys.dont_write_bytecode=True
S_=r"C:\NPC-Work"
sys.path[:0]=[S_+r"\link2",S_+r"\geo",S_+r"\meshlink"]
import pickle,struct,meas2
from meas2 import *
A=pickle.load(open(S_+r'\link2\all_meas.pkl','rb'));da=pickle.load(open(S_+r'\meshlink\drall.pkl','rb'));f='dressnightgown_fr1_000_loose_mid'
D[f+'_full']=[dict(addr=o,gpu=v[1]) for o,v in da.items() if v[0]==f+'_full']
a,o,s=meas2.work((f,None));print(s,o and (o['how'],round(o['score'],3),o['n'],{k:round(v,2) for k,v in o['exp'].items()}))
if o:A[f]=o;pickle.dump(A,open(S_+r'\link2\all_meas.pkl','wb'))
b=open(S_+r'\link2\before\child.bin','rb').read();c={x[0] for x in struct.iter_unpack('<I',b)}|{0x2ffc8488,0x3467ae70,0x9d8bdf4a,0xec43c1eb}
open(S_+r'\link2\out\child.bin','wb').write(b''.join(struct.pack('<I',i) for i in sorted(c)));print('child items',len(b)//4,'->',len(c))
