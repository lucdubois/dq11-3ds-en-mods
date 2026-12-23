import wg,walk,cut,numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
WALK=[0,1,2,4,6,9,10]           # ground types: 3 = mountains, 8 = sea, 7 = shallows
def world():
    O=[wg.load('w001_001'+v) for v in 'abcd']; fr=np.all([np.isin(o,WALK) for o in O],0); ok=fr.copy(); ok[:,:-1]&=fr[:,1:]; ok[:,-1]=False
    for e in {e for v in 'abcd' for e in cut.exits(2,'w001_001'+v)}: ok[max(e[2],0):e[2]+e[4],max(e[1]-1,0):e[1]+e[3]]=False
    ys,xs=np.nonzero(ok); ids=-np.ones(ok.shape,int); ids[ys,xs]=np.arange(len(ys)); g=walk.G(); n=len(ys); g.N=np.c_[xs,ys,np.zeros((n,3),int)]
    I=[];J=[];C=[]
    for u,v in ((ids[:,:-1],ids[:,1:]),(ids[:-1],ids[1:])): k=(u>=0)&(v>=0); I.append(u[k]);J.append(v[k]);C.append(np.ones(k.sum()))
    A=coo_matrix((np.concatenate(C),(np.concatenate(I),np.concatenate(J))),shape=(n,n)).tocsr(); g.A=A+A.T; g.comp=connected_components(g.A)[1]; g.ok=np.ones(n,bool); g.at={}
    for j,(x,y) in enumerate(zip(xs.tolist(),ys.tolist())): g.at[x,y,0]=[j]
    return g
if __name__=='__main__':
    import wa,collections
    ex=[e for e in cut.exits(2,'w001_001a')]; print('exits',len(ex),ex[:6])
    g=world(); print(len(g.N)); c=collections.Counter(g.comp.tolist()); print(c.most_common(12)); seen=set()
    for f,p,q,m in sorted(wa.OUT,key=lambda q:(q[0],q[2])):
        if (f,q) in seen: continue
        seen.add((f,q)); j=walk.near2(g,*q); print(f,[round(v,1) for v in p],q,m,'comp',None if j is None else (int(g.comp[j]),c[int(g.comp[j])],g.N[j,:2].tolist()),'2D too' if walk.base(f,2) else '')
