import csv,pickle,collections,glob
T=pickle.load(open('tags.pkl','rb')); L=pickle.load(open('rev/list.pkl','rb')); C={'hug':1,'kiss':2,'sexual':4,'hint':8}
def rd(p):
    o={}
    for f in sorted(glob.glob(f'rev/tags_{p}?.csv')):
        for r in csv.DictReader(open(f,encoding='utf8')):
            lv=lambda s:sum(1<<int(x) for x in (s or '').replace(',',' ').split() if x.isdigit() and int(x)<8)
            o[int(r['n'])]=(lv(r['w']),lv(r['m']),sum(C[c] for c in set((r['cats'] or '').replace(',',' ').split()) if c in C),r['sure'],r['note'])
    return o
if __name__=='__main__':
    A,B=rd('a'),rd('b'); print(len(A),len(B)); c=collections.Counter()
    for n in range(len(L)):
        v=T[L[n][0]][1]; cu=(v>>8&255,v>>16&255,v&15); a,b=A[n],B[n]
        for i,k in enumerate(('w','m','cats')): c[k,'a=b' if a[i]==b[i] else 'a!=b','=now' if cu[i]==a[i] else '!now']+=1
        for bit,k in((4,'sexual'),(8,'hint'),(1,'hug'),(2,'kiss')): c[k,bool(a[2]&bit),bool(b[2]&bit),'now',bool(cu[2]&bit)]+=1
        for bit,k in((64,'w6'),(128,'w7'),(8,'w3')): c[k,bool(a[0]&bit),bool(b[0]&bit),'now',bool(cu[0]&bit)]+=1
    for k,x in sorted(c.items(),key=str): print(k,x)
