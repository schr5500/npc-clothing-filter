"""build_pictures2.py out.bin FIXES.csv NEW_TEXTURES.csv tags.csv... : build_pictures.py's table with an audit's fixes added.
A picture with transparency gets a see-through flat block instead of grey (format + 3)."""
import csv,sys,re
A=sys.argv; fixes=list(csv.DictReader(open(A[2],encoding='utf-8'))); new=list(csv.DictReader(open(A[3],encoding='utf-8')))
src=open(__file__.replace('build_base2','build_base'),encoding='utf-8').read()
sys.argv=[A[0],A[1],*A[4:]]
a="byhash = {"; assert src.count(a)==1
src=src.replace(a,"tex += [r for r in NEW if r['tex_hash'] not in {t['tex_hash'] for t in tex}]\n"+a)
a="print('tagged textures"; assert src.count(a)==1
src=src.replace(a,"apply(info)\n"+a).replace("v | k << 24","v | (k + 3 if h in CLEAR else k) << 24")
CLEAR=set(); NEW=new
def lv_(s): return sum(1<<int(x) for x in s.split() if x.isdigit())
def apply(info):
    n={'new':0,'changed':0}
    for r in fixes:
        h=r['texture_hash']
        if h.startswith('loading') or 'low confidence' in r['evidence'].lower(): continue
        m=re.search(r'has transparency (\d+)%',r['evidence'])
        if m and int(m.group(1))>=5 and h not in info: CLEAR.add(h)
        sh=8 if r['sex']=='women' else 16
        if h=='09ae1e01f1fb8eb5': info[h]=info[h]&~0xff0000|lv_('3 5')<<8
        elif h=='5acc5efb12e6ddef': info[h]&=~(1<<19)
        elif h=='e9e9aa8e0893412a': info[h]=info[h]&~(1<<9)|1<<8
        else:
            v=(lv_(r['levels'])<<8|lv_(r['levels'])<<16) if r['sex']=='both' else lv_(r['levels'])<<sh
            for w,b in(('hug',1),('kiss',2),('sexual',4),('hint',8)):
                if w in r['other']: v|=b
            n['changed' if h in info else 'new']+=1; info[h]=info.get(h,0)|v
    print('fixes',n,'see-through',len(CLEAR))
exec(compile(src,'build','exec'))
