import sys,struct,re
d=sys.argv[1];s=open(d+'/settings.rs',encoding='utf-8').read();m=re.search(r'BASE_RULES: usize = (\w+)',s);BR=int(m[1].replace('_',''),0)
e=open(d+'/exposure.bin','rb').read();E={struct.unpack_from('<I',e,o)[0]:struct.unpack_from('<I',e,o+4)[0] for o in range(0,len(e),8)}
c=bytearray(open(sys.argv[2],'rb').read());n=0;odd=0
old=open(sys.argv[3],'rb').read();EO={struct.unpack_from('<I',old,o)[0]:struct.unpack_from('<I',old,o+4)[0] for o in range(0,len(old),8)}
def f(b):return (1 if b&0x3060ff==0 else 0)|(2 if b&0x4f9f00&BR==0 else 0)
for o in range(0,len(c),5):
 k=struct.unpack_from('<I',c,o)[0];odd+=(c[o+4]&3)!=f(EO.get(k,0x7fffff));v=c[o+4]&~3|f(E.get(k,0x7fffff));n+=v!=c[o+4];c[o+4]=v
print('BASE_RULES %x rows %d formula mismatch on the old table %d changed %d'%(BR,len(c)//5,odd,n));open(d+'/coverage.bin','wb').write(c)
