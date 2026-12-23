"""the few cases where a piece of art lies inside a bigger sheet -> final3.pkl"""
import pickle
T=pickle.load(open('tags.pkl','rb')); F=pickle.load(open('final2.pkl','rb')); full=lambda s:[h for h in F if h.startswith(s)]
for a,b in('0057ff','0ddef9'),('03595f','0e657d'),('3912be','110110'),('b0369e','a17576'),('af9ab3','e70bdd'),('bfb03c','1e0da7'),('400a7f','362129'),('e993b8','46b09e'),('6f2f4e','87c5d8'),('6f2f4e','f72d1c'),('c4b038','b3bb4e'):
    for x in full(a):
        for y in full(b): F[y]|=F[x]&~1
for s in 'a869ac 5f0dda 296dd0 cf6cb7 278f82'.split():       # the town's seal on a police badge: a figure nobody can make out in the game
    for h in full(s): F[h]=T[h][1]
for h in full('19843e'): F[h]|=0x4000
for h in full('0ec818')+full('c12318'): F[h]&=~8
pickle.dump(F,open('final3.pkl','wb'))
