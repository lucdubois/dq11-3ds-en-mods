"""tab.pkl + pairs.pkl + link.pkl -> spots.bin (read by plugin/Sources/switch.hpp)
header: 'SPT1', n ids, n groups, n floors, n spots, n links;  ids: u16 group per map id (0xffff none, 0xc000 + id: use the links of that map);  groups: s16 x0,z0 (half units), y0 (1/8), cx0, cy0, u16 first floor, u32 first spot, u16 count, u16 0
floors: s8 layer, u8 floor, s16 height;  spots: u64 x11 z11 y11 cx10 cy10 f6, 1 = the 3D place to take from this cell, 2 = 0 both ways, 1 only from 3D, 2 only from 2D (low bits first);  links: u16 from, u8 from 3D, u8 255, or 254 = one of many close-set places, s16 a[3]; u16 to; s16 b[3]   (3D = x,y,z in 1/16... /8 units; 2D = cx,cy,floor index)"""
import pickle,numpy as np,struct,collections,walk
names,rows=pickle.load(open('maps.pkl','rb')); ID={n:i for i,n in enumerate(names)}
R=[x for x in pickle.load(open('tab.pkl','rb')) if isinstance(x[2],dict) and x[2]['pairs']]
group=[0xffff]*len(names); floors=[]; G=[]; S=[]; pos={}
def floor(t,lo):
    t=tuple(t)
    if t not in floors[lo:]: floors.append(t)
    return floors.index(t,lo)-lo
for k,ms,x in sorted(R,key=lambda x:ID[x[1][0]]):
    P=np.array(x['pairs']); X=np.round(P[:,0]*2).astype(int); Y=np.ceil(P[:,1]*8).astype(int); Z=np.round(P[:,2]*2).astype(int); C=P[:,3:8].astype(int); lo=len(floors)
    o=[v.min() for v in (X,Z,Y,C[:,0],C[:,1])]; fl=[floor((l,f,h),lo) for l,f,h in C[:,2:]]; first=len(S)
    q=np.c_[X-o[0],Z-o[1],Y-o[2],C[:,0]-o[3],C[:,1]-o[4],fl]; assert (q>=0).all() and (q.max(0)<[2048,2048,2048,1024,1024,64]).all(),(ms,q.max(0))
    v=sorted({int(a)|int(b)<<11|int(c)<<22|int(d)<<33|int(e)<<43|int(f)<<53|int(g)<<59|int(w)<<60 for (a,b,c,d,e,f),g,w in zip(q,P[:,8],P[:,9])}); S+=v
    G.append(struct.pack('<5hHIHH',*o,lo,first,len(v),0)); 
    for m in ms: group[ID[m]]=len(G)-1; pos[m]=P
for i,n in enumerate(names):                    # story variants without a table of their own
    if group[i]==0xffff and n[-1]!='a' and n[0] not in 'pvc': a=ID.get(n[:-1]+'a'); group[i]=group[a] if a is not None and walk.base(n,3)==walk.base(names[a],3) else 0xffff
# ---- places that exist in one mode only
V=pickle.load(open('link.pkl','rb')); pairs=pickle.load(open('pairs.pkl','rb')); L={}
def at(mode,m,l):
    try: x=V[m][mode][0][l]
    except (KeyError,TypeError,IndexError): return None
    return tuple(x[1])
def side(mode,p,m):
    if mode==3: return (round(p[0]*8),int(np.ceil(p[1]*8)),round(p[2]*8))
    h=0
    g=walk.g2(m); j=walk.near2(g,p[0],p[1],p[2],p[3]) if g else None
    if g is not None and j is None: return None
    n=g.N[j] if g else (p[0],p[1],p[2],p[3],0); t=(int(n[2]),int(n[3]),int(n[4]))
    if t not in floors: floors.append(t)
    return (int(n[0]),int(n[1]),floors.index(t))
def add(m3,p3,m2,p2,ways,why,l3=255,l2=255):
    a,b=side(3,p3,m3),side(2,p2,m2)
    if a is None or b is None: return
    if 1 in ways: L.setdefault((ID[m3],1)+a,(ID[m2],)+b+(l2,))
    if 0 in ways: L.setdefault((ID[m2],0)+b,(ID[m3],)+a+(l3,))
    src[why]+=1
src=collections.Counter(); have=lambda m:group[ID[m]]!=0xffff
near={3:collections.defaultdict(list),2:collections.defaultdict(list)}       # single-mode map -> (its position, other map, position there)
for (x,y) in pairs:
    m3,m2=names[x[0]],names[y[0]]; p3,p2=at(3,m3,x[1]),at(2,m2,y[1])
    if p3 is None or p2 is None or m3[0] in 'pvc' or m2[0] in 'pvc': continue
    w=[k for k,m in ((1,m3),(0,m2)) if not have(m)]
    if w: add(m3,p3,m2,p2,w,'exits',x[1],y[1])
    if not have(m3): near[3][m3].append((p3,m2,p2))
    if not have(m2): near[2][m2].append((p2,m3,p3))
J={mode:collections.defaultdict(lambda:collections.defaultdict(set)) for mode in (3,2)}
for m,r in V.items():
    for mode in (3,2):
        if r[mode]:
            for t,mm,l in r[mode][1]:
                if mm<len(names): J[mode][m][names[mm]].add(l)
def other(mode,m,l):
    """the place in the other mode that goes with locator l of map m"""
    p=at(mode,m,l)
    if p is None: return None
    if have(m):
        P=pos.get(m)
        if P is None: P=pos.get(m[:-1]+'a')
        if P is None: return None
        if mode==3: q=P[np.argmin(((P[:,:3]-p)**2*[1,4,1]).sum(1))]; return m,tuple(int(v) for v in q[3:7])
        q=P[np.argmin(((P[:,3:5]-p[:2])**2).sum(1)+1e4*(P[:,5]!=p[2])+1e2*(P[:,6]!=p[3]))]; return m,tuple(map(float,q[:3]))
    n=near[mode].get(m)
    if not n: return None
    q=min(n,key=lambda q:sum((a-b)**2 for a,b in zip(q[0][:3] if mode==3 else q[0][:2],p))); return q[1],q[2]
for hop in range(4):
    new=[]
    for mode in (3,2):
        for m,r in V.items():
            if m[0] in 'pvc' or not r[mode] or have(m) or near[mode].get(m) or not walk.base(m,mode) or m[-1]!='a': continue
            for mm,out in J[mode][m].items():
                back=sorted(J[mode].get(mm,{}).get(m,())); out=sorted(out)
                for i,l in enumerate(back):
                    p=at(mode,m,l); t=other(mode,mm,out[min(i,len(out)-1)])
                    if p is not None and t: new.append((mode,m,p,t))
    for mode,m,p,t in new:
        near[mode][m].append((p,)+t)
        if mode==3: add(m,p,t[0],t[1],[1],'hop%d'%hop)
        else: add(t[0],t[1],m,p,[0],'hop%d'%hop)
# ---- the 2D world map and the 3D fields (worldtab.py): close-set places instead of the entrances only.  Locator 254 marks them
W=pickle.load(open('world.pkl','rb')); w0=ID['w001_001a']; L={k:v[:-1]+(255,) for k,v in L.items() if k[0]!=w0}
one2={m for m in {o[0] for o in W} if have(m) and m!='f012_001a'}          # these have a 2D map of their own (that of f012_001a is only a tunnel)
for i in {ID[o[0]] for o in W if o[0] not in one2}: L={k:v for k,v in L.items() if k[:2]!=(i,1)}
if (0,0,0) not in floors: floors.append((0,0,0))
z=floors.index((0,0,0))
for m,p,c,way in W:
    a=(round(p[0]*8),int(np.ceil(p[1]*8)),round(p[2]*8)); b=c+(z,)
    if way==2: L[(w0,0)+b]=(ID[m],)+a+(254,)
    elif m not in one2: L[(ID[m],1)+a]=(w0,)+b+(254,)
from_={k[0] for k in L}
for i,n in enumerate(names):                    # variants share the links of the first: 0xc000 + its number
    if n[-1]!='a' and group[i]==0xffff and n[0] not in 'pvc' and ID.get(n[:-1]+'a') in from_ and i not in from_: group[i]=0xc000+ID[n[:-1]+'a']
links=sorted((k,v) for k,v in L.items())
b=struct.pack('<4s5I',b'SPT1',len(group),len(G),len(floors),len(S),len(links))+struct.pack('<%dH'%len(group),*group)
b+=b'\0'*(-len(b)%4)+b''.join(G)+b''.join(struct.pack('<bBh',l,f,h) for l,f,h in floors); b+=b'\0'*(-len(b)%8)+struct.pack('<%dQ'%len(S),*S)
b+=b''.join(struct.pack('<HBB3hH3h',k[0],k[1],v[4],*k[2:],*v[:4]) for k,v in links); open('spots.bin','wb').write(b)
print(len(b),'bytes',len(G),'groups',len(floors),'floors',len(S),'spots',len(links),'links',src)
no=lambda mode:[m for m,r in V.items() if m[-1]=='a' and m[0] not in 'pvc' and r[mode] and r[mode][0] and not have(m) and walk.base(m,mode) and not any(k[0]==ID[m] and k[1]==(mode==3) for k in L)]
print('no way out of, 3D:',no(3)); print('2D:',no(2))
