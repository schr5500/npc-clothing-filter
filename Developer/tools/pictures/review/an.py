import subprocess,sys,json,tab; from base import *
TXT,H,T=load(); tag={r['hash']:r for r in T}; first=open('w.py').read
old=json.load(open(D+'hits3.json',encoding='utf8')); oldh={o['h']:o['hit'] for o in old}
X=[]
for f in sorted(glob.glob('part_*.tsv')):
    for l in open(f,encoding='utf-8-sig'):
        a=l.rstrip('\n').split('\t')
        if len(a)==3 and a[1]!='E' and len(a[2])>2: X.append((a[0],a[1],a[2]))
print('texts',len(X),'pictures',len({x[0] for x in X}))
B={1:'strong',2:'slur',4:'mild',8:'sexual'}; F={}
inp=''.join('%d\t%s\n'%(i,x[2]) for i,x in enumerate(X)).encode('utf8')
for b in B:
    r=subprocess.run(['../data_work/cens/new.exe',str(b)],input=inp,capture_output=True).stdout.decode('utf8','replace').split('\n')
    for l in r:
        if '\t' not in l: continue
        i,t=l.split('\t',1); i=int(i); a,b2=X[i][2].split(),t.split()
        if t!=X[i][2]:
            w=[u for u,v in zip(a,b2) if u!=v] if len(a)==len(b2) else ['?']
            F.setdefault(X[i][0],{}).setdefault(b,set()).update((u,X[i][1]) for u in w)
json.dump({h:{b:sorted(v) for b,v in d.items()} for h,d in F.items()},open('full_hits.json','w'))
out=[]
for h,d in F.items():
    p=H[h][0]; 
    v=[x for x in tab.info(p) if x is not None]; have=(v[0]>>4&15) if v else 0
    miss={b:s for b,s in d.items() if not have&b}
    if miss: out.append((p,have,(v[0]&15) if v else None,miss,sorted(oldh.get(h,{}))))
out.sort(key=lambda r:(min(r[3])!=1,r[0])); json.dump([(p,h,c,{b:sorted(s) for b,s in m.items()},o) for p,h,c,m,o in out],open('full_miss.json','w'))
print(len(F),'pictures with listed words;',len(out),'with a bit the table lacks')
for i,(p,h,c,m,o) in enumerate(out): print(i,p.split('\\')[-1][:-21].replace('ttdb_',''),'have w%x cats %s'%(h,c),{B[b][:3]:' '.join(u+('' if r=='0' else '@'+r) for u,r in sorted(s))[:60] for b,s in m.items()},'old:'+','.join(o))
