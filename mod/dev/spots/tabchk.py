import pickle,numpy as np,walk,truth,dualmap,sys,collections
for f in sys.argv[1:]:
    R=[x for x in pickle.load(open(f,'rb')) if isinstance(x[2],dict)]; E=[]; C=[]; few=[]
    for k,ms,x in R:
        P=[p for p in x['pairs'] if len(p)<10 or p[9]==0]; own=x['own']; few.append((len(P),ms[0])); g=collections.defaultdict(list)
        for p in P: g[p[:3]].append(p[3:5])
        C+=[max(np.ptp([c[0] for c in v]),np.ptp([c[1] for c in v])) for v in g.values()]
        D=dualmap.load(ms[0])
        if D: T=truth.cell3(D,np.array([p[3:8] for p in P])); E+=np.linalg.norm((np.array([p[:3] for p in P])-T)[:,[0,2]],axis=1).tolist()
    C=np.array(C); print(f,'pairs',sum(n for n,_ in few),'| against the developers table: median/90/99/max',np.nanpercentile(E,[50,90,99,100]).round(1),'| cells of one 3D place spread >8:',(C>8).sum(),'>20:',(C>20).sum(),'| fewest',sorted(few)[:12])
