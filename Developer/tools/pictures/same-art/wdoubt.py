"""rev4: word doubts to settle by eye: today's word tag no reader read, and unsure readings with a new bit -> chk/wd_N.jpg, wd.pkl"""
import json,pickle
from PIL import Image,ImageDraw
from final import wb
T=pickle.load(open('tags.pkl','rb')); F=pickle.load(open('final4.pkl','rb')); L=pickle.load(open('rev4_list.pkl','rb')); C={'strong':1,'slur':2,'mild':4,'sexual':8}; W={}
for x in json.load(open('rev4/words.json',encoding='utf8')):
    for w in x['words']: W[w['n']]=(w['text'],wb(w['text'])|sum(C[c] for c in set(w['cats'])),w['sure'])
Q=[]
for n,h in enumerate(L):
    o=F[h]>>4&15; t,c,s=W.get(n,('',0,True))
    if o&~c: Q.append((n,f'old {o:x} read {c:x} {t[:40]}'))
    elif c&~o and not s: Q.append((n,f'unsure new {c&~o:x}: {t[:46]}'))
print(len(Q),[q for q in Q if 'unsure' in q[1]]); pickle.dump((Q,W),open('wd.pkl','wb'))
S,N=640,9
for s in range(0,len(Q),N):
    im=Image.new('RGB',(3*S,3*(S+16)),(35,35,35)); d=ImageDraw.Draw(im)
    for j,(n,t) in enumerate(Q[s:s+N]):
        p=Image.open(T[L[n]][0]).convert('RGBA'); p=Image.alpha_composite(Image.new('RGBA',p.size,(100,100,100,255)),p).convert('RGB'); f=min((S-4)/p.width,S/p.height,3); p=p.resize((max(1,int(p.width*f)),max(1,int(p.height*f))),Image.LANCZOS); im.paste(p,(j%3*S,j//3*(S+16))); d.text((j%3*S+2,j//3*(S+16)+S),f'{n} {t}',fill='yellow',font_size=13)
    im.save(f'chk/wd_{s//N}.jpg',quality=90)
