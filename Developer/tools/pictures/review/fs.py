import json,tab; from base import *; from PIL import Image,ImageDraw
TXT,H,T=load(); pr={x[0]:x for x in pickle.load(open('prof.pkl','rb'))}; tg={r['hash'] for r in T}
R=json.load(open('flags.json')); A=[(p,c) for p,s,c,t,v in sorted(R,key=lambda r:-r[2]) if not s]; A+=[(p,c) for p,s,c,t,v in R if s]
def sh(L,out,W=165,C=12):
    I=Image.new('RGB',(C*W,((len(L)+C-1)//C)*W),(255,0,255)); d=ImageDraw.Draw(I)
    for j,(p,l) in enumerate(L):
        a=Image.open(p).convert('RGBA'); a.thumbnail((W-3,W-3)); b=Image.new('RGB',a.size,(255,0,255)); b.paste(a.convert('RGB'),(0,0),a.getchannel('A')); I.paste(b,(j%C*W,j//C*W)); d.rectangle((j%C*W,j//C*W,j%C*W+58,j//C*W+11),fill=(0,0,0)); d.text((j%C*W+1,j//C*W),l,fill=(255,255,0))
    I.save(out,quality=85)
if __name__=='__main__':
    sh([(p,'%d %.2f'%(i,c)) for i,(p,c) in enumerate(A)][:96],'fa0.jpg'); sh([(p,'%d %.2f'%(i,c)) for i,(p,c) in enumerate(A)][96:],'fa1.jpg')
    B=[]
    for p in TXT:
        if p[-20:-4] in tg or pr[p][4]<.05: continue
        v=[x for x in tab.info(p) if x]
        if v and v[0]>>24>3: B.append((p,pr[p][4]))
    json.dump(B,open('B.json','w')); print(len(B))
    for s in range(0,len(B),120): sh([(p,'%d %.2f'%(s+i,c)) for i,(p,c) in enumerate(B[s:s+120])],'fb%d.jpg'%(s//120))
