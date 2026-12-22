import glob,re,subprocess,collections,pickle,struct
path={x[0][-20:-4]:x[0] for x in pickle.load(open('prof.pkl','rb'))}; X=[]; n=0
for f in glob.glob('part_E_*.tsv'):
    for l in open(f,encoding='utf-8-sig'):
        a=l.rstrip('\r\n').split('\t'); n+=1
        if len(a)==3 and len(a[2])>2 and a[1]!='E': X.append((a[0],a[1],a[2]))
print(n,'readings with text',len(X)); inp=''.join('%d\t%s\n'%(i,x[2]) for i,x in enumerate(X)).encode('utf8'); H=collections.defaultdict(set)
for b in (1,2,4,8):
    for l in subprocess.run(['../data_work/cens/new.exe',str(b)],input=inp,capture_output=True).stdout.decode('utf8','replace').split('\n'):
        if '\t' not in l: continue
        i,t=l.split('\t',1); i=int(i)
        for w,v in zip(X[i][2].split(),t.split()):
            if w!=v and not re.match(r'^\W*(ho|hos|hoe|tit|anal|coon|ass)\W*$',w,re.I): H[i].add((b,w))
near=re.compile(r"fuc[kx]|fuk|sh[i1l]t\b|b[i1l]tch|assh[o0]|\bdick|cock\b|puss[yi]|boob|\btits|slut|whore|cunt|horny|mierda|\bputa\b|p[o0]rn|\bsex|nude|naked|xxx|strip ?club|hooker|orgas|vagin|penis|erecti|dildo|masturb|f\*|sh\*|\bass\b|bitch|lapdance|escort",re.I)
for i,x in enumerate(X):
    for m in near.finditer(x[2]): H[i].add((0,m[0]))
P=collections.defaultdict(list)
for i in H: P[X[i][0]].append(i)
print(len(P))
for h in sorted(P,key=lambda h:path[h]):
    i=max(P[h],key=lambda i:len(H[i])); w=sorted(H[i])[0][1]; t=X[i][2]; k=t.find(w); print(re.split(r'[\\/]',path[h])[-1][:-21].replace('_ttdb',''),h[:6],'@'+X[i][1],'+'.join(sorted({a for _,a in H[i]}))[:50],'|',t[max(0,k-40):k+50])
