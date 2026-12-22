"""all word readings (own and the reviewer's), which are blocked -> det.json {video:[[frame,bits,word,x,y,w,h]]}"""
import glob,re,subprocess,collections,json
F={}
for f in sorted(glob.glob('../vocr/w*.tsv')+glob.glob('../rev_videos/[HKW]?.tsv')+glob.glob('x*.tsv')):
    for l in open(f,encoding='utf-8-sig'):
        c=l.rstrip('\r\n').split('\t')
        if len(c)<3: continue
        n=re.split(r'[\\/]',c[0])[-1][:-4]
        if not re.match(r'^[ms]\d{3}_\d+$',n) or n.startswith('m190') and 'm190' not in f: continue
        W,H=map(int,c[1].split()); T=[]
        for q in c[2:]:
            p=q.rsplit(' ',4)
            if len(p)<5: continue
            T.append((p[0].replace(' ',''),int(p[1])/W,int(p[2])/H,int(p[3])/W,int(p[4])/H))
        F.setdefault((n[:4],int(n[5:])),[]).append(T)
json.dump(sorted([v,f] for v,f in F),open('read.json','w'))
ids=[(k,i) for k in sorted(F) for i in range(len(F[k]))]; tok=lambda k:F[k[0]][k[1]]
inp=''.join('%d\t%s\n'%(i,' '.join(t[0] for t in tok(k))) for i,k in enumerate(ids)).encode('utf8')
hit=collections.defaultdict(int)
for b in (1,2,4,8):
    for l in subprocess.run(['../data_work/cens/new.exe',str(b)],input=inp,capture_output=True).stdout.decode('utf8','replace').split('\n'):
        if '\t' not in l: continue
        i,t=l.split('\t',1); i=int(i); a=[x[0] for x in tok(ids[i])]; t=t.split(' ')
        if len(a)==len(t):
            for j,(x,y) in enumerate(zip(a,t)):
                if x!=y: hit[i,j]|=b
NO=re.compile(r"^\W*(ho'?s?|hoes?|tit(\.t)?|coon.*|dang|christ|ass[.€$]\S+|e//.*|ass-)\W*$",re.I); ONLY={'anal':{'s163','m246'},'culo':{'s150'}}
g=r"[\*'\.#•·°]{1,2}"
EX=[(1,re.compile(r"fuck|f"+g+r"c?k|shit|sh"+g+r"t|b[i1l]tch|b"+g+r"tch|\bb.?tch\b|dafu[qg]|myass|asswax|sshh?i+t",re.I)),(4,re.compile(r"p"+g+"ssed|juicyass",re.I)),
    (8,re.compile(r"\.xxx|sploog|pornog|coochie|p"+g+"ssy|d"+g+r"ck\b|havesex|buttto|^sexy?$",re.I))]
SKIP=re.compile(r'shitake|matsushit|hitch',re.I)
D=collections.defaultdict(list); seen=collections.defaultdict(lambda:[0,set(),0])
for i,k in enumerate(ids):
    for j,t in enumerate(tok(k)):
        b0=b=hit.get((i,j),0); cut=None
        for eb,r in EX:
            m=r.search(t[0])
            if m and not SKIP.search(t[0]):
                b|=eb
                if len(t[0])-len(m.group())>3 and t[0][0] not in '#@': cut=(m.start(),m.end())
        w=re.sub(r'\W','',t[0].lower())
        if not b or NO.match(t[0]) or (w in ONLY and k[0][0] not in ONLY[w]): continue
        x,y,ww,h=t[1:]; n=len(t[0]); glue=int(bool(cut) and not b0)
        if glue: a0=max(0,cut[0]-.9)/n; a1=min(n,cut[1]+.9)/n; x,ww=x+ww*a0,ww*(a1-a0)
        D[k[0][0]].append([k[0][1],b,t[0],x,y,ww,h,glue]); s=seen[(t[0].lower() if not b0 else w),b]; s[0]+=1; s[1].add(k[0][0])
json.dump(D,open('det.json','w'))
print(len(D),'videos',sum(map(len,D.values())),'readings of',len(F),'frames'); print(' | '.join('%s:%d %d %s'%(k[0],k[1],v[0],','.join(sorted(v[1])[:4])) for k,v in sorted(seen.items())))
