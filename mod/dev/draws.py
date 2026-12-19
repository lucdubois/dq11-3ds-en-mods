"""ST=busy python draws.py: every draw of the top screen's 3D lists with its vertex count and where it is (shader constant c0-c2 = model to
view space, translation in the 4th column; stored w,z,y,x). Prints vertices by distance from the camera."""
import sys,struct; sys.path.insert(0,'.')
from cs2 import *
import regs
out=[]; st={'idx':None,'buf':[],'c0':None,'n':0,'job':0}
def flush():
    if st['idx'] is not None and st['buf']:
        v=[struct.unpack('<f',struct.pack('<I',x))[0] for x in st['buf']]
        base=st['idx']
        for i in range(0,len(v)-3,4):
            if base+i//4<3:
                st.setdefault('m',{})[base+i//4]=v[i:i+4][::-1]
    st['buf']=[]
def cb(r,x,mask):
    if r==0x2c0: flush(); st['idx']=x&0xff if x>>31 else None
    elif 0x2c1<=r<=0x2c8: st['buf'].append(x)
    elif r==0x228: st['n']=x
    elif r in(0x22e,0x22f):
        flush(); m=st.get('m',{}); out.append((st['job'],st['n'],[m.get(i,[0,0,0,0])[3] for i in range(3)],r))
top=[i for i,q in enumerate(regs.jobs) if q[0]==3][0]
for i,q in enumerate(regs.jobs[:top]):
    if q[0]!=1 or not q[3]&4: continue
    nx=[x[1] for x in regs.jobs[i+1:] if x[0]==1][0]; st['job']=i; regs.walk(q[1],nx,cb)
if __name__=='__main__':
    print('draws',len(out),'vertices',sum(o[1] for o in out))
    for o in out[:14]: print(o[0],o[1],[round(x,2) for x in o[2]],hex(o[3]))
    import math
    d=[(math.sqrt(sum(x*x for x in o[2])),-o[2][2],o[1]) for o in out]
    for lim in (5,10,15,20,30,40,60,100,1e9): print('origin within %5g: draws %3d vertices %6d'%(lim,sum(1 for x in d if x[0]<=lim),sum(x[2] for x in d if x[0]<=lim)))
