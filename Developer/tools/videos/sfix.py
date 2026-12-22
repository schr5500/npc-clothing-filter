"""sfix.py IN(scene_spans_v1.csv) FIXES.csv OUT : adds the audit's cutscene moments (seconds x 50 packets, 1.5 s kept after the end) and makes the spans of a scene disjoint, each with everything that shows in it"""
import csv,sys,collections
T=collections.defaultdict(lambda:collections.defaultdict(int)); base=collections.defaultdict(list)
for l in open(sys.argv[1]):
    k,a,b,c,w,m=l.strip().split(','); base[k].append((int(a),int(b),int(c),int(w),int(m)))
add=collections.defaultdict(list); off=set()
for r in csv.DictReader(open(sys.argv[2],encoding='utf8')):
    if not r['video'].startswith('scene:') or r['confidence']=='low': continue
    k='C:'+r['video'].split(':')[1]+':0'; f=lambda s:float(s.split()[0]) if s.strip() else None; a,b=f(r['first']),f(r['last'])
    if r['action']=='remove': off.add((k,round(a*50)))
    if r['action']!='add': continue
    c=w=m=0
    for x in r['level_or_act'].split('|'):
        if x.isdigit():
            if 'W' in r['sex']: w|=1<<int(x)
            if 'M' in r['sex']: m|=1<<int(x)
        else: c|={'hug':1,'kiss':2,'sexual':4}[x]
    add[k].append((round(a*50),round(b*50)+75,c,w,m))
o=open(sys.argv[3],'w',newline='\n'); n=0
for k in sorted(set(base)|set(add)):
    s=[x for x in base[k] if (k,x[0]) not in off]+add[k]
    for x in base[k]:
        if (k,x[0]) in off: print('taken out',k,x)
    if k not in add: seg=s
    else:
        e=sorted({p for x in s for p in(x[0],x[1]+1)}); seg=[]
        for a,b in zip(e,e[1:]):
            v=[0,0,0]
            for x in s:
                if x[0]<=a and b-1<=x[1]: v=[p|q for p,q in zip(v,x[2:])]
            if any(v):
                if seg and seg[-1][1]==a-1 and seg[-1][2:]==tuple(v): seg[-1]=(seg[-1][0],b-1,*v)
                else: seg.append((a,b-1,*v))
        print(k,base[k],'->',seg)
    for x in seg: o.write(','.join(map(str,(k,*x)))+'\n'); n+=1
print('spans',n)
