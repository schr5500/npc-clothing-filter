import csv,re
T=list(csv.DictReader(open('../ocr/tags_all.csv',encoding='utf8'))); out=[]
def put(h,add,take,why): out.append((h,add,take,why))
SAFE={'ui_ttdb_ui_%05d'%i for i in (65,4131,5285,7747)}
for r in csv.DictReader(open('../rev_pictures/missed_words.csv',encoding='utf8')):
    if r['picture'] in SAFE: continue
    w=r['words_bits_to_add(h=hint)']; put(r['hash'],16 if w=='h' else int(w)|(16 if int(w)&8 else 0),0,'missed')
for i in (324,385,159,408,59): r=T[i]; put(r['hash'],0,int(r['words'])|int(r['hint'])<<4,'false')
put(T[79]['hash'],16,15,'hint only'); put(T[68]['hash'],1,15,'WTF')
for i in (18,67,119,160,180,189,235,286,19,262,294,398,42,86,162,386,292,313): put(T[i]['hash'],1,0,'strong')
put(T[105]['hash'],9,0,'porn')
for i in (135,145,396,277,351,264): put(T[i]['hash'],8,0,'sexual')
for i in (245,266,407): put(T[i]['hash'],16,0,'hint')
for h in '1a57aed686fcd719 e180064b1a6f74a9 19202e863c414ac8 7ac46372a890f065 98033983431b4c25 5be59e69e7baf207 4a2e8680453a0138 7020a89333ffc2b5 079edbdc4f22ae19 48aef8add196851d 85aed8d18cbd3caf d13a7f213ebb1c72'.split(): put(h,24,0,'horoscope')
import pickle; path={x[0][-20:-4]:x[0] for x in pickle.load(open('../rev_pictures/prof.pkl','rb'))}
by={re.sub(r'_[0-9a-f]{16}\.png$','',p.replace('\\','/').split('/')[-1]):h for h,p in path.items()}
tw={('props_ttdb_props_3_3',7283):1,('maps_ttdb_maps_2_7',7838):None,('maps_ttdb_maps_2_7',10074):None,('maps_ttdb_maps_4_7',13040):None,('maps_ttdb_maps_6_7',15654):211,('interiors_ttdb_interiors_2_3',1926):101,('interiors_ttdb_interiors_2_3',5072):101,('maps_ttdb_maps_5_7',8140):103}
for (d,i),t in tw.items():
    h=by.get('%s_%05d'%(d,i)); r=T[72 if t is None else 197 if t==1 else t]; print(d,i,h,r['words'],r['hint'],r['text'][:40])
    if h: put(h,int(r['words'])|int(r['hint'])<<4,0,'twin')
for a,bits in (('bc3a79',24),('f6ca6d',1),('2af97c',1),('8269bd',25),('69cc82',17)): put(next(h for h in path if h.startswith(a)),bits,0,'full size')
for h in {x[0] for x in out}: assert h in path,h
W=csv.writer(open('rows.csv','w',newline='',encoding='utf8')); W.writerow(('hash','add','take','why')); W.writerows(out); print(len(out))
