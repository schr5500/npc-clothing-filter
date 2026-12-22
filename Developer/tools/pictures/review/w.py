import re
t=open('C:/NPC-Work/source/src/words.rs',encoding='utf8').read()
W=re.findall(r'\("([^"]+)",\s*(\d+)\)',t); print(len(W))
for b in (1,2,4,8): 
    L=[w for w,v in W if int(v)&b]; print(b,len(L),' '.join(L) if b!=2 else '(slurs not printed)')
