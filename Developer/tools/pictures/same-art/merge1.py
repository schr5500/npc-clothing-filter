import re,csv,pickle,glob,collections
from cmp import T,L,C
lv=lambda s:sum(1<<int(x) for x in set(re.findall('[0-7]',s or '')))   # '3 6', '3,6' and '36' alike
cs=lambda s:sum(C[c] for c in set((s or '').replace(',',' ').replace(';',' ').split()) if c in C)
def load():
    F={n:(a,'auto') for n,a in pickle.load(open('rev/auto.pkl','rb')).items()}; S={}
    for f in sorted(glob.glob('rev/settled_?.csv')):
        for r in csv.DictReader(open(f,encoding='utf8')): S[int(r['n'])]=1; F[int(r['n'])]=((lv(r['w']),lv(r['m']),cs(r['cats'])),r['note'],r['sure'])
    return F
if __name__=='__main__':
    F=load(); print(len(F),len(L)); c=collections.Counter(); gone=[]
    for n,g in enumerate(L):
        w,m,k=F[n][0]; v=T[g[0]][1]; W,M,Kc=v>>8&255,v>>16&255,v&15
        for i in range(8):
            if W>>i&1 and not w>>i&1:c['w-%d'%i]+=1
            if w>>i&1 and not W>>i&1:c['w+%d'%i]+=1
            if M>>i&1 and not m>>i&1:c['m-%d'%i]+=1
            if m>>i&1 and not M>>i&1:c['m+%d'%i]+=1
        c['cats %x>%x'%(Kc,k)]+=1
        if v&0xffff0f and not(w or m or k): gone.append((n,'%06x'%v,F[n][1]))
        elif (W&~w)&0xe8 : c['strong level dropped']+=1
    print(sorted(c.items())); print(len(gone),gone)
