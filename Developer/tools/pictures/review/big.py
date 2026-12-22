import full,sys,json; from base import *; from PIL import Image,ImageDraw
def big(L,out,C=4,W=490):
    # L: (label, png, rot)
    R=(len(L)+C-1)//C; I=Image.new('RGB',(C*W,R*W),(90,90,90)); d=ImageDraw.Draw(I)
    for j,(l,p,r) in enumerate(L):
        full.job((p,'zz.jpg')); a=Image.open('zz.jpg').convert('RGB')
        if r: a=a.rotate(-90*r,expand=True)
        a.thumbnail((W-4,W-14)); I.paste(a,(j%C*W,j//C*W+12)); d.text((j%C*W+2,j//C*W),l,fill=(255,255,0))
    I.save(out,quality=88)
if __name__=='__main__':
    M=json.load(open('full_miss.json')); 
    S=[1,7,12,16,18,20,31,33,38,45,54,65,86,99,170,180,181,183,187,194,195,196,199,200,214,217,219,222,243,247,159,127]
    X=[('%d %s'%(i,M[i][0].split('\\')[-1][:-21]),M[i][0],int([r for b in M[i][3].values() for w,r in b][0])) for i in S]
    for k in range(0,len(X),12): big(X[k:k+12],'v%d.jpg'%(k//12))
