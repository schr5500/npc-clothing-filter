"""fast.py OUT PAD WORDS_RS [new] : spans.py's own rules, phrases looked up by their first word, transcripts split over processes.
PAD = 0.10 (the shipped table). Add 'new' as the last word for the 2026-12-21 rules.
Writes OUT.csv (spans) and OUT.need.jsonl = asr/flagged_words.jsonl for align_flagged.py."""
import os,sys,json,re,glob,collections
from multiprocessing import Pool
OUT,PAD,WR=sys.argv[1],sys.argv[2],sys.argv[3]
os.environ['WORDS_RS']=WR; N=8
def load():
    import spans as SP
    SP.PAD=float(PAD); SP.PI=collections.defaultdict(list); SP.KI=collections.defaultdict(list)
    for p,b in SP.PHR: SP.PI[p[0].lstrip('+')].append((tuple(x.lstrip('+') for x in p),[not x.startswith('+') for x in p],b))
    for p in getattr(SP,"KEEP",[]): SP.KI[p[0].lstrip('+')].append((tuple(x.lstrip('+') for x in p),[not x.startswith('+') for x in p]))
    return SP
def hits(SP,ws):
    toks=[SP.toks_of(w[2]) for w in ws]; hit=[0]*len(ws)
    for i,tl in enumerate(toks):
        for t in tl: hit[i]|=SP.bits_of(t)
    if NEW:
        for i in range(1,len(ws)):
            j=i
            while j<len(ws) and ws[j][2].startswith('-') and not ws[i-1][2].startswith('-'): j+=1
            t=SP.toks_of(''.join(w[2] for w in ws[i-1:j])) if j>i else []
            if t and t[-1] in SP.WORDS:
                for x in range(i-1,j): hit[x]|=SP.WORDS[t[-1]]
    flat=[(i,t) for i,tl in enumerate(toks) for t in tl]; tk=tuple(t for _,t in flat)
    for k,t in enumerate(tk):
        for p,on,b in SP.PI.get(t,()):
            if tk[k:k+len(p)]==p:
                for (i,_),o in zip(flat[k:k+len(p)],on):
                    if o: hit[i]|=b
    for k,t in enumerate(tk):
        for p,on in SP.KI.get(t,()):
            if tk[k:k+len(p)]==p:
                for (i,_),o in zip(flat[k:k+len(p)],on):
                    if o: hit[i]=0
    return hit
NEW=len(sys.argv)>4
def part(a):
    fn,lo,hi=a; SP=load(); al=SP.load_align(); out=[]; need=[]; f=open(fn,'rb'); f.seek(lo)
    if lo: f.readline()
    n=0
    while f.tell()<=hi:
        l=f.readline()
        if not l: break
        try: r=json.loads(l)
        except Exception: continue
        ws=r['w']; hit=hits(SP,ws); n+=1
        if not any(hit): continue
        d=al.get(r['k'],{}); idx=[i for i,h in enumerate(hit) if h]
        if not set(idx)<=set(d): need.append(json.dumps({'k':r['k'],'w':ws,'i':idx},ensure_ascii=False))
        for i in idx:
            a,e=SP.bounds(ws,hit,i,d); first,last=max(0,int(a*50)),max(0,-int(-e*50)-1)
            out.append('%s,%d,%d,%d'%(r['k'],first,max(first,last),hit[i]))
    return n,out,need
if __name__=='__main__':
    jobs=[]
    for fn in sorted(glob.glob('asr/out_*.jsonl')):
        z=os.path.getsize(fn); k=max(1,z//9_000_000)
        jobs+=[(fn,z*i//k,z*(i+1)//k) for i in range(k)]
    with Pool(int(os.environ.get('P','6'))) as p: R=p.map(part,jobs,chunksize=1)
    open(OUT+'.csv','w').write(''.join(x+'\n' for r in R for x in r[1])); open(OUT+'.need.jsonl','w',encoding='utf8').write(''.join(x+'\n' for r in R for x in r[2]))
    print(OUT,'clips',sum(r[0] for r in R),'spans',sum(len(r[1]) for r in R),'clips with untimed words',sum(len(r[2]) for r in R))
