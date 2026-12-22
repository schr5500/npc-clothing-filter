from base import *; import unicodedata,collections
TXT,H,T=load(); tag={r['hash'] for r in T}
S=json.load(open(D+'hits3.json',encoding='utf8'))
MAP=str.maketrans({'0':'o','1':'i','3':'e','4':'a','5':'s','$':'s','@':'a','!':'i','|':'i','ß':'b','€':'e','ø':'o','l':'i','j':'i','v':'u','y':'i','q':'g','7':'t','8':'b','6':'b'})
def norm(s):
    s=unicodedata.normalize('NFKD',s.lower()); s=''.join(c for c in s if not unicodedata.combining(c)); return s.translate(MAP)
CORE='fuck fucks fucked fucker fuckers fucking fuckin fuk shit shits shitty shitting bullshit bitch bitches bitching bastard bastards asshole assholes dumbass badass asses dick dicks cock cocks pussy pussies cunt twat twats whore whores slut sluts prick pricks hoes motherfucker goddamn wtf stfu gtfo wanker thot skank puta puto putas pinga mierda cojones coño carajo verga culo cabron pendejo chingar jodido maricon sexy sex sexual penis vagina boob boobs tits titties titty boner erection hooker hookers stripper strippers striptease porn porno pornstar horny orgasm orgy orgies milf dilf dildo cum cumming jizz semen sperm nude nudes naked nudity topless escort escorts blowjob handjob masturbate masturbation threesome gangbang erotic fetish bondage bdsm kinky lapdance panties panty nipple nipples testicles scrotum ballsack anal anus lube condom condoms viagra swingers swinger brothel prostitute prostitution hump humping spank intercourse foreplay virgin virginity crap damn dammit hell piss pissed loser losers idiot idiots moron stupid dumb dumber scum douche douchebag butt butts butthole junkie crackhead dirtbag booty lingerie xxx nigger nigga faggot retard retarded tranny dyke spic chink genitals genital sexo desnuda desnudas tetas putita maldito marica'.split()
C={norm(w):w for w in CORE}
def ed1(a,b):
    la,lb=len(a),len(b)
    if abs(la-lb)>1: return False
    if la==lb: return sum(x!=y for x,y in zip(a,b))<=1
    if la>lb: a,b=b,a
    i=0
    while i<len(a) and a[i]==b[i]: i+=1
    return a[i:]==b[i+1:]
G=collections.defaultdict(list)
for p,t in TXT.items():
    if len(t)<2: continue
    raw=re.findall(r"[^\s.,;:?\"“”()•*/\\—–_=+\[\]{}<>~]+",t)
    tk=[(re.sub(r"[^a-z]","",norm(w)),w) for w in raw]; tk=[x for x in tk if x[0]]
    full=''.join(a for a,_ in tk)
    cand=list(tk)
    for i in range(len(tk)-1):
        if min(len(tk[i][0]),len(tk[i+1][0]))<=3: cand.append((tk[i][0]+tk[i+1][0],tk[i][1]+' '+tk[i+1][1]))
    for i in range(len(tk)-2):
        if max(len(tk[k][0]) for k in (i,i+1,i+2))<=2: cand.append((''.join(tk[k][0] for k in (i,i+1,i+2)),' '.join(tk[k][1] for k in (i,i+1,i+2))))
    seen=set()
    for n,w in cand:
        for c,o in C.items():
            if n==c or (len(c)>=4 and len(n)>=4 and ed1(n,c)) or (len(c)>=5 and c in n):
                if (o,w.lower()) in seen: continue
                seen.add((o,w.lower())); G[o].append((w,p,p[-20:-4] in tag))
json.dump(G,open('fz.json','w',encoding='utf8'),ensure_ascii=False)
for o in CORE:
    c=collections.Counter(w.lower() for w,p,t in G.get(o,[]) if not t)
    if c: print(o,'|',' ; '.join('%s%s'%(w,'' if n==1 else ' x%d'%n) for w,n in c.most_common(70)))
