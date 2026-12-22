import csv,collections
D='C:/NPC-Work/tags/fix/'; CC=collections.Counter
Gf='''role|place on the body|slot of the project catalogue / region trait|high|never offered
can_be_given|on the mod's shelf, measured for this body, not see-through, not estimated, adult|donors.bin, garments.bin, child.bin|high|0 = never offered
level_upper|most revealing filter level it shows alone, 0 covered .. 4 bra or bare chest|measured 3D coverage, as worn in the way the shelf gives it|high (ready lists are judged again on the whole outfit)|unknown = blocks, never offered
level_lower|as above, 0 long .. 3 underwear|measured 3D coverage|high|unknown = blocks, never offered
exposure|percent bare for the 11 body regions|measured 3D coverage|high|never offered
designer_coverage|the designers' covered_* and exposed_* labels|pedappearance trait|proven names|cross-check only, never decides exposure
type|garment type (178 values)|model file name, else style trait|high|step cost as another kind
kind|the 50 kinds of the mod|contexts-v1.csv|high|step cost 2
fit|regular, slim, loose, compression, dishevelled, flared|model file name, else type majority|high from file|no bonus
waist|high, mid, low (lowers)|model file name or trait|high|no rule applied
length|full, long, mid, high, cropped, brief, bra|file name, trait, type, geometry|good (96% file against trait)|exposure decides instead
sleeve|none, short, mid, rolled, long|type, file, cut trait|good (90%)|exposure decides instead
neckline|24 values|garment type|good|not used for choosing
colour|20 colour names|designers' trait, else swatch or palette (92% held out)|colour_conf column|cost 0.5, as another colour
colour_family|neutral dark, neutral light, warm, cool|rule from colour|rule|as another family
hex|main colour|swatch library or palette|good|not used
tone|dark, light, vivid|trait, else computed (91%)|good|counts as not vivid
pattern|plain, striped, patterned, branded, graphic, print|trait, print id, same swatch|weak when pattern_known = 0|read as plain, cost 0.25 only
fabric|83 names|trait, else weave and model (84% held out)|fabric_conf column; use from 0.8|no bonus
warmth|0-4|rule from fabric, layer and sleeve|weak rule|1.5, cost 0
season|hot .. cold|same rule|weak rule|not used
setting|main setting: beach, street, sport, party, formal, work, sleep, underwear, costume|contexts-v1.csv|good|cost 1.5
settings|every setting it suits|contexts-v1.csv|good|cost 1.5
occasion|casual, swim, sport, smart, business, uniform, party, evening, ...|rule from type and fabric|good for swim, business; weak for sport|no guard applied
formality|0-5|rule from type|rule|2
world|ordinary, swim, underwear, sleep, costume, diving, uniform:<whose>|type, setting and wearers|good; uniform:unknown is offered to staff only, last|unknown is never offered outside
designer_class|low, high|lowend_item / high_end_item labels|proven names|unknown = no statement, not middle
means|low, middle, high|average of who wears it, model wearers, designer class|means_conf column|unknown = allowed for the middle, refused for the poor
poor_ok|worn_by_poor, fits (worn look), plain_low (last resort), no|wearers, condition, class|worn_by_poor proven; the rest rules|no
condition|ordinary, neat, unkempt, worn, ripped, distressed|file name, trait, fabric|"ordinary" mostly means no marker|not "clean": no statement
oddness|sexy_item, weird_item, armour, life vest, camouflage, active_wear|pedappearance|proven names|none
wearers|people groups that wear it, by number of characters|outfit to model join|high|no evidence, the garment type speaks
places|places of its wearers|names and tags of the models|good|not used against it
occasions_worn|occasions of its wearers|names and tags|good|not used against it
ages|ages of its wearers|age trait|high|not used against it
times|day or night wearers|names and tags|good|not used
jobs|jobs of its wearers|model names, tags|good|uniform then goes by group
worn_models|how many characters wear it|join|proven|0 = never offered first'''
Of='''person|who it is (45 values)|model name, population tag, label|person_src: M name, T tag, L label|no person guard, only world, class and occasion
person_group|the same in 34 groups|rule from person|as person|as person
job|job of staff|model name or tag|good|uniform by group only
place|where the wearer belongs (54 values)|model name, tag, label, or beach garments|place_src|not "any": no bonus, no swimwear away from water
occasion|what it is for|name, tag, label, else the clothes (G)|occasion_src|setting of the clothes
means|destitute, low, middle, high|name or tag, else inferred from the clothes|means_conf: 0.95 name, 0.85 tag, 0.33-0.75 inferred (74% balanced on held-out wardrobes)|guards act only from 0.75
poor|1 = homeless, addict, unstable street person|person and means|high (name or tag)|0
age|young, mature, old|age trait of the outfit or head|high|no age guard
condition|clean .. dirty and worn|wear values, filth layer, worn-look garments|good, exact meaning of the two values open|no condition step
season|hot, cool, rain|garments only|weak|not used, except heavy layers in the heat
time|day, night|name, tag, garments|good where known|not used
world|the world the substitute must stay in|garments, person, job|rule|ordinary
formality|average of the visible clothes|garment table|rule|2
colours|colours of the visible clothes|garment table|high|no colour step
vivid|number of loud garments|garment tone|good|0
warmth|average|garment table|weak|no step
structure|top+bottom, full, layer ...|garment roles|high|-
kinds|kinds of the visible clothes|garment table|high|-
level_upper|0-4 as worn, after conflict check and way pass|measured|proven against the mod (290,756 of 290,756 blocked cases)|treated as blocked
level_lower|0-3 as worn|measured|as above|treated as blocked
settings_blocked|how many of the 20 filter settings block it|allmasks.py|as above|-
known_story_fields|how many of 10 story fields are known|count|-|-'''
out=[]
for n,f,t in(('garment','garments.csv',Gf),('outfit','outfits.csv',Of)):
    R=list(csv.DictReader(open(D+f,encoding='utf-8')))
    if n=='garment': A=[r for r in R if r['is_body_garment']=='1' and r['child']!='1' and r['worn_models']!='0']; S=[r for r in A if r['can_be_given']=='1']
    else: A=R; S=[r for r in R if r['street_crowd']=='1']
    for l in t.split('\n'):
        a=l.split('|'); k=a[0]; v=CC(r[k] for r in A); app=A
        if k=='level_upper' and n=='garment': app=[r for r in A if r['role'] in('top','bra','dress or full','swimsuit','base top')]
        if k=='level_lower' and n=='garment': app=[r for r in A if r['role'] in('bottom','briefs','dress or full','swimsuit','base bottom')]
        if k=='waist': app=[r for r in A if r['role']=='bottom']
        cov=lambda X:round(100*sum(r[k]!='' for r in X)/max(1,len(X)),1)
        out.append(dict(table=n,field=k,meaning=a[1],source=a[2],confidence=a[3],unknown_is=a[4],coverage=cov(app),coverage_used=cov([r for r in S if r in app] if len(app)<len(A) and False else S if len(app)==len(A) else app),values=len(v),examples=', '.join(x for x,_ in v.most_common(9) if x)[:160]))
w=csv.DictWriter(open(D+'fields.csv','w',newline='',encoding='utf-8'),list(out[0])); w.writeheader(); w.writerows(out)
for r in out: print(r['table'],r['field'],r['coverage'],r['coverage_used'],r['values'])
