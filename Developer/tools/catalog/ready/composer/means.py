"""means of outfits without an explicit statement: ordinal guess from the clothes, tested on held-out wardrobes"""
import sys; sys.path.insert(0,'C:/NPC-Work/tags/fix')
exec(open('C:/NPC-Work/tags/fix/merge.py').read().split("SHELF=set(DONOR)")[0])
import numpy as np; from scipy.optimize import minimize
GT,_,_=pickle.load(open(O+'gt.pkl','rb')); Y={'destitute':0,'low':0,'middle':1,'high':2}
def looscore(i,mk):
    a=[MV[v] for v,m in per[i]['means'] if m!=mk and v in MV]; b=[MV[v] for v,m in MA[mbase(i)] if m!=mk and v in MV] if mbase(i) else []
    cl=ND.get(i,{}).get('class',''); return (sum(a)+.35*sum(b)+1.5*{'low':-.35,'high':1.1}.get(cl,0)*bool(cl))/(len(a)+.35*len(b)+(1.5 if cl else .7))
X=[];y=[];grp=[];ss=[]
for s in OUT:
    r=PO[s]; mk=r['model_key']; ids=[i for i in members[s] if i in GT]
    if not mk or not ids: continue
    sc=[looscore(i,mk) for i in ids]; bd=[looscore(i,mk) for i in ids if GT[i]['is_body_garment']]; cl=[ND.get(i,{}).get('class','') for i in ids]; od=OD[s]['class']
    fo=[int(GT[i]['formality']) for i in ids if GT[i]['formality'] not in('',None)]
    f=[np.mean(sc),np.mean(bd) if bd else 0,max(sc),min(sc),cl.count('low')/len(ids),cl.count('high')/len(ids),od=='low',od=='high',int(r['disheveled_pieces'])>0,r['grime']=='1',max(0,int(r['wear_a_max']))/255,max(0,int(r['wear_b_max']))/255,np.mean(fo) if fo else 2,r['sex']=='F',sum('watch' in x for x in r['families'].split()),r['uniform']=='1',r['garment_occasion']=='swimming',1]
    X.append(f); y.append(Y.get(r['means'],-1) if r['means_ev'] in('M','T') else -1); grp.append(mk); ss.append(s)
X=np.array(X,float); y=np.array(y); mu,sd=X.mean(0),X.std(0)+1e-9; sd[-1]=1; mu[-1]=0; Z=(X-mu)/sd; g=np.array(grp)
nw=CC(grp); w=np.array([1/nw[k] for k in grp]); rng=np.random.default_rng(1); U=sorted(set(grp)); fo={k:rng.integers(5) for k in U}; F=np.array([fo[k] for k in grp])
def fit(t):
    ww=w[t].copy()
    for c in range(3): ww[y[t]==c]/=ww[y[t]==c].sum()
    A=Z[t]; Yh=np.eye(3)[y[t]]
    def f(b):
        b=b.reshape(-1,3); q=A@b; q-=q.max(1,keepdims=True); e=np.exp(q); e/=e.sum(1,keepdims=True)
        return -(ww*np.log(e[np.arange(len(t)),y[t]]+1e-12)).sum()+.01*(b*b).sum(), (A.T@(ww[:,None]*(e-Yh))+.02*b).ravel()
    return minimize(f,np.zeros(Z.shape[1]*3),jac=True,method='L-BFGS-B').x.reshape(-1,3)
known=np.nonzero(y>=0)[0]; Pm=np.zeros((len(y),3))
for k in range(5):
    b=fit(known[F[known]!=k]); q=Z[F==k]@b; q-=q.max(1,keepdims=True); e=np.exp(q); Pm[F==k]=e/e.sum(1,keepdims=True)
# one person has one means: average over the wardrobe
WP={}; 
for k in U: WP[k]=Pm[g==k].mean(0)
kn=[k for k in U if (y[g==k]>=0).any()]; tr=np.array([y[g==k][0] for k in kn]); pr=np.array([WP[k].argmax() for k in kn]); cf=np.array([WP[k].max() for k in kn])
cm=np.zeros((3,3),int); np.add.at(cm,(tr,pr),1); print('wardrobes with stated means',len(kn)); print('rows true low/mid/high, columns guess\n',cm,'balanced accuracy %.2f'%np.mean(cm.diagonal()/cm.sum(1)))
for t in(.5,.6,.7,.8):
    q=cf>=t; c2=np.zeros((3,3),int); np.add.at(c2,(tr[q],pr[q]),1); print('confidence >=',t,'share %.2f'%q.mean(),'balanced %.2f'%np.mean(c2.diagonal()/np.maximum(1,c2.sum(1))),'poor called high',c2[0,2],'rich called low',c2[2,0])
b=fit(known); q=Z@b; q-=q.max(1,keepdims=True); e=np.exp(q); e/=e.sum(1,keepdims=True)
full={k:e[g==k].mean(0) for k in U}; pickle.dump({k:(['low','middle','high'][int(v.argmax())],float(v.max())) for k,v in full.items()},open(O+'means.pkl','wb'))
un=[k for k in U if not (y[g==k]>=0).any()]; print('unstated wardrobes',len(un),CC((['low','middle','high'][int(full[k].argmax())],full[k].max()>=.6) for k in un))
