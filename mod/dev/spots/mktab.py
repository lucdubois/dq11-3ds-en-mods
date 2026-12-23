"""all maps -> pairs (3D position, 2D cell/layer/floor/height), tab.pkl"""
import walk,match,dualmap,truth,pickle,numpy as np,collections,hashlib,pk,sys,time
from concurrent.futures import ProcessPoolExecutor
names,rows=pickle.load(open('maps.pkl','rb'))
def key(m):
    b3,b2=walk.base(m,3),walk.base(m,2)
    if not b3 or not b2 or f'/level2d/{m}.pack' not in pk.IDX: return None
    try: g=dict(pk.files(pk.pack(f'/level2d/{m}.pack'))).get('leveldmap.bxon'); a=walk.anchors(m)
    except Exception: return None
    return b3,b2,hashlib.md5(g or b'').hexdigest()
def attr(b):
    o=np.zeros(len(b.N),int)
    for li,fi,f,ids in b.F: k=ids>=0; o[ids[k]]=f['a'][k]|np.roll(f['a'],-1,1)[k]|(128 if f['H']==100 else 0)       # 128: on a ladder
    return o
def greedy(P,sp):
    """a subset with about sp between neighbours: one point per box, nearest its middle"""
    q=np.floor(P/sp).astype(int); d=np.abs(P/sp-q-.5).sum(1); o=np.lexsort((d,)+tuple(q.T)); q=q[o]; n=np.r_[True,np.any(np.diff(q,axis=0)!=0,axis=1)]; return o[n]
def one(a):
    k,ms,sp=a; t=time.time()
    try: z=match.build(ms[0],ms)
    except Exception as e: return k,ms,repr(e)
    if z is None: return k,ms,'none'
    a,b=z.a,z.b; at=attr(b); out={}
    z.bad2=(at!=0)
    r=z.r; c3=np.unique(a.comp[z.i]); c2=np.unique(b.comp[z.j])
    def add(i,j,way=0):                        # way: 0 = both, 1 = only from 3D, 2 = only from 2D
        x=a.N[i]; y=b.N[j]; p=(round(float(x[0]),2),round(float(x[1]),2),round(float(x[2]),2),*map(int,y)); w=out.get(p); out[p]=way if w is None or w==way else 0
    from scipy.spatial import cKDTree
    off=lambda n,t,g,k:float(np.linalg.norm((g.N[n]-g.N[t])[k]))
    D=dualmap.load(ms[0])
    if D:                                      # the developers' own table
        T=truth.cell3(D,b.N); n2=np.flatnonzero(b.ok&(at==0)); s2=n2[greedy(b.N[n2][:,:4]*[1,1,99,99],3.)]; s2=s2[np.abs(T[s2]).sum(1)>0]
        fr=a.fr; tx=cKDTree(a.N[fr][:,[0,2]])       # their heights are those of a flat floor: go by the plan, then the nearest storey
        for n,near in zip(s2,tx.query_ball_point(T[s2][:,[0,2]],.75)):
            if not near: continue
            dy=np.abs(a.N[fr[near],1]-T[n,1]); e=np.linalg.norm(a.N[fr[near]][:,[0,2]]-T[n,[0,2]],axis=1); q=int(np.argmin(dy+.5*e))
            if dy[q]<2.6 or np.ptp(a.N[fr[near],1])<1.2: add(fr[near[q]],n)
    memo={}
    def go(n,to2):
        if (n,to2) not in memo: memo[n,to2]=match.go(z,n,to2,wp=10.,K=12)[0]
        return memo[n,to2]
    if len(out)<8 or D and len(out)<.5*len(s2):    # no table, or one that doesn't fit the ground
        D=[]; out.clear()
        for i,j,kk in zip(z.i,z.j,z.k):
            if kk[0] in (0x1b8,0x248) and at[j]==0: add(i,j)
        n3=np.flatnonzero(a.ok&np.isin(a.comp,c3)); s3=n3[greedy(a.N[n3]*[1,.5,1],sp)]
        for n in s3:                           # kept only if the way back ends near the start: places the other mode doesn't have go to their neighbours
            t2=go(n,1)
            if t2 is None: continue
            t3=go(t2,0)
            if t3 is not None and off(n,t3,a,[0,2])<=4: add(n,t2)
        n2=np.flatnonzero(b.ok&np.isin(b.comp,c2)); s2=n2[greedy(b.N[n2][:,:4]*[1,1,99,99],4.)]
        have=cKDTree(np.array([o[3:7] for o in out])*[1,1,99,99]); d,_=have.query(b.N[s2][:,:4]*[1,1,99,99])
        for n in s2[d>2.5]:
            if at[n]: continue
            t3=go(n,0)
            if t3 is None: continue
            t2=go(t3,1)
            if t2 is not None and b.N[t2,2]==b.N[n,2] and off(n,t2,b,[0,1])<=6: add(t3,n)
    # places the other mode doesn't have: the best answer there is, but never the way back
    fill=lambda S,N,k,way,m:S[(cKDTree(np.array([[p[i] for i in k] for p,w in out.items() if w in(0,way)])*m).query(N[S][:,range(len(k))]*m)[0]>3.5)] if out else S
    n3=np.flatnonzero(a.ok&np.isin(a.comp,c3)); n2=np.flatnonzero(b.ok&(at==0)&np.isin(b.comp,c2))
    for n in fill(n3[greedy(a.N[n3]*[1,.5,1],sp+1)],a.N,(0,1,2),1,[1,2,1]):
        q=go(n,1)
        if q is not None: add(n,q,1)
    for n in fill(n2[greedy(b.N[n2][:,:4]*[1,1,99,99],5.)],b.N,(3,4,5,6),2,[.6,.6,99,99]):
        q=go(n,0)
        if q is not None: add(q,n,2)
    # several 3D places on one cell: mark the one to go back to
    cells=collections.defaultdict(list); best=set(); ix={}
    for p,w in out.items():
        if w==0: cells[p[3:8]].append(p)
    for c,ps in cells.items():
        if len(ps)==1: best.add(ps[0]); continue
        j=[j for j in b.at.get(c[:3],()) if b.N[j,3]==c[3]]; t3=match.go(z,j[0],0,wp=10.,K=12)[0] if j else None
        q=a.N[t3] if t3 is not None else np.mean([p[:3] for p in ps],0); best.add(min(ps,key=lambda p:sum((u-v)**2 for u,v in zip(p[:3],q))))
    return k,ms,dict(pairs=[p+(int(p in best),w) for p,w in out.items()],r=z.r,n=len(z.k),t=time.time()-t,own=bool(D))
if __name__=='__main__':
    sp=2.; t0=time.time()
    ms=[n for n,r in zip(names,rows) if n[0]!='p' and not r[11]&0x600 and f'/level2d/{n}.pack' in pk.IDX]
    G=collections.defaultdict(list)
    with ProcessPoolExecutor(7) as ex:
        for m,k in zip(ms,ex.map(key,ms,chunksize=8)):
            if k: G[k].append(m)
        print(len(ms),'maps',sum(map(len,G.values())),'with both modes, groups',len(G),'%.0fs'%(time.time()-t0))
        J=[(k,v,sp) for k,v in sorted(G.items(),key=lambda q:-pk.IDX.get(f'/3d/bg/{q[0][0]}.pack',(0,0))[1])][::int(sys.argv[1]) if len(sys.argv)>1 else 1]
        R=list(ex.map(one,J))
    if len(sys.argv)<2: pickle.dump(R,open('tab.pkl','wb')); ok=[x for x in R if isinstance(x[2],dict)]
    print('%.0fs'%(time.time()-t0),'ok',len(ok),'pairs',sum(len(x[2]['pairs']) for x in ok),collections.Counter(x[2][:60] for x in R if not isinstance(x[2],dict)))
    print('slowest',sorted((round(x[2]['t'],1),x[1][0]) for x in ok)[-4:]); print('own table',sum(x[2]['own'] for x in ok))
    print([(x[1],x[2]) for x in R if not isinstance(x[2],dict)][:20])
