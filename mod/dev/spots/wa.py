"""anchors of the world map: places both the 2D world map (w001) and a 3D field have, from the way out of every town, cave and camp"""
import pickle,collections,walk,cut,numpy as np
names,rows=pickle.load(open('maps.pkl','rb')); V=pickle.load(open('link.pkl','rb')); ID={}
for i,n in enumerate(names): ID.setdefault(n,i)
pairs=pickle.load(open('pairs.pkl','rb')); W='w001_001a'
def pos(mode,m,l): return tuple(V[m][mode][0][l][1])
OUT=set()
for (x,y),n in pairs.items():                       # the same exit in both modes
    if names[y[0]]==W and names[x[0]][0]=='f':
        try: OUT.add((names[x[0]],pos(3,names[x[0]],x[1]),pos(2,W,y[1])[:2],'pair'))
        except Exception as e: pass
A=collections.defaultdict(set);B=collections.defaultdict(set)
for m,r in V.items():
    if m[-1]!='a' or m[0]=='x': continue
    if r[2]:
        for t,mm,l in r[2][1]:
            if mm<len(names) and names[mm]==W and l in V[W][2][0]: A[m].add(pos(2,W,l)[:2])
    if r[3]:
        for t,mm,l in r[3][1]:
            if mm<len(names) and names[mm][0]=='f' and V.get(names[mm]) and V[names[mm]][3] and l in V[names[mm]][3][0]: B[m].add((names[mm],pos(3,names[mm],l)))
for m in A:
    if len(A[m])==1 and len(B.get(m,()))==1: (c,),((f,p),)=A[m],B[m]; OUT.add((f,p,c,m))
    elif m in B: print('several',m,sorted(A[m]),sorted(B[m]))
OUT.add(('f004_001a',(124.0,-3.8,75.8),(404,407),'b016')); 
if __name__=='__main__':
    g=walk.g2(W); print(len(g.N),'cells',collections.Counter(map(tuple,g.N[:,2:].tolist()))); g=(cut.cut(g,2,(W,)) or g); print('reachable',g.ok.sum(),[ (c,n) for c,n in collections.Counter(g.comp[g.ok].tolist()).most_common(40)])
    seen=set()
    for f,p,c,m in sorted(OUT,key=lambda q:(q[0],q[2])):
        j=walk.near2(g,*c); 
        if (f,c) in seen: continue
        seen.add((f,c)); print(f,[round(v,1) for v in p],c,m,'comp',None if j is None else int(g.comp[j]),'2D has it too' if f'/2d/bg/{f}.pack' in walk.pk.IDX else '')
