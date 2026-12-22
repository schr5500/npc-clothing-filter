"""Replay of the game's way pass 0x2790C00 on recorded people: does the rule give the same worn way for every piece?"""
import pickle,struct,re,collections,sys
SC='C:/NPC-Work/dress/'; P,FULL,SETS,TRAIT,order,keys=pickle.load(open(SC+'packs.pkl','rb')); PT,ST=pickle.load(open(SC+'ptraits.pkl','rb'))
MAP=pickle.load(open(SC+'maps.pkl','rb'))
RANK={h:i for i,h in enumerate(order)}
def chain(i):
    for _ in range(8):
        yield i
        i=P[i][0] if i in P else 0
        if not i: return
def way(i,w):
    for x in chain(i):
        for n,r,t in FULL.get(x,()):
            if n==w: yield r,t
def layer(i,w):
    for r,t in way(i,w):
        v=struct.unpack_from('<I',r,0x40)[0]
        if v: return RANK.get(v,0)
    return 0
def tokens(i,w):
    for r,t in way(i,w):
        if t: return t
    return []
def owns(i,w): return any(True for _ in way(i,w))
def tr(i,w,t):
    for x in chain(i):
        for n,m in MAP.get(x,()):
            if n==w: return m.get(t,t)
    return t
def run(rows,desc):
    o=sorted(range(len(rows)),key=lambda k:layer(*rows[k])*(-1 if desc else 1)); T=[]
    for k in o:
        for t in tokens(*rows[k]):
            if t not in T: T.append(t)
    out=[w for _,w in rows]
    for k in range(len(rows)):
        for t in T:
            t=tr(*rows[k],t)
            if owns(rows[k][0],t): out[k]=t; break
    return out
seen={}
for l in open('C:/NPC-Work/Stress/events7.log',errors='replace'):
    if ' person ' not in l or ' | rows ' not in l or ' | ways ' not in l: continue
    r=[tuple(int(y,16) for y in x.split(':')[:3]) for x in l.split(' | rows ')[1].split(' | ')[0].split()[1:]]
    if r: seen[tuple(r)]=l.split()[2]
for d in(0,1):
    c=collections.Counter(); bad=[]
    for r in seen:
        q=run([(a,b) for a,b,_ in r],d); ok=q==[x[2] for x in r]; c['people ok' if ok else 'people wrong']+=1
        for (a,b,w),x in zip(r,q): c['pieces changed by the game']+=b!=w; c['predicted right' if x==w else 'predicted wrong']+=1; bad+=[] if x==w else [('%08x'%a,'%08x'%b,'game %08x'%w,'rule %08x'%x)]
    print('order','high first' if d else 'low first',dict(c)); print(collections.Counter(bad).most_common(8))
