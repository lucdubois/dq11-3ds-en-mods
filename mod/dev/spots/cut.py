"""cut the walk graphs where the game takes you to another map, and keep only the parts the hero can be in"""
import ob,ar,struct,numpy as np
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from scipy.sparse import diags
def exits(mode,m):
    try: d,o=ar.shapes(mode,m)
    except Exception: return []
    J={r[3] for r in ob.recs(mode,m)[1] if r[0]==(0x68 if mode==3 else 0x50)}; out=[]
    for t,l,s in o:
        S=dict((k,(c,p)) for k,c,p in s); A=S.get(0x18 if mode==3 else 0x10)
        if not A or not any(struct.unpack_from('<I',d,A[1]+4*i)[0]&0x7fffffff in J for i in range(A[0])): continue
        if 0 in S:
            c,p=S[0]
            for i in range(c):
                if mode==3: f=struct.unpack_from('<17f',d,p+0x44*i); out.append(('box',f[0:3],f[7],f[12:15]))
                else: out.append(('box',)+struct.unpack_from('<4h',d,p+0x10*i))
        if mode==3 and 8 in S:
            c,p=S[8]
            for i in range(c): f=struct.unpack_from('<9f',d,p+0x24*i); out.append(('cyl',f[0:3],f[6],f[7]))
    return out
def inside3(N,e,pad):
    if e[0]=='cyl': return (np.hypot(N[:,0]-e[1][0],N[:,2]-e[1][2])<=e[2]+pad)&(N[:,1]>e[1][1]-1.5)&(N[:,1]<e[1][1]+e[3]+.5)
    dx=N[:,0]-e[1][0]; dz=N[:,2]-e[1][2]; c,s=np.cos(e[2]),np.sin(e[2]); x=dx*c-dz*s; z=dx*s+dz*c; w,h,q=e[3]
    return (np.abs(x)<=w/2+pad)&(np.abs(z)<=q/2+pad)&(np.abs(N[:,1]-e[1][1])<=h/2+.7)
def cut(g,mode,ms):
    """ms: maps that share this ground"""
    ms=list(dict.fromkeys(ms)); E=list(dict.fromkeys(e for m in ms for e in exits(mode,m)))
    N=g.N; bad=np.zeros(len(N),bool)
    for e in E:
        if mode==3: bad|=inside3(N,e,.35)
        else: bad|=(N[:,0]+1>=e[1])&(N[:,0]<e[1]+e[3])&(N[:,1]>=e[2])&(N[:,1]<e[2]+e[4])
    if mode==3:
        bad|=~g.free; q=np.round(N[:,[0,2]]*2).astype(int); o=np.lexsort((N[:,1],q[:,1],q[:,0])); dy=np.diff(N[o,1])     # no headroom
        bad[o[:-1][(np.diff(q[o],axis=0)==0).all(1)&(dy>.3)&(dy<1.5)]]=True
    k=diags((~bad).astype(float)); g.A=(k@g.A@k).tocsr(); g.A.eliminate_zeros(); g.comp=connected_components(g.A)[1]
    if mode==2: return reach2(g,ms,bad,k,E)
    # arrival points and people
    seeds=set(); big=np.bincount(g.comp); ok=np.flatnonzero(~bad)
    if not len(ok): g.ok=~bad; return g
    t=cKDTree((N[ok]*[1,2,1]) if mode==3 else N[ok][:,:2].astype(float))
    for m in ms:
        for r in ob.recs(mode,m)[1]:
            loc=r[0]==(0x1b8 if mode==3 else 0xc0); npc=r[0]==(0x1f0 if mode==3 else 0xd8)
            if not(loc or npc): continue
            if mode==3: p=np.array(struct.unpack_from('<3f',r[4],0x10 if loc else 0x20))
            else: p=np.array(struct.unpack_from('<2h',r[4],0x10 if loc else 0x22),float)
            if not p.any(): continue
            if mode==3:
                d,i=t.query(p*[1,2,1]); I=[i] if d<1.6 else []
            else:
                I=t.query_ball_point(p,1.5)
                if loc: q=[i for i in I if N[ok[i],2]==r[4][0x1e] and N[ok[i],3]==struct.unpack_from('<H',r[4],0x1c)[0]]; I=q or I
                I=sorted(I,key=lambda i:((N[ok[i],:2]-p)**2).sum())[:1]
            for i in I:
                c=int(g.comp[ok[i]])
                if loc or big[c]>=(60 if mode==3 else 40): seeds.add(c)
    g.ok=~bad&np.isin(g.comp,list(seeds)); fr=np.flatnonzero(g.ok)
    if mode==3: g.fr=fr; g.tf=cKDTree(N[fr]*[1,2,1]) if len(fr) else None
    else:
        g.at={}
        for j in fr.tolist(): x,y,l=N[j,:3].tolist(); g.at.setdefault((x,y,l),[]).append(j)
    g.exits=E; return g

def outside(g,seeds,w=5):
    """ground outside the walls: what a body w cells wide reaches from the edge of the grid (it doesn't fit through small gaps)"""
    from scipy.ndimage import binary_erosion,binary_dilation,label
    o=np.zeros(len(g.N),bool)
    for li,fi,f,ids in g.F:
        if min(ids.shape)<3*w: continue
        fr=ids>=0; big=binary_erosion(fr,np.ones((w,w)),border_value=1); l,n=label(big); e=np.unique(np.r_[l[0],l[-1],l[:,0],l[:,-3]]); sd=np.zeros(ids.shape,bool); j=[x for x in seeds if g.N[x,2]==li and g.N[x,3]==fi]
        for y,x in ((g.N[q,1]-f['y'],g.N[q,0]-f['x']) for q in j): sd[y,x]=True
        for q in e[e>0]:
            z=binary_dilation(l==q,np.ones((w,w)))&fr
            if z.sum()>=60 and not (sd&z).any(): o[ids[z]]=True
    return o
def reach2(g,ms,bad,k,E,gaps=False):
    from scipy.sparse.csgraph import breadth_first_order
    N=g.N; D=(k@g.D@k).tocsr(); D.eliminate_zeros(); ok=np.zeros(len(N),bool); locs=[];npcs=[]
    for m in ms:
        for r in ob.recs(2,m)[1]:
            if r[0]==0xc0: locs.append(struct.unpack_from('<2h',r[4],0x10)+(r[4][0x1e],struct.unpack_from('<H',r[4],0x1c)[0],r[4][0x18]))
            elif r[0]==0xd8: npcs.append(struct.unpack_from('<2h',r[4],0x22))
    sj=[j for x,y,l,f,_ in dict.fromkeys(locs) for j in g.at.get((x,y,l),()) if N[j,3]==f]; bad=bad|(outside(g,sj) if gaps else False); k=diags((~bad).astype(float)); D=(k@g.D@k).tocsr(); D.eliminate_zeros()
    def go(j):
        o=breadth_first_order(D,j,return_predecessors=False)
        return o
    for x,y,l,f,d in dict.fromkeys(locs):
        for t in [d]+[0,2,4,6]:                # arriving on the exit itself (stairs): step off it, first the way the hero looks
            dx,dy={0:(0,-1),2:(1,0),4:(0,1),6:(-1,0)}.get(t,(0,0)); J=[]
            for s in range(6):
                q=[j for j in g.at.get((x+dx*s,y+dy*s,l),()) if N[j,3]==f]
                if not q: break
                if not bad[q[0]]: J=q; break
            if J: break
        for j in J:
            if not ok[j]: ok[go(j)]=True
    for x,y in dict.fromkeys(npcs):           # people in places without an arrival point
        J=[j for l in range(4) for j in g.at.get((x,y,l),()) if not bad[j]]
        if J and not ok[J].any():
            o=go(J[-1])
            if 40<=len(o): e=g.edge[o].sum(); ok[o]=ok[o]|(e<=12)
    if not gaps and g.edge[ok].sum()>180:
        import dualmap
        if not dualmap.load(ms[0]): return reach2(g,ms,bad,k,E,True)
    g.ok=ok; q=diags(ok.astype(float)); g.A=(q@g.A@q).tocsr(); g.A.eliminate_zeros(); g.comp=connected_components(g.A)[1]; g.at={}
    for j in np.flatnonzero(ok).tolist(): x,y,l=N[j,:3].tolist(); g.at.setdefault((x,y,l),[]).append(j)
    g.exits=E; return g
