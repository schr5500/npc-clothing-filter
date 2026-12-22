import full,sys; from base import *; from PIL import Image
TXT,H,T=load()
def get(k):
    p=H[T[int(k)]['hash']][0] if k.isdigit() and len(k)<4 else next(p for p in TXT if k in p)
    full.job((p,'z_%s.jpg'%k)); return Image.open('z_%s.jpg'%k)
if __name__=='__main__':
    for a in sys.argv[1:]:
        k,*c=a.split(':'); im=get(k)
        if c: x=[float(v) for v in c[0].split(',')]; im=im.crop((int(x[0]*im.width),int(x[1]*im.height),int(x[2]*im.width),int(x[3]*im.height)))
        if max(im.size)>1400: im.thumbnail((1400,1400))
        im.save('z_%s.jpg'%k,quality=88); print(k,im.size)
