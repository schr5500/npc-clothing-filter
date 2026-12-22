"""rows7.py : rows6 + the poster review (gfinds.json), names of teams/brands and unclear finds left out"""
import json,pickle,csv,re
U=pickle.load(open('../rev_pictures/ns_g.pkl','rb')); F=json.load(open('../rev_pictures/gfinds.json',encoding='utf8'))
DROP=set(map(int,'''68 135 145 146 177 184 248 271 298 309 2306 1329 122 138 143 335 370 118 328 364 7305 294 304 338 341 344 350 1925 1960 2694 1026 1775 1245 675 1164 1235 5518 993 5255 6369 1671 3920 901 2083 2390
971 1822 4853 5845 2805 5643 5649 2913 1904 2358 3274 6153 6395 6979 6612 6566 8141 8361 4370 3963 5888 4655 4307 4320 7604 8286 4866 8175 8389 7181 7439 8454 6254 5848 4319 4867 3359 3135 6005 5365 5955
253 361 382 398 236 2025 3761 1740 2714 1360 6686 6212'''.split()))
KEEP={2469,3894}; OV={6823:(8,0,0,0),6905:(8,1,0,0),7788:(0,0,0x21,0),5911:(8,0,0,0),8191:(8,8,0,0)}
out={}; n=[0,0,0]
for f in F:
    k=f['index']; v=(f['cats'],f['words'],f['women'],f['men'])
    if k in OV: v=OV[k]
    elif k in DROP or (not f['sure'] and k not in KEEP): n[0]+=1; continue
    if v[1]==4 and re.search(r'pi(ß|ss)(wasser|head|tol)',f['what'],re.I): v=(v[0],0,*v[2:])
    if not any(v): n[1]+=1; continue
    n[2]+=1
    for h in U[k][2]: out[h]=v
R=[r for r in csv.reader(open('rows6.csv'))][1:]; old={r[0]:tuple(map(int,r[1:])) for r in R}
rows={h:(v[1],v[0],v[2],v[3]) for h,v in out.items()}
for h,v in old.items(): rows[h]=tuple(a|b for a,b in zip(v,rows.get(h,(0,0,0,0))))
w=csv.writer(open('rows7.csv','w',newline='')); w.writerow('hash words cats women men'.split()); w.writerows([h,*v] for h,v in sorted(rows.items())); print('dropped, brand only, kept',n,'pictures',len(rows))
