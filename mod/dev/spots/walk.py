"""walkable graphs of a map in both modes.  3D nodes: x,y,z on a half-unit grid; 2D nodes: x,y,layer,floor,height,zone"""
import pk,struct,numpy as np,rcb,grid,ob,functools
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra,connected_components
from scipy.spatial import cKDTree
S=0.5
import pickle
_n,_r=pickle.load(open('maps.pkl','rb')); _I={}
for _i,_x in enumerate(_n): _I.setdefault(_x,_i)
F2,F3=5,6
def base(m,mode):
    """the map whose background this one uses: its own, else the one its row names, else the first variant's"""
    w=_r[_I[m]][F3 if mode==3 else F2]
    for n in (m,_n[w] if w<len(_n) else m,m[:-1]+'a'):
        if f'/{mode}d/bg/{n}.pack' in pk.IDX: return n
def raster(T,step):
    """points of the step grid inside every triangle (seen from above) with their height"""
    X=[];Z=[];Y=[]
    for a,b,c in T:
        lo=np.ceil(np.minimum(np.minimum(a,b),c)/step-1e-3).astype(int); hi=np.floor(np.maximum(np.maximum(a,b),c)/step+1e-3).astype(int)
        if hi[0]<lo[0] or hi[2]<lo[2]: continue
        if (hi[0]-lo[0]+1)*(hi[2]-lo[2]+1)>4e6: continue
        gx,gz=np.meshgrid(np.arange(lo[0],hi[0]+1),np.arange(lo[2],hi[2]+1)); gx=gx.ravel();gz=gz.ravel()
        d=(b[2]-c[2])*(a[0]-c[0])+(c[0]-b[0])*(a[2]-c[2])
        if abs(d)<1e-9: continue
        px=gx*step;pz=gz*step; u=((b[2]-c[2])*(px-c[0])+(c[0]-b[0])*(pz-c[2]))/d; v=((c[2]-a[2])*(px-c[0])+(a[0]-c[0])*(pz-c[2]))/d; w=1-u-v
        k=(u>=-1e-3)&(v>=-1e-3)&(w>=-1e-3)
        X.append(gx[k]);Z.append(gz[k]);Y.append((u*a[1]+v*b[1]+w*c[1])[k])
    if not X: return [np.zeros(0,int)]*2+[np.zeros(0)]
    return np.concatenate(X),np.concatenate(Z),np.concatenate(Y)
class G: pass
def g3(m):
    b=base(m,3)
    if not b: return None
    c=rcb.load(b,'chit')
    try: L=[struct.unpack_from('<3f',r[4],0x10) for r in ob.recs(3,m)[1] if r[0]==0x1b8]
    except Exception: L=[]
    def hit(p,T): h,_=rcb.heights(T,p[0],p[2]); return len(h) and np.abs(h-p[1]).min()<1
    if c is None or not len(c[0]) or not all(hit(p,c[0]) for p in L):
        e=rcb.load(b,'chit',True)
        if e is not None and (c is None or sum(map(bool,(hit(p,e[0]) for p in L)))>sum(map(bool,(hit(p,c[0]) for p in L)))): c=e
    if c is None or not len(c[0]): return None
    T=c[0].astype(float); n=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]); L=np.linalg.norm(n,axis=1); ok=L>1e-9; T=T[ok]; ny=np.abs(n[ok,1]/L[ok])
    x,z,y=raster(T[ny>.6],S)
    if not len(x): return None
    o=np.lexsort((y,z,x)); x,z,y=x[o],z[o],y[o]
    new=np.r_[True,(np.diff(x)!=0)|(np.diff(z)!=0)|(np.diff(y)>.35)]; # one node per level
    i=np.cumsum(new)-1; yy=np.zeros(i[-1]+1); np.maximum.at(yy,i,-1e9); yy[:]=-1e9; np.maximum.at(yy,i,y); x,z,y=x[new],z[new],yy
    # walls: points over the steep triangles
    W=T[ny<=.6]; P=[]
    for t in W:
        e=max(np.linalg.norm(t[1]-t[0]),np.linalg.norm(t[2]-t[0]),np.linalg.norm(t[2]-t[1])); k=min(int(e/.3)+2,400)
        a,b_=np.meshgrid(np.linspace(0,1,k),np.linspace(0,1,k)); q=a+b_<=1.0001; P.append(t[0]+a[q][:,None]*(t[1]-t[0])+b_[q][:,None]*(t[2]-t[0]))
    N=np.c_[x*S,y,z*S]
    if P:
        P=np.concatenate(P); P=np.unique(np.round(P*5).astype(int),axis=0)/5.
        # a wall point within .4 sideways and between knee and head
        near=np.zeros(len(N),bool)
        k2=cKDTree(P*[1,.4,1]); 
        d,_=k2.query((N+[0,1.1,0])*[1,.4,1],distance_upper_bound=.42); near=np.isfinite(d)
    else: near=np.zeros(len(N),bool)
    g=G(); g.free=~near; key={}
    from collections import defaultdict
    H=defaultdict(list)
    for j in np.flatnonzero(g.free): H[x[j],z[j]].append(j)
    I=[];J=[];C=[]
    for (a,b_),l in H.items():
        for dx,dz,w in ((1,0,1.),(0,1,1.),(1,1,1.414),(1,-1,1.414)):
            for j in H.get((a+dx,b_+dz),()):
                for i_ in l:
                    if abs(y[i_]-y[j])<=.6*w: I.append(i_);J.append(j);C.append(S*w)
    g.N=N; g.A=coo_matrix((C,(I,J)),shape=(len(N),)*2).tocsr(); g.A=g.A+g.A.T; g.comp=connected_components(g.A)[1]; g.tree=cKDTree(N*[1,2,1]); fr=np.flatnonzero(g.free); g.fr=fr; g.tf=cKDTree(N[fr]*[1,2,1]) if len(fr) else None
    return g
def g2(m):
    try: L=grid.load(m)
    except Exception: return None
    if not L: return None
    g=G(); N=[];I=[];J=[];C=[]; off=0; F=[]; S=[]
    for li,l in enumerate(L):
        for fi,f in enumerate(l):
            if not f['w']: continue
            a=f['a']; fr=(a&1)==0; ok=fr.copy(); ok[:,:-1]&=fr[:,1:]; ok[:,-1]=False      # the hero is two cells wide
            ys,xs=np.nonzero(ok); ids=-np.ones(ok.shape,int); ids[ys,xs]=np.arange(len(ys))+off; off+=len(ys)
            N.append(np.c_[xs+f['x'],ys+f['y'],np.full(len(xs),li),np.full(len(xs),fi),np.full(len(xs),f['H'])]); F.append((li,fi,f,ids))
            for u,v in ((ids[:,:-1],ids[:,1:]),(ids[:-1],ids[1:])):
                k=(u>=0)&(v>=0); I.append(u[k]);J.append(v[k]);C.append(np.ones(k.sum()))
    if not off: return None
    # from floor to floor over the marked cells: 0x20 = one up, 0x40 = one down.  Floors of height 100 are ladders and stairways
    # between the floor whose up marks and the floor whose down marks touch them
    def over(a,b,bit):
        """nodes of a on cells with the mark, and the nodes of b on the same cells"""
        x0=max(a[2]['x'],b[2]['x']);x1=min(a[2]['x']+a[2]['w'],b[2]['x']+b[2]['w']);y0=max(a[2]['y'],b[2]['y']);y1=min(a[2]['y']+a[2]['h'],b[2]['y']+b[2]['h'])
        if a[0]!=b[0] or a is b or x1<=x0 or y1<=y0: return None
        c=lambda A,t:t[y0-A[2]['y']:y1-A[2]['y'],x0-A[2]['x']:x1-A[2]['x']]
        u,v=c(a,a[3]),c(b,b[3]); k=(u>=0)&(v>=0)&((c(a,a[2]['a'])&bit)>0); return (u[k],v[k]) if k.any() else None
    def link(e): S.append(e); I.append(e[0]);J.append(e[1]);C.append(np.ones(len(e[0]))*.5)
    flat=[f for f in F if f[2]['H']!=100]; step=[f for f in F if f[2]['H']==100]
    for a in flat:
        for b in flat:
            for bit,dh in ((32,1),(64,-1)):
                e=over(a,b,bit) if b[2]['H']-a[2]['H']==dh else None
                if e: link(e)
    for s in step:
        low=[(f,e) for f in flat for e in [over(f,s,32)] if e]; high=[(f,e) for f in flat for e in [over(f,s,64)] if e]
        for f,e in low+high: link(e)
        for l,bit in ((high,32),(low,64)):
            for f,_ in l:
                e=over(s,f,bit)
                if e: link(e)
    n0=sum(map(len,I[:len(I)-len(S)])); I,J,C=map(np.concatenate,(I,J,C)); g.N=np.concatenate(N); n=len(g.N)
    # on a marked cell the hero always changes floor, so he never walks past it on the same one: directed steps
    m=np.zeros(n,bool); m[I[n0:]]=True; a,b=np.r_[I[:n0],J[:n0]],np.r_[J[:n0],I[:n0]]; k=~m[a]
    g.D=coo_matrix((np.ones(k.sum()+len(I)-n0),(np.r_[a[k],I[n0:]],np.r_[b[k],J[n0:]])),shape=(n,n)).tocsr()
    A=coo_matrix((C,(I,J)),shape=(n,n)).tocsr(); g.A=A.maximum(A.T); g.comp=connected_components(g.A)[1]; g.F=F
    g.edge=np.zeros(n,bool)               # nodes on the edge of their floor's grid: outside the walls, mostly
    for li,fi,f,ids in F: k=np.zeros(ids.shape,bool); k[0]=k[-1]=k[:,0]=k[:,-2:]=True; g.edge[ids[k&(ids>=0)]]=True
    g.at={}
    for j,(x,y,l,f,h) in enumerate(g.N.tolist()): g.at.setdefault((x,y,l),[]).append(j)
    return g
def near2(g,x,y,l=None,floor=None,r=3):
    for d in range(r+1):
        c=[j for a in range(-d,d+1) for b in range(-d,d+1) if max(abs(a),abs(b))==d for L in ([l] if l is not None else range(4)) for j in g.at.get((x+a,y+b,L),())]
        if floor is not None: c=[j for j in c if g.N[j,3]==floor] or c
        if c: return min(c,key=lambda j:abs(g.N[j,0]-x)+abs(g.N[j,1]-y))
def near3(g,p,r=1.6):
    if g.tf is None: return None
    d,i=g.tf.query(np.array(p)*[1,2,1]); return int(g.fr[i]) if d<=r else None
P3={0x240:0x48,0x248:0x50,0x1b8:0x10,0x2b8:0xc,0x3b8:0,0x1f0:0x20}
P2={0x120:0xc,0x128:0x1c,0xc0:0x10,0x188:0x10,0x308:0,0xd8:0x22}
def anchors(m):
    A=ob.recs(3,m)[1]; b={}
    for r in ob.recs(2,m)[1]: b.setdefault(r[3],r)
    o=[]
    for r in A:
        q=b.get(r[3])
        if q is None or r[0] not in P3 or q[0] not in P2: continue
        p=struct.unpack_from('<3f',r[4],P3[r[0]]); c=struct.unpack_from('<2h',q[4],P2[q[0]])
        fl=struct.unpack_from('<HB',q[4],0x1c) if q[0]==0xc0 else None
        if not any(p) or c==(0,0): continue
        o.append((r[0],p,c,fl,r[3],r[4],q[4]))
    return o
if __name__=='__main__':
    import sys,time
    for m in sys.argv[1:]:
        t=time.time(); a=g3(m);u=time.time(); b=g2(m); A=anchors(m); print(m,'3D nodes',len(a.N) if a else a,'%.1fs'%(u-t),'2D',len(b.N) if b else b,'%.1fs'%(time.time()-u))
        if a and b:
            n3=[near3(a,x[1]) for x in A]; n2=[near2(b,*x[2],*( (x[3][1],x[3][0]) if x[3] else ())) for x in A]
            import collections
            print('  anchors',len(A),'on 3D',sum(x is not None for x in n3),'on 2D',sum(x is not None for x in n2),'comps 3D',collections.Counter(int(a.comp[i]) for i in n3 if i is not None).most_common(5),'2D',collections.Counter(int(b.comp[i]) for i in n2 if i is not None).most_common(5))
