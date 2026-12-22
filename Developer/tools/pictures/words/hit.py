import subprocess,re,collections,glob,json
X=[]
for f in sorted(glob.glob('*.tsv')):
    for l in open(f,encoding='utf-8-sig'):
        p,t=l.rstrip('\n').split('\t',1); t=t.strip()
        if len(t)>2: X.append((p,re.sub(r'[\t\r\n]+',' ',t)))
print(len(X))
B={1:'strong',2:'slur',4:'mild',8:'sexual'}; H=collections.defaultdict(dict)
inp=''.join('%d\t%s\n'%(i,t) for i,(p,t) in enumerate(X)).encode('utf8')
for b in B:
    r=subprocess.run(['../data_work/cens/new.exe',str(b)],input=inp,capture_output=True).stdout.decode('utf8','replace').split('\n')
    for l in r:
        if '\t' not in l: continue
        i,t=l.split('\t',1); i=int(i)
        if t!=X[i][1]:
            H[i][B[b]]=[w for w,v in zip(X[i][1].split(),t.split()) if w!=v]
near=re.compile(r'fuc|fuk|fck|sh[i1l]t\b|b[i1l]tch|\bass\b|asshol|dick|cock\b|pussy|boob|tit[sz]\b|booty|\bho[e3]s?\b|slut|whore|cunt|horny|\bcum|mierd|puta|\bco[nñ]o|p[o0]rn|\bsex|nude|naked|xxx|strip ?club|hooker|orgas|vagin|penis|erect|\bbj\b|blow ?job|anal\b|n[i1]gg|fagg|wank|dildo|escort|topless|\bmilf|thicc|balls\b|suck|lick',re.I)
out=[]
for i,(p,t) in enumerate(X):
    if i in H or near.search(t): out.append(dict(h=p[-20:-4],p=p,t=t,hit=H.get(i,{})))
json.dump(out,open('hits.json','w',encoding='utf8'),ensure_ascii=False)
print('hits',len(H),'with near',len(out)); print(collections.Counter(k for v in H.values() for k in v))
