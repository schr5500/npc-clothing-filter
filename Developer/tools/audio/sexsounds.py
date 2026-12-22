import json,re,collections,sys,csv
sys.path.insert(0, r'C:\NPC-Work\stage2\audio')
import spans as SP
VOC=re.compile(r"^(?:\W*(?:a+h+|o+h+|u+h+|m+h*m*|hm+|mm+|uh-huh|ooh+|ah+|yes+|oh god|oh my god|uhh+|ahh+|ha+|baby|right there|don't stop|harder|fuck|god|yeah|oh yeah|yes)\W*)+$",re.I)
idof={}
for r in csv.DictReader(open('scan_streams.csv')):
    idof[(r['awc_off'],r['idx'])]=r['id']
clips=[]  # bank, id, text, bits
for l in open('asr/out_ambient_0.jsonl',encoding='utf-8'):
    r=json.loads(l); _,off,idx=r['k'].split(':'); t=r['t'].strip()
    bits=0
    for x in SP.TOK.findall(t.lower()): bits|=SP.bits_of(x)
    clips.append((off,idof.get((off,idx)),t,bits))
bank_sex=collections.Counter(c[0] for c in clips if c[3]&8)
sexbanks={b for b,n in bank_sex.items() if n>=5}
print('banks',len({c[0] for c in clips}),'sexual banks (>=5 sexual-talk clips)',len(sexbanks))
byid=collections.defaultdict(list)
for c in clips: byid[c[1]].append(c)
rows=[]
for i,cs in byid.items():
    banks={c[0] for c in cs}; sb=banks&sexbanks
    voc=sum(1 for c in cs if not c[2] or VOC.match(c[2]))
    sx=sum(1 for c in cs if c[3]&8)
    rows.append((i,len(cs),len(banks),len(sb),voc/len(cs),sx/len(cs),[c[2][:40] for c in cs[:6]]))
json.dump(rows,open('id_stats.json','w'))
cand=[r for r in rows if r[3]>=1 and r[3]/r[2]>=0.8 and r[4]>=0.6]
print('candidate ids (>=80% of its voices are sexual, >=60% non-verbal):',len(cand))
for r in sorted(cand,key=lambda r:-r[1])[:60]:
    print(r[0],'clips',r[1],'voices',r[2],'sexvoices',r[3],'nonverbal %.2f'%r[4],'sextalk %.2f'%r[5],[x.encode('ascii','replace').decode() for x in r[6]])
