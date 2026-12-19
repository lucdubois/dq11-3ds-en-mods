"""A saved scene that was unwatchable on the console (look-at point 25 away, people 3 away): old and new shift, from the state's own depth buffer.
The bottom screen has overwritten the left 256 of 400 columns (it clears 256 x 512); they count as empty here."""
from st4 import *
import numpy as np
M=np.zeros((8,8),int)
for y in range(8):
    for x in range(8): M[y,x]=sum(((x>>i&1)<<(2*i))|((y>>i&1)<<(2*i+1)) for i in range(3))
raw=np.frombuffer(m,'<u4',512*400,LF-0x600000+0x300000).reshape(50,64,64)[:,:,M].transpose(0,2,1,3).reshape(400,512)
z=raw[:,:480:2].copy(); z[:256]=0                         # 480 -> 240 as drawn in 3D
pic=np.zeros((400,512),'<u4'); pic[:,:240]=z; buf=np.zeros((50,64,64),'<u4'); buf[:,:,M]=pic.reshape(50,8,64,8).transpose(0,2,1,3); buf=buf.tobytes()+bytes(0x100000)
r,_=run([buf]*16); d=(z[256:]&0xffffff)/16777215.; a=lambda D: 20*(1-D*d/0.3)
P=fl(w(w(w(0x7be300)+8)+0x74)+0xb0,6); L=math.dist(P[:3],P[3:]); L=min(L,40) if L>=1.5 else 4.0
for nm,D in (('before',.3*L),('now',r[-1])):
    s=a(D); print('   %-6s surface %.2f: shift from %+.1f to %+.1f px, %d%% of the picture in front of the text'%(nm,D,s.min(),s.max(),100*(s<-.05).mean()))
print('    frame by frame:',[round(x,2) for x in r[:10]])
ck('nothing in front of the text',(a(r[-1])<0).mean()<.001)
if a(.3*L).min()>=2: ck('was fine already: depth unchanged',abs(r[-1]-.3*L)<1e-4)
print('    quarter points of the shift: before',[round(float(x),1) for x in np.quantile(a(.3*L),[.05,.25,.5,.75,.95])],' now',[round(float(x),1) for x in np.quantile(a(r[-1]),[.05,.25,.5,.75,.95])])
print(ST,'%d/%d'%tuple(ok))
