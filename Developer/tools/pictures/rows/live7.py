"""which newly tagged pictures the game has loaded, and whether they were hidden"""
import struct,csv,re,sys,pickle; sys.path.insert(0,'../rev_pictures')
def T(p): b=open(p,'rb').read(); n=struct.unpack_from('<I',b,8)[0]; return dict(zip(struct.unpack_from('<%dQ'%n,b,24),struct.unpack_from('<%dI'%n,b,24+8*n)))
A,B=T('new.bin'),T('new7.bin'); N={k for k in B if A.get(k)!=B[k]}; seen={}
for l in open('C:/NPC-Work/testbed/LMB/mods/media-events.log',encoding='utf8',errors='replace'):
    m=re.search(r'picture ([0-9a-f]+) info=([0-9a-f]+) hidden=(\d)',l)
    if m and int(m[1],16) in N: seen[int(m[1],16)]=(m[2],m[3])
import collections; print('new keys',len(N),'loaded so far',len(seen),collections.Counter(v[1] for v in seen.values()))
import os; os.chdir('../rev_pictures'); import full
P={x[0][-20:-4]:x[0] for x in pickle.load(open('prof.pkl','rb'))}; F={}
W={}
import json
U=pickle.load(open('ns_g.pkl','rb'))
for f in json.load(open('gfinds.json',encoding='utf8')):
    for h in U[f['index']][2]: W[h]=f['what'][:70]
for r in csv.DictReader(open('../pics5/rows7.csv')):
    d,f=re.split(r'[\\/]',P[r['hash']])[-2:]; cs,_,_=full.T(full.pack(d)).tex_chunks(int(f.split('_')[-2]))
    for c in cs:
        k=c.off|(c.stored&0xffffff)<<40
        if k in seen and r['hash'] not in F: F[r['hash']]=1; print(seen[k],d[:14],f.split('_')[-2],W.get(r['hash'],''))
