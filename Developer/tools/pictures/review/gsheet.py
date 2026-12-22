import pickle,sys,glob,re,collections
from PIL import Image,ImageDraw
R=pickle.load(open('gl.pkl','rb')); path={x[0][-20:-4]:x[0] for x in pickle.load(open('prof.pkl','rb'))}
T=collections.Counter()
word=re.compile(r'[A-Za-z]{3,}')
for f in glob.glob('part_?_*.tsv'):
    for l in open(f,encoding='utf-8-sig'):
        a=l.rstrip('\r\n').split('\t')
        if len(a)==3: T[a[0]]=max(T[a[0]],len(word.findall(a[2])))
seen={}; U=[]
for r in sorted(R,key=lambda r:path[r[0]]):
    if r[7] in seen: seen[r[7]].append(r[0]); continue
    seen[r[7]]=[r[0]]; U.append(r)
def like(r): h,s,flat,hard,col,sd,t,d=r; return (T[h]>=2) or (hard>.03 and (flat>.35 or col>45))
V=[r for r in U if like(r)]
print(len(R),'unique',len(U),'text>=2',sum(T[r[0]]>=2 for r in U),'chosen',len(V)); print(collections.Counter(path[r[0]].split('\\')[-2].split('_ttdb')[0] for r in V))
if len(sys.argv)>1:
    C,K=16,10
    pickle.dump([(r[0],0,seen[r[7]]) for r in V],open('ns_g.pkl','wb'))
    for s in range(0,len(V),C*K):
        o=Image.new('RGB',(C*154,K*144)); d=ImageDraw.Draw(o)
        for i,r in enumerate(V[s:s+C*K]): x,y=i%C*154,i//C*144; o.paste(r[6],(x,y+11)); d.text((x+1,y),str(s+i),fill=(255,255,0))
        o.save(f'ns_g_{s//(C*K)}.jpg',quality=84)
    print('sheets',-(-len(V)//(C*K)))
