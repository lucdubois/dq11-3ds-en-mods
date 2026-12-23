import pickle,numpy as np,wg,collections
from PIL import Image
W=pickle.load(open('world.pkl','rb')); a=wg.load('w001_001a'); im=np.zeros(a.shape+(3,),'u1'); im[a==3]=60; im[a==8]=(10,20,50)
j=[]
for f in sorted({o[0] for o in W}):
    v=[o for o in W if o[0]==f and o[3]==2]; P=np.array([o[1] for o in v]); C=np.array([o[2] for o in v]); al=np.array([o[1] for o in W if o[0]==f and o[3]==1]); lo,hi=al.min(0),al.max(0); u=(P-lo)/(hi-lo+1e-6)
    for (x,y),q in zip(C,u): im[y-1:y+2,x-1:x+2]=(60+195*q[0],60+195*q[2],200*(1-q[0]))
    from scipy.spatial import cKDTree
    d,i=cKDTree(C).query(C,k=5); e=np.linalg.norm(P[i[:,1:]]-P[:,None],axis=2); size=np.linalg.norm((hi-lo)[[0,2]]); used=len({(int(p[0]//12),int(p[2]//12)) for p in P})/len({(int(p[0]//12),int(p[2]//12)) for p in al})
    print(f,'field %.0f units, step between neighbours median %.1f 90%% %.1f 99%% %.0f, share of the field reached %.0f%%'%(size,*np.percentile(e,[50,90,99]),100*used))
Image.fromarray(im).resize((1520,1240),0).crop((0,0,1300,1080)).save('wpic.png')
