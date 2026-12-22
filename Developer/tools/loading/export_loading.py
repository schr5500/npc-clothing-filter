import sys,os,csv,mmh3,json
sys.path.insert(0,'.')
from rl import entries
from txd import *
from hashes import joaat
SRC='C:/Game/data.rpf'; AT=0xb9ac000
OUT=r'C:\NPC-Work\stage2\images'
os.makedirs(OUT+r'\loading',exist_ok=True)
E,_=entries(SRC,AT)
names={mmh3.hash64(('loading_screen_%02d'%i).encode(),signed=False)[0]:'loading_screen_%02d'%i for i in range(60)}; names[mmh3.hash64(b'loading_screen_spinner',signed=False)[0]]='loading_screen_spinner'
f=open(SRC,'rb'); rows=[]
gfx={e['h64']:e for e in E if e['kind']=='file'}
for e in sorted([e for e in E if e['kind']=='res'],key=lambda e:names.get(e['h64'],'zz%x'%e['h64'])):
    dn=names.get(e['h64'])
    parts=all_streams(f,e['off'],e['stored']); T=parse_txd(parts[0]); gpu=b''.join(parts[1:])
    if not dn: dn='unk_%016x'%e['h64']; print('unnamed dict',dn,[t['name'] for t in T])
    g=gfx.get(e['h64'])
    for t in T:
        try:
            im,swz=decode(t,gpu)
            im.thumbnail((1024,1024))
            if im.mode not in('RGB','RGBA','L'): im=im.convert('RGBA')
            p=os.path.join(OUT,'loading','%s_%s.png'%(dn,t['name'].replace(dn+'_','')))
            im.save(p); err=''
        except Exception as ex: p='';swz='';err=str(ex)
        rows.append(dict(kind='loading',archive='data.rpf/#512 (nested @0xb9ac000)',dict_name=dn,dict_h64='%016x'%e['h64'],dict_entry_row=e['row'],dict_res_index=e['ei'],dict_offset=hex(e['off']),dict_stored=e['stored'],
             gfx_offset=hex(g['off']) if g else '',gfx_joaat='%08x'%g['nh'] if g and g['nh'] is not None else '',
             tex_name=t['name'],tex_hash='%08x'%t['hash'],w=t['w'],h=t['h'],format=FMT.get(t['fmt'],('dxgi%d'%t['fmt'],))[0]+'(dxgi %d)'%t['fmt'],mips=t['mips'],swizzle=swz,png=p,error=err))
with open(OUT+r'\loading\loading_screens.csv','w',newline='') as o:
    w=csv.DictWriter(o,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print(len(rows),'textures',sum(1 for r in rows if r['png']),'png', [r['error'] for r in rows if r['error']][:5])
