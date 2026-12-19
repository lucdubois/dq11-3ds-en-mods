"""ST=church python regs.py [buffer]: GPU register values through one frame's jobs. For each top-screen command list: which registers it writes
before its first draw, and what all registers hold when it ends. Used to see what state a list relies on from the lists before it."""
import sys,struct; sys.path.insert(0,'.')
from cs2 import *
fm=0x834090; b=int(sys.argv[1]) if len(sys.argv)>1 else 0
o=fm+0x20+b*0x4c; req=w(o+0x18); n=w(o+0x20)
phys=lambda a:a+0x10000000
def walk(p,end,cb,depth=0):
    J=walk.J
    while p<end:
        v,h=struct.unpack('<II',rd(p,8)); reg=h&0xffff; k=(h>>20)&0x7ff; inc=h>>31; mask=(h>>16)&0xf
        if reg>=0x300: print('BAD',hex(p)); return
        d=[v]+list(struct.unpack('<%dI'%k,rd(p+8,4*k))) if k else [v]
        for j,x in enumerate(d):
            r=reg+(j if inc else 0); cb(r,x,mask)
            if 0x238<=r<=0x23b: J[r-0x238]=x
            elif r==0x23c and depth<3:
                a=phys(J[2]<<3)
                if 0x30000000<=a<0x37000000: walk(a,a+(J[0]<<3),cb,depth+1)
        p+=(8+4*k+7)&~7
walk.J=[0]*4
jobs=[[w(req+0x1c*i+4*k) for k in range(7)] for i in range(n)]
if __name__=='__main__':
    state={}; 
    for i,q in enumerate(jobs):
        if q[0]!=1: print('JOB',i,{2:'clear',3:'copy to screen',4:'texture copy'}.get(q[0]),[hex(x) for x in q[1:]]); continue
        nx=q[1]+q[2]
        if q[3]&4:
            nxt=[x[1] for x in jobs[i+1:] if x[0]==1]; nx=nxt[0] if nxt else nx
        pre=set(); allw=set(); drawn=[0]
        def cb(r,x,mask):
            if r in(0x22e,0x22f) : drawn[0]+=1
            if r in(0x232,) and x==0xf: drawn[0]+=1
            if not drawn[0]: pre.add(r)
            allw.add(r); 
            old=state.get(r,0); mm=sum(0xff<<(8*t) for t in range(4) if mask>>t&1); state[r]=(old&~mm)|(x&mm)
        walk(q[1],nx,cb)
        print('JOB',i,'list',hex(q[1]),'flags',q[3],'draws',drawn[0],'writes before first draw:',len(pre),'all:',len(allw))
        print('   pre:',' '.join('%03x'%r for r in sorted(pre)))
        print('   later only:',' '.join('%03x'%r for r in sorted(allw-pre)))
        print('   state:',' '.join('%03x=%x'%(r,state[r]) for r in sorted(state) if r<0x200 and not 0x140<=r<0x1d0 or r in(0x229,0x244,0x242,0x24a,0x251,0x252,0x25e,0x2b9,0x2ba,0x2bb,0x2bc,0x2bd,0x200,0x201,0x202)))
        if drawn[0]==0 and len(allw)<8: continue
