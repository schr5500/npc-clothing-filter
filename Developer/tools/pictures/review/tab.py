"""pictures.bin info for a picture (by png path): union of its chunks"""
import full,struct
b=open('C:/NPC-Work/source/src/pictures.bin','rb').read(); n=struct.unpack_from('<I',b,8)[0]
K=dict(zip(struct.unpack_from('<%dQ'%n,b,24),struct.unpack_from('<%dI'%n,b,24+8*n)))
def info(png):
    import re
    d,f=re.split(r'[\\/]',png)[-2:]; t=full.T(full.pack(d)); cs,_,_=t.tex_chunks(int(f.split('_')[-2]))
    v=[K.get(c.off|(c.stored&0xffffff)<<40) for c in cs]; return v
def show(png):
    v=info(png); s=set(v)
    if s=={None}: return '-'
    return '/'.join('none' if x is None else 'cats%x w%x wom%02x men%02x f%d'%(x&15,x>>4&15,x>>8&255,x>>16&255,x>>24) for x in s)
