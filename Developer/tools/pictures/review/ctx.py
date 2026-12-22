import json,sys,re; from base import *
TXT,H,T=load(); M=json.load(open('full_miss.json')); L={}
for f in glob.glob('part_*.tsv'):
    for l in open(f,encoding='utf-8-sig'):
        a=l.rstrip('\n').split('\t')
        if len(a)==3: L[a[0],a[1]]=a[2]
no=re.compile(r"^\W*[\wåäÅÄö\"'„•»)|/]*HO[SE]?\W*$|FUKARU|FUKUGO|STRONZO",re.I)
for i,(p,h,c,m,o) in enumerate(M):
    if len(sys.argv)>1 and i<int(sys.argv[1]): continue
    S=[(w,r) for b in m.values() for w,r in b if not (re.search(r'ho\W*$|HO\W|FUKARU|FUKUGO|STRONZO|^ho',w,re.I) and not re.match('hoe|hos$',w,re.I))]
    if not S: continue
    print(i,p.split('\\')[-1][:-21].replace('_ttdb',''),'w%x c%s'%(h,c))
    for w,r in S[:4]:
        t=L.get((p[-20:-4],r),''); k=t.find(w); print('     ',w,'@'+r,'|',t[max(0,k-60):k+60+len(w)])
