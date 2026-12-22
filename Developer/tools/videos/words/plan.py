"""which frames to read again (every 3rd) around each real find"""
import json,re,collections
G=json.load(open('vh.json',encoding='utf8'))
BAD={0,1,11,26,34,37,38,39,45,48,51,52,53,54,55,56,57,58,59,64,66,74,89,90,91,92,93,94,95,113,115,116,117,128,132,137,139,140,141,145,146,147,152,154,182,190}
N=collections.defaultdict(set)
for n,(k,v) in enumerate(G):
    if n in BAD: continue
    for f,t in v: N[k[0]].add(f)
W=collections.defaultdict(set)
for v,F in N.items():
    for f in F: W[v]|=set(range(max(0,f-36)//3*3,f+37,3))
json.dump({v:sorted(s) for v,s in W.items()},open('plan.json','w')); print(len(W),sum(map(len,W.values())))
