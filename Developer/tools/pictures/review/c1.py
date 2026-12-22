import tab,json; from base import *
TXT,H,T=load()
# every tagged picture is in the table with its tag
bad=0; import collections; F=collections.Counter()
pr={x[0]:x for x in pickle.load(open('prof.pkl','rb'))}
for i,r in enumerate(T):
    if r['hash'] not in H: continue
    for p in H[r['hash']][:1]:
        v=tab.info(p)
        for x in v:
            if x is None or (x>>4&15)&int(r['words'])!=int(r['words']) or (int(r['hint']) and not x&8): bad+=1; print('BAD',i,p[-60:],v)
        see=(v[0]>>24)>3; F[see,float(r['clear'])>=.05]+=1
        if see!=(float(r['clear'])>=.05): print('flag differs',i,r['clear'],tab.show(p))
print(bad,F)
L=json.load(open('cand.json'))
for i in [1,2,6,7,20,21,23,25,26,27,28,29,46,49,52,53,61,63,67,68,75,81,88,89,94,103,104,111,116,121,123,132,137,141,142,145,153,154,156,161,167,169,175,177,183,191,192,193,194,195,197,198]:
    p=L[i][0]; print(i,p.split('\\')[-1][:-21],tab.show(p))
