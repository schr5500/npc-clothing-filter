"""final tags of every picture -> final.pkl {hash: info&0xffffff}. Readings by the one rule, settled doubts, true copies equal."""
import pickle,csv,re,glob,collections
from multiprocessing import Pool
from merge1 import lv,cs,T
from assign import same
RX=[]
for l in open('../final-20261223/data_work/words/keywords_joined.tsv',encoding='utf8'):
    p=l.rstrip('\n').split('\t')
    if l[0]!='#' and len(p)>2: RX.append(({'strong':1,'slur':2,'mild':4}.get(p[1],8) if p[0]=='profanity' else 8,re.compile(p[2],re.I)))
def wb(t):
    t=re.sub(r'pi(ß|ss)(wasser|tol)\w*|shitzu|stronzo|pindayho|nads|bullschitzen|screwthegov','',t or '',flags=re.I); b=0
    for v,r in RX:
        if r.search(t): b|=v
    return b
NAME=re.compile(r"team name|Swingers team|Blake Balls|^Area 69|Aural Expert|^BJ logo|^Berth Control( pun)?$|^Berth Control and|(^|band name )Love Fist( band name( only)?)?$|^Love Fist, |^NADS|^STD [Cc]ontractors|Diddler|Wee Dobbers|arcade game named|hero named|swatch name|Penetrante|^Dirty Oar|^Pfister|^Crotch Rockets title|[Oo]vercompensates|^Outperforms|baiting your rod|by the gills|^Penetrators team|massage person|small (blurred )?joke|unreadable|Derrieair",re.I)
D3={40:('5','','hint'),50:('','',''),78:('','',''),166:('','',''),66:('3','3','hug hint'),116:('','3','hint'),117:('','',''),133:('','0 3 6','hint'),189:('','',''),204:('','','hint'),263:('1','',''),268:('7','','sexual hint'),286:('7','','sexual hint'),270:('3 6 7','','hint'),273:('7','','hint'),325:('3 6','0','hint'),332:('','3','sexual hint'),334:('5','','hint'),337:('5','','hint'),362:('3 6','','sexual hint'),272:('','3','kiss'),57:('3 6 7','3',''),75:('7','0',''),228:('7','',''),97:('1 3 6','1',''),251:('1','0','')}
def read():
    have,best,_=pickle.load(open('have.pkl','rb')); R={}
    for h,(w,m,c,wo,s,note,src) in have.items():
        if c&8 and NAME.search(note) and 'rection' not in note and (src=='r2' or 'airline' in note): c&=~8
        R[h]=[w,m,c,wb(wo),s=='1',note,{'r1':3}.get(src,2 if s=='1' else 1)]
    L=pickle.load(open('rev3_list.pkl','rb')); rd=lambda p:{int(r['n']):r for q in(0,10) for r in csv.DictReader(open(f'rev3/tags_{p}{q}.csv',encoding='utf8'))}
    A,B=rd('a'),rd('b')
    for n,h in enumerate(L):
        a,b=A[n],B[n]
        if n in D3: w,m,c=lv(D3[n][0]),lv(D3[n][1]),cs(D3[n][2])
        else:
            w,m=lv(a['w'])|lv(b['w']),lv(a['m'])|lv(b['m']); c=cs(a['cats'])|cs(b['cats'])
            if n in(261,274,277,312,318,350): m=m&~32|64
        R[h]=[w,m,c,wb(a['words'])|wb(b['words']),True,a['note'] or b['note'],2]
    for h,(d,s) in best.items():
        if d<=12 and h not in R and s in R: R[h]=R[s][:4]+[R[s][4],'copy: '+R[s][5],R[s][6]]
    return R
if __name__=='__main__':
    R=read(); F={}; keep=[]
    for h,(w,m,c,wo,s,note,q) in R.items():
        o=T[h][1]; W,M,k=o>>8&255,o>>16&255,o&15
        if q<3 or not s:                       # an unsure or single reading never takes away a strong level or an act
            if W&0xc0&~w or M&0xc0&~m or k&4&~c: keep.append((h,W&0xc0&~w,M&0xc0&~m,k&4&~c,s,note))
            if not s: w|=W&0xc8; m|=M&0xc0; c|=k&7
        F[h]=c|(wo|o>>4&15)<<4|w<<8|m<<16
    for h,(p,o) in T.items(): F.setdefault(h,o)
    # true copies: equal pixels -> the most reliable reading for all of them
    P=set(); import numpy as np
    for a,b,*_ in pickle.load(open('whole.pkl','rb')): P.add((min(a,b),max(a,b)))
    for f in ['areas.pkl',*glob.glob('b_*.pkl')]:
        for o in pickle.load(open(f,'rb')):
            if min(o[3][0],o[4][0])>.8 and o[0]!=o[1]: P.add((min(o[:2]),max(o[:2])))
    P=[p for p in P if F[p[0]]!=F[p[1]]]
    with Pool(12) as p: d=p.map(same,P,16)
    par={}
    def root(x):
        while par.get(x,x)!=x: x=par[x]
        return x
    for (a,b),v in zip(P,d):
        if v<=8: par[root(a)]=root(b)
    G=collections.defaultdict(list); [G[root(x)].append(x) for x in {y for p in P for y in p}]; ch=0; un=[]
    for g in G.values():
        if len(g)<2: continue
        q=max(R[h][6] if h in R else 0 for h in g); top=[h for h in g if (R[h][6] if h in R else 0)==q]; v=0
        for h in top: v|=F[h]
        for h in g:
            wd=F[h]&0xf0
            if F[h]!=(v|wd): ch+=1; un.append((h,'%06x'%F[h],'%06x'%(v|wd)))
            F[h]=v|wd
    left=[(p,v) for p,v in zip(P,d) if v>8 and F[p[0]]!=F[p[1]]]
    pickle.dump(F,open('final.pkl','wb')); pickle.dump((keep,left),open('left.pkl','wb'))
    C=collections.Counter(); 
    for h in F:
        o,n=T[h][1],F[h]
        if o==n: C['same']+=1; continue
        C['new row' if not o else 'emptied' if not n else 'changed']+=1
        for b in range(24):
            if (n^o)>>b&1: C[('+' if n>>b&1 else '-')+['hug','kiss','sexual','hint','w1','w2','w4','w8'][b] if b<8 else ('+' if n>>b&1 else '-')+'wm'[b>=16]+str(b%8)]+=1
    print(len(R),'read; equalised',ch,'kept/doubt',len(keep),'looks alike yet differ',len(left)); print(sorted(C.items(),key=str))
    for h in 'bdc60c14feef7808 c4527caaccde6f26 b417492aff689e6e 145b4743112fe2e3 35033519fa27d12d 2074367c92ff1bdc 6a704cfd5b3416a5 54461a4571b8d4e7 73898b0dc6990552 e674e098cc2e2b2f fbbf56c64d8aed15 618ba0e056cae856'.split(): print(h,'%06x > %06x'%(T[h][1],F[h]),R[h][5][:60] if h in R else 'not read')
