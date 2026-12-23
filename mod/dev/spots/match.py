import walk,numpy as np,collections,pickle,sys
from scipy.sparse.csgraph import dijkstra
from concurrent.futures import ProcessPoolExecutor
import cut
import os
CUT=not os.environ.get("NOCUT")
class M: pass
def extent(z):
    """cells per unit from how far one can walk from the shared places in each mode"""
    v=[]
    for a,b in zip(z.D3,z.D2):
        a=a[z.a.ok&np.isfinite(a)]; b=b[z.b.ok&np.isfinite(b)]
        if len(a)>30 and len(b)>30: v.append(np.percentile(b,90)/max(np.percentile(a,90),1))
    return float(np.clip(np.median(v),.4,4)) if v else 2.
def span(z,ax):
    c3=np.isin(z.a.comp,z.a.comp[z.i])&z.a.ok; c2=np.isin(z.b.comp,z.b.comp[z.j])&z.b.ok
    if c3.sum()<30 or c2.sum()<30: return min(z.r,2.)
    p=lambda v:np.subtract(*np.percentile(v,[97,3])); return float(np.clip(p(z.b.N[c2,ax])/max(p(z.a.N[c3,(0,2)[ax]]),1),.5*z.r,2*z.r))
def build(m,more=()):
    a=walk.g3(m); b=walk.g2(m)
    if a is None or b is None: return None
    if CUT: V=(m,)+tuple(more); cut.cut(a,3,V); cut.cut(b,2,V)
    s={}
    for k,p,c,fl,t,_,_ in [x for n in dict.fromkeys((m,)+tuple(more)) for x in walk.anchors(n)]:
        i=walk.near3(a,p); j=walk.near2(b,*c,*((fl[1],fl[0]) if fl else ()))
        if i is not None and j is not None: s.setdefault((i,j),(k,t))
    if not s:       # no object in common: locators with the same number
        import ob,struct
        L={r[4][0x28]:struct.unpack_from('<3f',r[4],0x10) for r in ob.recs(3,m)[1] if r[0]==0x1b8}
        for r in ob.recs(2,m)[1]:
            if r[0]==0xc0 and r[4][0x19] in L:
                i=walk.near3(a,L[r[4][0x19]]); j=walk.near2(b,*struct.unpack_from('<2h',r[4],0x10),r[4][0x1e],struct.unpack_from('<H',r[4],0x1c)[0])
                if i is not None and j is not None: s.setdefault((i,j),(0x1b8,0))
    if not s: return None
    z=M(); z.a=a;z.b=b;z.k=[v for v in s.values()]; z.i=np.array([i for i,_ in s]); z.j=np.array([j for _,j in s])
    z.D3=dijkstra(a.A,indices=z.i); z.D2=dijkstra(b.A,indices=z.j)          # anchors x nodes
    # cells walked per unit walked, sideways and up/down separately only through the straight lines
    d3=z.D3[:,z.i]; d2=z.D2[:,z.j]; q=np.isfinite(d3)&np.isfinite(d2)&(d3>3)&(d2>1); z.r=float(np.clip(np.median(d2[q]/d3[q]),.5,4)) if q.sum()>=2 else extent(z)
    P=a.N[z.i][:,[0,2]]; Q=b.N[z.j][:,:2]; g=[]
    for ax in (0,1):
        dp=P[:,None,ax]-P[None,:,ax]; dq=Q[:,None,ax]-Q[None,:,ax]; k=q&(np.abs(dp)>3); v=np.median(dq[k]/dp[k]) if k.sum()>=4 else np.nan; g.append(v if v>.3 and v<4 else span(z,ax))
    z.g=np.array(g); return z
def go(z,n,to2,skip=(),K=6,wd=1.,wp=1.,npc=1.,pw=2.):
    """the node of the other mode that matches node n"""
    S,D,A,B=(z.D3,z.D2,z.a,z.b) if to2 else (z.D2,z.D3,z.b,z.a); si,di=(z.i,z.j) if to2 else (z.j,z.i); r=z.r if to2 else 1/z.r; g=z.g if to2 else 1/z.g
    ax=([0,2],[0,1]) if to2 else ([0,1],[0,2])
    ds=S[:,n].copy(); 
    for s in skip: ds[s]=np.inf
    o=[x for x in np.argsort(ds)[:K] if np.isfinite(ds[x])]
    if not o: return None,None
    c=B.comp[di[o[0]]]; o=[x for x in o if B.comp[di[x]]==c]; nodes=np.flatnonzero(B.comp==c)
    u=1. if to2 else z.r        # score in cells
    E=np.zeros(len(nodes)); W=0
    X=B.N[nodes][:,ax[1]].astype(float); s=A.N[n][ax[0]].astype(float)
    for x in o:
        w=1/(ds[x]*(r if to2 else 1)+1.5)**pw*(npc if z.k[x][0]==0x1f0 else 1); W+=w
        E+=w*wd*((D[x][nodes]-ds[x]*r)*u)**2
        p=B.N[di[x]][ax[1]]+(s-A.N[si[x]][ax[0]])*g
        E+=w*wp*(((X-p)*u)**2).sum(1)
    if to2 and getattr(z,'bad2',None) is not None: E=E+1e6*z.bad2[nodes]
    return int(nodes[np.argmin(E)]),ds[o[0]]
def loo(m,**kw):
    try: z=build(m)
    except Exception as e: return m,repr(e),[]
    if z is None or len(z.k)<3: return m,'few',[]
    o=[]
    for q in range(len(z.k)):
        if z.k[q][0] not in (0x1f0,0x1b8,0x248): continue
        for to2 in (1,0):
            n,d=go(z,(z.i if to2 else z.j)[q],to2,skip=(q,),**kw)
            T=(z.b if to2 else z.a); t=(z.j if to2 else z.i)[q]
            if n is None: o.append((to2,z.k[q][0],99,99,0)); continue
            # error, and that of simply going to the nearest anchor
            S=(z.D3 if to2 else z.D2)[:,(z.i if to2 else z.j)[q]].copy(); S[q]=np.inf; e=int(np.argmin(S)); u=1 if to2 else z.r; ax=[0,1] if to2 else [0,2]
            f=lambda a,b:float(np.linalg.norm((T.N[a]-T.N[b])[ax])*u)
            o.append((to2,z.k[q][0],f(n,t),f((z.j if to2 else z.i)[e],t),d*(z.r if to2 else 1)))
    return m,(z.r,tuple(z.g.round(2)),len(z.k)),o
def rep(R):
    for to2 in (1,0):
        for t in ('b0','b1','d','m'):
            v=np.array([x[2:] for m,_,o in R for x in o if x[0]==to2 and (('b%s'%('0' if m[5]=='0' else '1') if m[0]=='b' else m[0])==t)])
            if len(v): print('to 2D' if to2 else 'to 3D',t,len(v),'match %s'%np.percentile(v[:,0],[50,75,90]).round(1),'nearest %s'%np.percentile(v[:,1],[50,75,90]).round(1),'anchor away %.1f'%np.median(v[:,2]))
if __name__=='__main__':
    ms=sorted(m for m,o in pickle.load(open('anch.pkl','rb')).items() if o and m[-1]=='a' and m[0] in 'bdm' and walk.base(m,2) and walk.base(m,3)); print(len(ms)); st=int(sys.argv[1]) if len(sys.argv)>1 else 4
    with ProcessPoolExecutor(3) as ex: R=list(ex.map(loo,ms[::st]))
    print(collections.Counter(x[1] if isinstance(x[1],str) else 'ok' for x in R)); rep(R); pickle.dump(R,open(os.environ.get("OUT","loo.res"),'wb'))
    for m,i,o in R[:12]: print(m,i)
