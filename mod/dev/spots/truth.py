"""how far the walking-distance match is from the developers' table, in units / cells"""
import match,dualmap,walk,numpy as np,sys,os
from concurrent.futures import ProcessPoolExecutor
from scipy.spatial import cKDTree
def cell3(R,N):
    """3D points of 2D nodes"""
    o=np.full((len(N),3),np.nan)
    for l,k,x,y,H,A in R:
        i=np.flatnonzero((N[:,2]==l)&(N[:,3]==k)); cx=np.clip(N[i,0]+1-x,0,A.shape[1]-1); cy=N[i,1]-y; cy1=np.clip(cy+1,0,A.shape[0]-1); o[i]=(A[np.clip(cy,0,A.shape[0]-1),cx]+A[cy1,cx])/2
    return o
def one(a):
    m,kws=a
    try: z=match.build(m)
    except Exception as e: return m,repr(e)
    if z is None: return m,'none'
    z.bad2=np.zeros(len(z.b.N),bool); T=cell3(dualmap.load(m),z.b.N); rnd=np.random.RandomState(1); c2=np.unique(z.b.comp[z.j]); n2=np.flatnonzero(z.b.ok&np.isin(z.b.comp,c2)); 
    d,i=z.a.tf.query(T[n2]*[1,2,1]); n2=n2[d<1.5]
    if len(n2)<20: return m,'few'
    s=rnd.choice(n2,min(60,len(n2)),False); out=[]
    for kw in kws:
        e3=[];e2=[]
        for n in s:
            t,_=match.go(z,n,0,**kw); e3.append(np.linalg.norm((z.a.N[t]-T[n])[[0,2]]) if t is not None else 99)
            a=z.a.fr[z.a.tf.query(T[n]*[1,2,1])[1]]
            if z.a.comp[a] in z.a.comp[z.i]: t,_=match.go(z,a,1,**kw); e2.append(np.linalg.norm((z.b.N[t]-z.b.N[n])[:2]) if t is not None else 99)
        out.append((np.array(e3),np.array(e2)))
    return m,out
if __name__=='__main__':
    ms=['b002_001a','b011_001a','b011_002a','d001_001a','d001_002a','d017_001a','d017_002a','d017_003a','d017_004a','d017_005a','d021_005a','f001_001a','f001_002a','f001_003a','f001_301a','f010_201a','b002_101a','b002_104a','b002_108a','b002_112a','b002_201a','b001_101a','b001_104a','b001_201a','b011_101a','b011_104a','b011_201a','b020_201a','b021_201a']
    kws=[dict(wp=w,K=k,pw=p) for w,k,p in ((3,6,2),(1,6,2),(10,6,2),(30,6,2),(3,3,2),(3,12,2),(10,12,2),(30,12,2),(10,12,1.5),(30,20,1.5))]
    with ProcessPoolExecutor(6) as ex: R=list(ex.map(one,[(m,kws) for m in ms]))
    print([(m,r) for m,r in R if isinstance(r,str)]); R=[x for x in R if not isinstance(x[1],str)]
    for i,kw in enumerate(kws):
        a=np.concatenate([r[i][0] for _,r in R]); b=np.concatenate([r[i][1] for _,r in R]); print(kw,'to 3D units',np.percentile(a,[50,75,90]).round(1),'to 2D cells',np.percentile(b,[50,75,90]).round(1))
    for m,r in R: print(m,[ '%.1f/%.1f'%(np.median(r[i][0]),np.median(r[i][1]) if len(r[i][1]) else -1) for i in range(len(kws))])
