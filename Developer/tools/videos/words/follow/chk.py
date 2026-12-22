"""every reading of a blocked word must be covered in its frame; and what each track covers"""
import json,glob,re,sys; from track2 import D,BADW,BADV
tot=bad=0; T=0; B={}
for v,L in sorted(D.items()):
    if v in BADV: continue
    try: r=json.load(open('r_%s.json'%v))
    except: print('no table',v,len(L)); continue
    W,H=r['size']; out=r['f']; miss=[]
    for f,b,w,x,y,ww,h,glue in L:
        if BADW.search(w) or f>=r['n'] or (v=='s164' and re.sub(r'\W','',w.lower())=='ass'): continue
        tot+=1; o=out.get(str(f),[]); ok=any(q[0]&b and min((x+ww)*W,q[3])-max(x*W,q[1])>(.45 if glue else .9)*min(ww*W,q[3]-q[1] if glue else 9e9) and min((y+h)*H,q[4])-max(y*H,q[2])>(.45 if glue else .85)*h*H for q in o)
        if not ok: miss.append((f,w))
    bad+=len(miss); 
    if miss: print(v,'not covered',len(miss),miss[:4])
    long=[i for i in r['info'] if len(sys.argv)>1]
    B[v]=(len(r['f']),max(len(o) for o in out.values()))
print(tot,'readings, not covered',bad); print({v:x for v,x in B.items()})
