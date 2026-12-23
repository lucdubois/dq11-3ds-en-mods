import ob,walk,struct,pickle,collections,pk
from concurrent.futures import ProcessPoolExecutor
names,rows=pickle.load(open('maps.pkl','rb'))
def one(m):
    r={}
    for mode,(lk,je,trg,door) in ((3,(0x1b8,0x68,0x240,0x248)),(2,(0xc0,0x50,0x120,0x128))):
        try: R=ob.recs(mode,m)[1]
        except Exception: r[mode]=None; continue
        L={};J=[]
        for k,st,l,t,b in R:
            if k==lk:
                if mode==3: L[b[0x28]]=(t,struct.unpack_from('<3f',b,0x10),struct.unpack_from('<3f',b,0x1c),l)
                else: L[b[0x19]]=(t,struct.unpack_from('<2h',b,0x10)+(b[0x1e],struct.unpack_from('<H',b,0x1c)[0]),b[0x18],l)
            elif k==je: J.append((t,)+struct.unpack_from('<HB',b,0xc if mode==3 else 0x10))
        r[mode]=(L,J)
    return m,r
if __name__=='__main__':
    ms=[n for n in names if f'/level2d/{n}.pack' in pk.IDX]
    with ProcessPoolExecutor(6) as ex: V=dict(ex.map(one,ms,chunksize=16))
    pickle.dump(V,open('link.pkl','wb')); ID={n:i for i,n in enumerate(names)}
    pairs=collections.Counter(); 
    for m,r in V.items():
        if not r[3] or not r[2]: continue
        a=collections.defaultdict(set);b=collections.defaultdict(set)
        for t,mm,l in r[3][1]: a[t].add((mm,l))
        for t,mm,l in r[2][1]: b[t].add((mm,l))
        for t in a.keys()&b.keys():
            if len(a[t])==1==len(b[t]):
                (x,),(y,)=a[t],b[t]
                if x[0]!=y[0] and x[0]<len(names) and y[0]<len(names): pairs[x,y]+=1
    print(len(pairs)); s=collections.defaultdict(set); s2=collections.defaultdict(set)
    for (x,y),n in pairs.items(): s[names[x[0]]].add(names[y[0]]); s2[names[y[0]]].add(names[x[0]])
    print({k:sorted(v) for k,v in sorted(s.items())}); print({k:len(v) for k,v in s2.items()})
    pickle.dump(pairs,open('pairs.pkl','wb'))
    one3=[m for m,r in V.items() if m[-1]=='a' and r[3] and r[3][0] and walk.base(m,3) and not walk.base(m,2)]; one2=[m for m,r in V.items() if m[-1]=='a' and r[2] and r[2][0] and walk.base(m,2) and not walk.base(m,3)]
    print('3D only',len(one3),[m for m in one3 if m not in s]); print('2D only',len(one2),[m for m in one2 if m not in s2])
