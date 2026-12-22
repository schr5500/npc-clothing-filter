from base import *
TXT,H,T=load(); O=json.load(open(D+'hits3.json',encoding='utf8')); hit={o['h']:o['hit'] for o in O}
print(len(TXT),len(H),sum(len(v)>1 for v in H.values()))
miss=[p for p in H if 0]
lst={l.split('\t')[0].strip() for q in glob.glob(D+'*.lst') for l in open(q,encoding='utf-8-sig') if l.strip()}
print('listed',len(lst),'not ocred',len(lst-set(TXT)))
print('empty text',sum(1 for t in TXT.values() if not t))
import collections
print(collections.Counter(os.path.basename(os.path.dirname(p)) if '\\' not in p else p.split('\\')[-2] for p in TXT))
for i,r in enumerate(T):
    h=r['hash']; print(i,r['pack'].split('/')[-1][:-5] if '/' in r['pack'] else r['pack'],r['index'],'w%s h%s c%s'%(r['words'],r['hint'],r['clear']),h[:6],hit.get(h),r['text'][:40] if r['text'].startswith('like') else '')
print(next(iter(TXT)))
