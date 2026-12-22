import json,csv,glob,re,pickle,os
D='../ocr/'
def load():
    TXT={}
    for f in sorted(glob.glob(D+'*.tsv')):
        for l in open(f,encoding='utf-8-sig'):
            p,t=l.rstrip('\n').split('\t',1); TXT[p]=t.strip()
    H={}
    for p in TXT: H.setdefault(p[-20:-4],[]).append(p)
    T=list(csv.DictReader(open(D+'tags_all.csv',encoding='utf8')))
    return TXT,H,T
