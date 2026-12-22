import glob,re,math,os
R={}
for f in glob.glob('qr*.txt'):
    for l in open(f,encoding='utf-8-sig'):
        c=l.rstrip('\r\n').split('\t'); g=int(re.search(r'_(\d+)\.jpg',c[0])[1]); W,H,*a=c[1].split(); a=float(a[0]) if a and a[0] else 0; W,H=int(W),int(H)
        for q in c[2:]:
            p=q.rsplit(' ',4)
            if len(p)==5 and re.search('jacul|bone',p[0],re.I):
                x,y,w,h=map(int,p[1:]); cx,cy=x+w/2-W/2,y+h/2-H/2; t=math.radians(a); X=cx*math.cos(t)-cy*math.sin(t)+W/2; Y=cx*math.sin(t)+cy*math.cos(t)+H/2; h=max(h,16)
                n='Boner' if 'one' in p[0] else 'Ejaculatamine'
                if n[0]=='E' and p[0].startswith('jac'): X-=5; w+=10
                if p[0]=='Bone': X+=5; w+=10
                R.setdefault(g,[]).append('%s %d %d %d %d'%(n,X-w/2,Y-h/2,w,h))
open('xm190.tsv','w').write(''.join('x\\m190_%05d.jpg\t1920 1080\t%s\n'%(g,'\t'.join(L)) for g,L in sorted(R.items())))
