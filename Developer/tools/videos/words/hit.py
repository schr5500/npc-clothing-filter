import subprocess,re,collections,glob,json,sys
X=[]
for f in sorted(glob.glob('v*.tsv')):
    for l in open(f,encoding='utf-8-sig'):
        p,t=l.rstrip('\n').split('\t',1); t=re.sub(r'\s+',' ',t).strip()
        if len(t)>2: X.append((re.split(r'[\\/]',p)[-1][:-4],t))
X.sort(); print(len(X)); B={1:'strong',2:'slur',4:'mild',8:'sexual'}; H=collections.defaultdict(dict)
inp=''.join('%d\t%s\n'%(i,t) for i,(p,t) in enumerate(X)).encode('utf8')
for b in B:
    for l in subprocess.run(['../data_work/cens/new.exe',str(b)],input=inp,capture_output=True).stdout.decode('utf8','replace').split('\n'):
        if '\t' in l:
            i,t=l.split('\t',1); i=int(i)
            if t!=X[i][1]: H[i][B[b]]=[w for w,v in zip(X[i][1].split(),t.split()) if w!=v]
near=re.compile(r'fuc|fuk|fck|b[i1l]tch|\bass\b|asshol|pussy|boob|tit[sz]\b|booty|\bho[e3]s?\b|slut|whore|cunt|horny|\bcum\b|mierd|p[o0]rn|\bsex|nude|naked|xxx|strip ?club|hooker|orgas|vagin|penis|erecti|blow ?job|n[i1]gg|fagg|dildo|topless|\bmilf|suck on|swallow|genital|scrotum',re.I)
G=collections.OrderedDict()
for i,(p,t) in enumerate(X):
    h=H.get(i) 
    if h or near.search(t):
        k=(p[:4],json.dumps(h) if h else 'near:'+near.search(t).group(0).lower()); G.setdefault(k,[]).append((int(p[5:]),t))
json.dump([(k,v) for k,v in G.items()],open('vh.json','w',encoding='utf8'),ensure_ascii=False)
for n,(k,v) in enumerate(G.items()): print(n,k[0],k[1][:60],len(v),v[0][0],v[-1][0],'>',v[len(v)//2][1][:70])
