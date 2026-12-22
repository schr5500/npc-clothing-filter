"""A judge that sees only the tags of the clothes (no ids, no models, no wearers): which people are these clothes for?
Trained on designers' outfits, 5 folds by wardrobe; every substitute is judged by the fold that never saw its wardrobe."""
import sys; sys.path.insert(0,'C:/NPC-Work/tags/fix')
from cand import *; from scipy import sparse as sp; from scipy.optimize import minimize
import glob
load_extra()
FOLD={}
def cls(o):
    g=o['person_group']; w=o['world']
    if not o['street_crowd']: return ''
    if g=='street poor': return 'street poor'
    if w.startswith('uniform:') and w!='uniform:staff': return 'police and other forces'
    if w=='uniform:staff': return 'staff in work clothes'
    if g=='service worker': return 'staff in own clothes'
    if w in('swim','nudist','diving') : return 'swimmers'
    if g=='retiree or senior' or o['age']=='old': return 'elderly'
    if g in('office worker',) or o['garment_occasion']=='business or formal': return 'office and formal'
    if g=='fitness crowd' or o['occasion']=='sport': return 'sport'
    if g in('clubber','sugarbaby') or o['occasion'] in('night out','evening wear') : return 'nightlife'
    if g in('gang','biker','rider'): return 'gang and riders'
    if g=='country folk': return 'country folk'
    if g=='tourist': return 'tourists'
    if g=='wealthy' or g=='sugardaddy': return 'wealthy'
    if g in('hip hop crowd','street style crowd','hipster or artist','influencer'): return 'street style'
    if g=='local': return 'locals'
    return ''
RN={'top':'t','bottom':'b','full':'f','layer':'l','swimsuit':'f','bra':'u','briefs':'v','base top':'t','base bottom':'b','suit or overalls':'f'}
def toks(ids):
    r=[]; have=set()
    for i in ids:
        x=GT.get(i); 
        if not x or not x['is_body_garment'] or x['role'] not in RN: continue
        a=RN[x['role']]; have.add(a)
        r+=[a+':ty:'+x['type'],a+':cut:'+x['type']+'|'+x['fit']+'|'+x['length'],a+':col:'+x['colour'],a+':tone:'+x['tone'],a+':fab:'+x['fabric'],a+':pat:'+x['pattern'],a+':fo:'+str(x['formality']),a+':co:'+x['condition'],a+':cl:'+x['designer_class'],a+':wa:'+str(x['warmth']),a+':su:'+x['substyle'],a+':fcol:'+x['type']+'|'+x['colour']]
    return r+['has:'+''.join(sorted(have))]
def vis(ids):
    c=[i for i in ids if i in GT and GT[i]['is_body_garment']]; over={RN.get(GT[i]['role']) for i in c}
    return [i for i in c if not(GT[i]['role']=='bra' and over&{'t','f'}) and not(GT[i]['role']=='briefs' and over&{'b','f'})]
S_=[s for s in OT if cls(OT[s]) and s in MEMB]; Y=[cls(OT[s]) for s in S_]; CL=sorted(set(Y)); yi=np.array([CL.index(y) for y in Y]); WR=[OT[s]['wardrobe'] for s in S_]
rng=np.random.default_rng(3); fold={w:int(rng.integers(5)) for w in sorted(set(WR))}; F_=np.array([fold[w] for w in WR])
TK=[toks(vis(MEMB[s])) for s in S_]; cn=CC(t for x in TK for t in set(x)); V={t:n for n,t in enumerate(t for t,c in cn.items() if c>=8)}
def mat(T_):
    ii=[];jj=[]
    for a,t in enumerate(T_):
        for x in set(t):
            if x in V: ii.append(a); jj.append(V[x])
    return sp.hstack([sp.csr_matrix((np.ones(len(ii)),(ii,jj)),(len(T_),len(V))),sp.csr_matrix(np.ones((len(T_),1)))]).tocsr()
nwr=CC(WR); 
def train(tr,X):
    w=np.array([1/nwr[WR[a]] for a in tr]); 
    for c in range(len(CL)): m=yi[tr]==c; w[m]*=1/max(1e-9,w[m].sum())**.5     # rare people count more, not fully
    w/=w.sum(); A=X[tr]; H=np.eye(len(CL))[yi[tr]]
    def f(b):
        b=b.reshape(-1,len(CL)); q=A@b; q-=q.max(1,keepdims=True); e=np.exp(q); e/=e.sum(1,keepdims=True)
        return -(w*np.log(e[np.arange(len(tr)),yi[tr]]+1e-12)).sum()+3e-4*(b*b).sum(),(A.T@(w[:,None]*(e-H))+6e-4*b).ravel()
    return minimize(f,np.zeros(A.shape[1]*len(CL)),jac=True,method='L-BFGS-B',options=dict(maxiter=70)).x.reshape(-1,len(CL))
if __name__=='__main__':
    X=mat(TK); B=[]; P_=np.zeros((len(S_),len(CL)))
    for k in range(5): b=train(np.nonzero(F_!=k)[0],X); B.append(b); q=X[F_==k]@b; q-=q.max(1,keepdims=True); e=np.exp(q); P_[F_==k]=e/e.sum(1,keepdims=True)
    pickle.dump((B,CL,V,fold),open(O+'judge.pkl','wb'))
    w=np.array([1/nwr[x] for x in WR]); hit=P_.argmax(1)==yi; top3=(P_>=np.sort(P_,1)[:,-3][:,None])[np.arange(len(yi)),yi]
    print('outfits',len(S_),'people classes',len(CL),'first %.2f top3 %.2f'%((w*hit).sum()/w.sum(),(w*top3).sum()/w.sum()))
    for c in range(len(CL)): m=yi==c; print('  %-26s wardrobes %4d first %.2f top3 %.2f'%(CL[c],len({WR[a] for a in np.nonzero(m)[0]}),(w*hit)[m].sum()/w[m].sum(),(w*top3)[m].sum()/w[m].sum()))
