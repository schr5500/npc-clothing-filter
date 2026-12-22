"""The game's own tags of every garment, by joaat of likely words -> tags.pkl"""
import struct,collections,pickle,re,json,sqlite3
S=r"C:\NPC-Work"
D=r"C:\NPC-Work\source\src"
CAT=["-","swim","underwear","lingerie","sleep","sport","casual","smart","formal","work","outer","costume"]
g=open(D+r'\garments.bin','rb').read();G={struct.unpack_from('<I',g,o)[0]:g[o:o+32] for o in range(0,len(g),32)}
M_,_=pickle.load(open(S+r'\link2\final2.pkl','rb'));al=pickle.load(open(S+r'\meshlink\all-items-link.pkl','rb'))
_,mem=pickle.load(open(S+r'\suits\db.pkl','rb'))
strip=lambda f:re.sub(r'^(player_story000_0\d_|cs_[a-z_]+?_(?=[a-z]+_[fmcik][a-z]\d))','',f)
def file(i):
 if i in M_ and M_[i][0]:return strip(M_[i][0][0])
 a=al.get(i);return strip(a[1][0]) if a and a[1] else ''
tag={int(k):v for k,v in json.load(open(r'C:\NPC-Work\Research164\tag_names.json')).items()}
nm=lambda h:tag.get(h) or tag.get(h-2**32 if h>=2**31 else h+2**32) or '%08x'%(h&0xffffffff)
def joaat(s,h=0):
 for c in s.encode():h=(h+c)&0xffffffff;h=(h+(h<<10))&0xffffffff;h^=h>>6
 h=(h+(h<<3))&0xffffffff;h^=h>>11;return (h+(h<<15))&0xffffffff
W=set(v.lower() for v in tag.values())
for i in list(G):W|=set(re.split(r'[^a-z]+',file(i).lower()))
N=pickle.load(open(S+r'\link2\names.pkl','rb'));W|={str(v).lower() for v in (N.values() if isinstance(N,dict) else [])}
extra='''beach party club nightlife night nightclub day daytime evening formal semi_formal smart smart_casual business office work workwear uniform street streetwear urban casual sport sports sporty active activewear athletic gym fitness yoga running swim swimwear swimming pool poolside boat marina sleep sleepwear loungewear lounge pajama pyjama nightwear underwear lingerie intimate glam glamour luxury rich poor wealthy lowlife hipster hip_hop hiphop punk goth emo rocker biker metal skater surfer surf hippie boho bohemian country cowboy western redneck rural trailer tourist vacation resort holiday tropical summer winter spring autumn fall cold warm hot rain medical police military tactical security construction hospital chef waiter kitchen service maid cleaner prison inmate homeless vagrant church wedding funeral gala dance dancer stripper strip rave festival concert vintage retro old elderly young teen adult fashion trendy basic classic preppy golf tennis basketball baseball football soccer hockey cycling cyclist fishing hunting camping hiking outdoors outdoor utility designer cheap expensive male female unisex top bottom dress onepiece one_piece accessory footwear shoes headwear eyewear jewellery jewelry bag gloves outerwear light_layer heavy heavy_layer layer inner outer mid base full short long mini midi maxi knee ankle tight loose baggy slim regular oversized fitted cropped exposed_midriff exposed_legs exposed_chest exposed_back exposed_shoulders exposed_feet exposed_arms cleavage backless strapless sleeveless short_sleeve long_sleeve plain solid pattern patterned floral striped plaid checked animal leopard camo camouflage graphic logo branded text cotton denim leather lace silk satin linen wool knit mesh sheer latex vinyl spandex lycra nylon polyester velvet fur suede canvas jersey fleece sequin metallic reflective formalwear eveningwear clubwear partywear beachwear nightclub_wear going_out date date_night cocktail casualwear daywear gymwear leisure leisurewear costume novelty halloween cosplay fancy_dress religious cultural criminal gang gangster thug dealer hustler pimp hooker prostitute model influencer celebrity musician artist student nerd geek teacher lawyer doctor nurse paramedic fire firefighter pilot sailor captain mechanic plumber electrician farmer ranch rancher janitor delivery courier driver taxi valet bellhop hotel casino bartender server cashier shop retail salon barber tattoo'''.split()
W|=set(extra)|{a+'_'+b for a in extra for b in extra}|{a+b for a in extra for b in extra}
pre=['','style_','context_','occasion_','wear_','clothing_','activity_','setting_','theme_','is_','ped_','outfit_','type_','fabric_','length_','fit_','neckline_','sleeve_','colour_','color_']
H={joaat(p+w):p+w for p in pre for w in W if w}
d=sqlite3.connect('file:C:/NPC-Work/Research164/garments.sqlite?mode=ro',uri=True)
var=collections.defaultdict(set)
for i,v in d.execute('select distinct item,variant from item'):var[v].add(i)
use=collections.defaultdict(set);at=collections.defaultdict(set)
for v,a,x in d.execute('select variant,attr,value from tag'):
 a&=0xffffffff;x&=0xffffffff
 use[a,x]|=var[v];at[a]|=var[v]
nn=lambda h:(nm(h) if not re.fullmatch('[0-9a-f]{8}',nm(h)) else None) or H.get(h) or '?%08x'%h
pickle.dump({k:v for k,v in use.items()},open('ctx/tags.pkl','wb'))
for a in sorted(at,key=lambda a:-len(at[a])):
 vs=sorted(((len(s),x) for (b,x),s in use.items() if b==a),reverse=True)
 print(nn(a),len(at[a]),len(vs))
 if len(vs)<400 or 1:
  for n,x in vs[:45]:
   s=use[a,x];f=collections.Counter(file(i).split('_')[0] for i in s).most_common(4)
   if nn(x)[0]!='?' :print('    ',nn(x),n)
   elif n>=12:print('    ',nn(x),n,f)
