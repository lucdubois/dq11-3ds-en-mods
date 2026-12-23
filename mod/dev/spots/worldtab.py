"""2D world map <-> 3D fields: world.pkl = [(3D map, (x,y,z), (cx,cy), way)], way 1 = only from 3D, 2 = only from 2D.
A place is matched by the walking distances to, and the direction from, the entrances both sides have (wa.py)."""
import wa,wgraph,walk,cut,pickle,time,sys,collections,numpy as np
from scipy.sparse.csgraph import dijkstra
from concurrent.futures import ProcessPoolExecutor
def anchors():
    A={}
    for f,p,q,m in sorted(wa.OUT,key=str): A.setdefault((f,tuple(q)),tuple(p))
    A['f010_001a',(531,199)]=(25.8,4.2,-173.5); A['f013_001a',(52,81)]=(-114.8,3.12,-148.5); A['f013_001a',(52,85)]=(-110.5,3.12,-108.1); A['f004_001a',(337,375)]=(16.75,-3.97,97.0)
    A['f002_001a',(288,293)]=(-44.0,-7.48,57.0); A['f003_001a',(288,297)]=(54.1,2.9,172.6); A['f001_001a',(317,375)]=(-46.48,-1.23,1.15); A['d019_005a',(240,141)]=(-310/8,-234/8,-977/8)
    for q,p in (((398,479),(-140.75,0,21.)),): A['f006_001a',q]=p
    A['f007_001a',(398,483)]=(175.55,0,52.75)
    return [(f,p,q) for (f,q),p in A.items() if f not in('f002_101a','f003_201a','f008_001b')]+[('f002_001a',(22.8,0.,12.),(300,237))]
def near(P,sp):
    q=np.floor(P/sp).astype(int); d=np.abs(P/sp-q-.5).sum(1); o=np.lexsort((d,)+tuple(q.T)); q=q[o]; return o[np.r_[True,np.any(np.diff(q,axis=0)!=0,axis=1)]]
def one(f):
    t=time.time(); g=wgraph.world(); AN=[(F,p,walk.near2(g,*q),q) for F,p,q in anchors()]; AN=[x for x in AN if x[2] is not None]
    own=dijkstra(g.A,indices=[x[2] for x in AN]); own[np.isinf(own)]=1e9; best=own.min(0); zone=np.array([x[0]==f for x in AN])[own.argmin(0)]&(best<1e8)
    a=walk.g3(f)
    if a is None: return f,'no ground',[]
    a=cut.cut(a,3,[f]+[f[:-1]+v for v in 'bcd' if f[:-1]+v in wa.V]) or a
    M=[(walk.near3(a,p,6.),j,q) for F,p,j,q in AN if F==f]; lost=[q for i,j,q in M if i is None]; M=[x for x in M if x[0] is not None]
    if not M: return f,'no anchor on the ground',[]
    I=np.array([i for i,_,_ in M]);J=np.array([j for _,j,_ in M]); D3=dijkstra(a.A,indices=I); D2=dijkstra(g.A,indices=J); P=a.N[I][:,[0,2]].astype(float); Q=g.N[J][:,:2].astype(float)
    d3,d2=D3[:,I],D2[:,J]; k=np.isfinite(d3)&np.isfinite(d2)&(d3>15)&(d2>3); fin=lambda D,ok:np.percentile(D[np.isfinite(D)&ok],85)
    r=float(np.median(d2[k]/d3[k])) if k.sum()>=2 else fin(np.where(zone,D2,np.inf),True)/fin(D3,np.isfinite(D3)); r=float(np.clip(r,.05,1.5))
    G=[]
    for ax in (0,1):
        dp=P[:,None,ax]-P[None,:,ax]; dq=Q[:,None,ax]-Q[None,:,ax]; big=np.abs(dp)>25; v=float((dp*dq)[big].sum()/(dp*dp)[big].sum()) if big.sum()>=2 else r; G.append(float(np.clip(v,.1,1.)) if big.sum()>=2 else r)
    G=np.array(G); r=float(min(r,1.5*G.mean())); out=[]
    def go(n,to2):
        S,D,A,B,si,di=(D3,D2,a.N[:,[0,2]],g.N[:,:2],I,J) if to2 else (D2,D3,g.N[:,:2],a.N[:,[0,2]],J,I)
        ds=S[:,n]; o=[x for x in np.argsort(ds)[:6] if np.isfinite(ds[x])]
        if not o: return None
        comp=g.comp if to2 else a.comp; c=comp[di[o[0]]]; o=[x for x in o if comp[di[x]]==c]; nd=cand[to2]; nd=nd[comp[nd]==c]
        if not len(nd): return None
        X=B[nd].astype(float); E=np.zeros(len(nd)); s=A[n].astype(float)
        for x in o:
            w=1/((ds[x]*r if to2 else ds[x])+1.5)**2
            if to2: E+=w*((D[x][nd]-ds[x]*r)**2+3*((X-(Q[x]+(s-P[x])*G))**2).sum(1))
            else: E+=w*((D[x][nd]*r-ds[x])**2+3*(((X-P[x])*G-(s-Q[x]))**2).sum(1))
        return int(nd[np.argmin(E)])
    ok3=np.flatnonzero(a.ok&np.isfinite(D3).any(0)); z2=np.flatnonzero(zone); deg=np.asarray((a.A[ok3]>0).sum(1)).ravel()       # 3D: only places with room all round
    cand={1:z2,0:ok3[deg>=8] if (deg>=8).sum()>50 else ok3}
    for n in z2[near(g.N[z2][:,:2].astype(float),3.)]:
        q=go(n,0)
        if q is not None: out.append((f,tuple(map(float,a.N[q])),tuple(map(int,g.N[n,:2])),2))
    s3=ok3[near(a.N[ok3]*[1,.5,1],6.)]
    for n in s3:
        q=go(n,1)
        if q is not None: out.append((f,tuple(map(float,a.N[n])),tuple(map(int,g.N[q,:2])),1))
    # how good: leave each entrance out and see where it would have gone
    return f,dict(r=round(r,3),g=G.round(3).tolist(),anchors=len(M),lost=lost,nodes=len(a.N),zone=int(zone.sum()),n2=sum(o[3]==2 for o in out),n3=sum(o[3]==1 for o in out),t=round(time.time()-t,1)),out
if __name__=='__main__':
    F=sorted({f for f,_,_ in anchors()}); t=time.time()
    with ProcessPoolExecutor(5) as ex: R=list(ex.map(one,F))
    for f,i,o in R: print(f,i)
    pickle.dump([x for r in R for x in r[2]],open('world.pkl','wb')); print(sum(len(r[2]) for r in R),'%.0fs'%(time.time()-t))
