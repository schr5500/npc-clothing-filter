exec(open(r"C:\NPC-Work\meshlink\common.py").read())
at_={x['offset']:i for i,x in enumerate(IDX)}
F2=open('../game/packs.rpf','rb')
def container(o,more=12):
 i=at_[o]
 while not(IDX[i]['type']=='aaaaaaaa' and IDX[i]['first']=='5053494e'):i-=1
 b=b'';j=i;spans=[]
 while j<len(IDX) and (j==i or not(IDX[j]['type']=='aaaaaaaa' and IDX[j]['first']=='5053494e')) and j-i<more:
  c=fetch(F2,int(IDX[j]['offset'],16));spans.append((len(b),IDX[j]['offset'],len(c)));b+=c;j+=1
 return IDX[i]['offset'],b,spans
def be(b,o):return struct.unpack_from('>I',b,o)[0]
if __name__=='__main__':
 for o in ('0x11de68000','0x11dc5ac70','0x4513e340'):
  s,b,sp=container(o);n=be(b,4);print('==',o,'starts',s,'PSIN len',n,'have',len(b),sp[:8])
  p=n
  while p+8<=len(b):
   t=b[p:p+4];l=be(b,p+4);print('  ',p,t,l,b[p+8:p+72].hex(' ',4))
   if l<8 or not t.isalpha():break
   p+=l
