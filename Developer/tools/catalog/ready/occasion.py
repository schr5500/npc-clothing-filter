"""occasion.py SRC DEFINE : the occasion of each outfit in shown.bin (bits 24-27) from what the outfit is for (outfit tags), not from its main garment alone."""
import sys,struct,pickle,collections
S=sys.argv[1]+'/shown.bin'; OT=pickle.load(open(sys.argv[2]+'/ot.pkl','rb'))
M={'swimming':1,'diving':1,'beach, pool or boat day':1,'nudist bathing':1,'everyday':2,'street living':2,'night out':3,'party':3,'stage dancing':3,'evening wear':3,'business or formal':4,'elegant dress':4,'funeral':4,'work':5,'sport':6,'sleep or home':7,'patient':7,'undressed':8,'costume':9}
b=bytearray(open(S,'rb').read()); c=collections.Counter(); un=collections.Counter()
for p in range(0,len(b),8):
    s,v=struct.unpack_from('<II',b,p); o=OT.get(s)
    if not o: c['no tags']+=1; continue
    k=M.get(o['garment_occasion']) or M.get(o['occasion'])
    if o['garment_occasion'] in('everyday','') and o['occasion'] in M and M[o['occasion']] in(3,5,6): k=M[o['occasion']]
    if o['world'].startswith('uniform'): k=5
    if not k: un[o['garment_occasion'],o['occasion']]+=1; c['left']+=1; continue
    c['same' if v>>24&15==k else 'changed']+=1; struct.pack_into('<I',b,p+4,v&~(15<<24)|k<<24)
open(S,'wb').write(b); print(dict(c),un.most_common(6))
