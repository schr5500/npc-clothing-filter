import json; from base import *
TXT,H,T=load(); G=json.load(open('fz.json',encoding='utf8'))
WANT="""fuck!;fütk;fick;fock;fuck;'uckers;s hit;sh it;l sh it;shita;shiti;t hit;is' hit;o hit;l hit;shts;whenthebasshits;$uit$;dick;diök;dicæ j;u- ick;ij c k;co cks;coc k;cocksodhady;cocks;pussycat;pus ies;pusl;cüntr;gunt;whoies;hore;höre;prickz;5hoe5;ass e;asses;sex f;sex;sexo;sexual;homosexuals;bisexuals;seval;penig;'enis;03n91s;izboob5;8008s;800b;800k;t10tt1;t10ttl;tittt;titwti%;tiities;7175;buner;erection;hook per;stripteases;porn;pornovaphv;p-o»-ru;por3;milf;l milf;jizz;sperm;sn m3n;nude;nudes;nvmes;naked;naked';nåkéb;nudity;topless;to less;escort;escorted;erotic;eroticfiction;8 4 5m;pantysniffing;ran ty;n&nal;anal;'4 nan;lube;lubed;condom;condoms;v jagua;brothel;humpingj;intercourse;inercourse;virgin;samn;oamn;day 'n;hells;eell;moron;gas moron;scum;socum;butt;butts;junke;betjunkie;junkie;jnkle;booty;aooty;cooty;'our booty;lingerie;lingerie!;xxx;x x x;n iogger;igga;nl'mger;ilck$;1-999-swinger;swinger!;slut;cum;hump;hooker;bitch;pussy;loser;hell;tito;botch;bäit ch;bloch;6-inch;clock;gellhorn 12;twat;tnats;oral;'inal;inal;stru;orgi;orgi z;ocq!;hum' u;oumplng;who really;panuy;5hoe5;bee;cont;couno;mvmp;stump""".split(';')
W=set(WANT); out={}
for o,l in G.items():
    for w,p,t in l:
        if not t and w.lower() in W: out.setdefault(p,set()).add(o+'<'+w)
print(len(out)); L=sorted(out)
json.dump([[p,sorted(out[p])] for p in L],open('cand.json','w'))
for i,p in enumerate(L): print(i,p.split('\\')[-2].replace('ttdb_',''),p[-28:-4],sorted(out[p])[:4],'|',TXT[p][:220])
