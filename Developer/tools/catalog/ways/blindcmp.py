exec(open('inv.py').read().split("print('garments'")[0])
import json,csv,glob; from ana import u32
CN=['-','beach','street','party','formal','work','sport','sleep','underwear','costume']
KN={0:'-',1:'briefs',2:'swim shorts',3:'sport shorts',4:'casual shorts',5:'short skirt',6:'pencil skirt',7:'loose skirt',8:'jeans',9:'casual trousers',10:'dress trousers',11:'track trousers',12:'leggings',13:'work trousers',14:'pyjama trousers',20:'bra',21:'sports bra',22:'crop top',23:'tank top',24:'sport tank',25:'t-shirt',26:'sport t-shirt',27:'polo',28:'casual shirt',29:'dress shirt',30:'blouse',31:'sweatshirt',32:'work shirt',33:'bodice',34:'pyjama top',40:'short dress',41:'day dress',42:'evening dress',43:'jumpsuit',44:'nightdress',45:'uniform dress',46:'swimsuit',47:'lingerie body',48:'overalls',49:'sport suit',50:'towel',51:'costume',60:'jacket',61:'vest'}
AT='C:/NPC-Work/Stress/atlas/'; J={(j['pic'],j['pos']):j for j in map(json.loads,open(AT+'atlas.jsonl'))}
NM=['elbows','shoulders','cleavage','breasts','stomach','thighs','knees']; RI=[1,2,3,4,5,9,10]
def pcts(ids,s):
    t=[i for i in ids if i in G and G[i][4]!=0xffff]; o=[]
    for k in range(11):
        nb=R[s,k][3]-((lambda c:(c&R[s,k][2]).bit_count())(__import__('functools').reduce(lambda x,y:x|y,[MK[G[i][4]] for i in t if MS[G[i][4]]==s],0)))
        o.append(round(100*nb/R[s,k][3]))
    return o
import os
SRCW='ways/' ; wb=open(SRCW+'ways.bin','rb').read(); WY={struct.unpack_from('<II',wb,o):wb[o:o+28] for o in range(4,len(wb),28)}
g2=open(SRCW+'garments.bin','rb').read(); G2={u32(g2,o):g2[o:o+32] for o in range(0,len(g2),32)}; m2=open(SRCW+'masks.bin','rb').read(); MK2=[int.from_bytes(m2[12+i*488:12+i*488+484],'little') for i in range(u32(m2,0))]; MS2=[m2[8+i*488] for i in range(u32(m2,0))]
NMS={k:sorted(v,key=len)[0] for k,v in pickle.load(open('names.pkl','rb')).items()}
bys=collections.defaultdict(list)
for k_,v_ in mem.items(): bys[frozenset(x[0] for x in v_ if x[0] in row)].append(v_)
def look(ids):
    vs=bys.get(frozenset(ids),[]); w={tuple(sorted((x[0],x[1]) for x in v if x[0] in row)) for v in vs}
    return [list(q) for q in w]
def pcts2(prs,s):
    c=0
    for i,w in prs:
        q=struct.unpack_from('<H',WY[i,w],8)[0] if (i,w) in WY else struct.unpack_from('<H',G2[i],8)[0]
        if q!=0xffff and MS2[q]==s and G2[i][6]&1: c|=MK2[q]
    return [round(100*(R[s,k][3]-(c&R[s,k][2]).bit_count())/R[s,k][3]) for k in range(11)]
bad=collections.Counter(); n_=collections.Counter(); rows_=[]; unk=collections.Counter()
for fn in sorted(glob.glob(AT+'blind-*.tsv')):
    for r in csv.DictReader(open(fn,encoding='utf-8-sig'),delimiter='\t'):
        r={k.strip():(v or '').strip() for k,v in r.items() if k}; k=(int(re.sub(r'\D','',r['pic'])),int(r['place'])); j=J.get(k)
        if not j or not j['found']: rows_.append((k,'NOBODY EXPECTED',r['top'],r['bottom'])); continue
        s=j['want'][0]; ids=[int(x,16) for x in j['worn']]
        if str(s)!=r[[c for c in r if c.startswith('sex')][0]]: rows_.append((k,'SEX',s,r['top'],r['bottom']))
        lk=look(ids); P_=pcts2(lk[0],s) if lk else pcts2([(i,0x44e21c90) for i in ids],s); unk[len(lk)]+=1; t=[]
        for a,q in zip(NM,RI):
            v=r[a]
            if v not in '012' or v=='': continue
            n_[a]+=1; p=P_[q]; lim=R[s,q][0]
            if v=='2' and p<lim*.6: t.append('%s seen, table %d%%'%(a,p))
            elif v=='0' and p>=lim*1.3: t.append('%s covered, table %d%%'%(a,p))
        if t: bad.update(x.split(',')[0] for x in t); rows_.append((k,s,'; '.join(t),'| sees:',r['top'],'/',r['bottom'],'/',r['full'],'| table:',[(fam(i)[:30],NMS.get(w,'%08x'%w)) for i,w in (lk[0] if lk else [])]))
        c=set(r['settings'].replace(' ','').split('/')); m=0
        its=[i for i in ids if row[i][5] not in(0,18) and row[i][7]]
        main=collections.Counter(CN[row[i][7]] for i in its)
        if its and not any(CN[q] in c for i in its for q in range(1,10) if (row[i][28]|row[i][29]<<8)>>q&1): rows_.append((k,'SETTING sees',r['settings'],'table',dict(main),r['top'],r['bottom']))
for x in rows_: print(*x)
print(dict(n_)); print(bad)

print('outfits found for a person',dict(unk))
