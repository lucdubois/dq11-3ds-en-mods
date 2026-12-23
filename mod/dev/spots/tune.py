import match,dualmap,pickle,walk,numpy as np,os,sys
from concurrent.futures import ProcessPoolExecutor
KW=[dict(wp=w,K=k,pw=p) for w,k,p in ((1,6,2),(3,6,2),(3,12,2),(10,6,2),(10,12,2),(30,12,2),(3,6,3),(10,6,3))]
def f(m):
    try: z=match.build(m)
    except Exception as e: return m,None
    if z is None: return m,None
    z.bad2=np.zeros(len(z.b.N),bool); out=np.full((len(KW),2,3),np.nan); rnd=np.random.RandomState(2)
    n3=np.flatnonzero(z.a.ok&np.isin(z.a.comp,z.a.comp[z.i])); s=rnd.choice(n3,min(25,len(n3)),False); Q=[q for q in range(len(z.k)) if z.k[q][0] in (0x1f0,0x1b8,0x248)]; Q=rnd.permutation(Q)[:12]; L=[]
    for kw in KW:
        e2=[];e3=[]
        if len(z.k)>=3:
            for q in Q:
                t,_=match.go(z,z.i[q],1,skip=(q,),**kw); e2.append(np.linalg.norm((z.b.N[t]-z.b.N[z.j[q]])[:2]) if t is not None else 99)
                t,_=match.go(z,z.j[q],0,skip=(q,),**kw); e3.append(np.linalg.norm((z.a.N[t]-z.a.N[z.i[q]])[[0,2]])*z.r if t is not None else 99)
        bk=[]
        for n in s:
            t,_=match.go(z,n,1,**kw); u,_=match.go(z,t,0,**kw) if t is not None else (None,0); bk.append(np.linalg.norm((z.a.N[n]-z.a.N[u])[[0,2]]) if u is not None else 99)
        L.append((e2,e3,bk))
    return m,(len(z.k),L)
if __name__=='__main__':
    ms=[m for m in sorted(m for m,o in pickle.load(open('anch.pkl','rb')).items() if o and m[-1]=='a' and m[0] in 'bdmf' and walk.base(m,2) and walk.base(m,3)) if not dualmap.load(m)][::3]; print(len(ms),'maps')
    with ProcessPoolExecutor(6) as ex: R=[r for _,r in ex.map(f,ms) if r]
    for i,kw in enumerate(KW):
        c=lambda j,few:np.concatenate([np.array(r[1][i][j],float) for r in R if (r[0]<4)==few or j<2]); P=lambda v:np.percentile(v,[50,75,90]).round(1)
        print(kw,'left-out: 2D',P(c(0,0)),'3D',P(c(1,0)),'| back (units) few anchors',P(c(2,True)),'many',P(c(2,False)))
