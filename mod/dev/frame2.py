import sys,struct,io,contextlib; sys.path.insert(0,'.')
from cs2 import *
def f24(x):
    x&=0xffffff
    return 0.0 if (x&0x7fffff)==0 else (-1)**(x>>23)*(1+(x&0xffff)/65536)*2.0**((x>>16&0x7f)-63)
def phys(a):  # GPU physical -> game VA
    return a-0x20000000+0x30000000
cm=w(w(w(0x7be300)+8)+0x74)
print('VIEW',fl(cm+0x100,12)); print('PROJ',fl(cm+0x160,16))
fm=0x834090
b=int(sys.argv[1]) if len(sys.argv)>1 else 0
o=fm+0x20+b*0x4c; req=w(o+0x18); n=w(o+0x20)
def run(p,end,depth=0):
    """walk commands; returns (draws, uploads)"""
    dr=0; ups=[]; idx=None; buf=[]; isf=0
    def flush():
        nonlocal buf
        if idx is None or not buf: return
        if isf: v=[struct.unpack('<f',struct.pack('<I',x))[0] for x in buf]; v=[v[i+3-j] for i in range(0,len(v)-3,4) for j in range(4)]
        else:
            v=[]
            for i in range(0,len(buf)-2,3):
                a,b_,c=buf[i:i+3]; v+= [f24(c),f24((c>>24)|((b_&0xffff)<<8)),f24((b_>>16)|((a&0xff)<<16)),f24(a>>8)]
        ups.append((dr,idx,[round(x,3) for x in v])); buf=[]
    while p<end:
        v,h=struct.unpack('<II',rd(p,8)); reg=h&0xffff; k=(h>>20)&0x7ff; inc=h>>31
        if reg>=0x300: ups.append((dr,'BAD',hex(p))); break
        d=[v]+list(struct.unpack('<%dI'%k,rd(p+8,4*k))) if k else [v]
        for j,x in enumerate(d):
            r=reg+(j if inc else 0)
            if r==0x2c0: flush(); idx=x&0xff; isf=x>>31
            elif 0x2c1<=r<=0x2c8: buf.append(x)
            elif r in(0x22e,0x22f): dr+=1
            elif r in(0x23c,0x23d) and depth<2:
                ch=r-0x23c; a=phys(J[2+ch]<<3); sz=J[ch]<<3
                if 0x30000000<=a<0x37000000 and ch==0:
                    flush(); dd,u=run(a,a+sz,depth+1); ups.extend((dr+q[0],)+tuple(q[1:])+('callee',) for q in u); dr+=dd
            elif 0x238<=r<=0x23b: J[r-0x238]=x
        p+=(8+4*k+7)&~7
    flush(); return dr,ups
J=[0]*4
from collections import Counter
for i in range(n):
    q=[w(req+0x1c*i+4*k) for k in range(7)]
    if q[0]!=1: print('REQ',i,{2:'FILL',3:'TRANSFER'}.get(q[0]),[hex(x) for x in q[1:]]); continue
    nx=q[1]+q[2]
    # flag 4 = list that continues through jumps: run to next request start
    if q[3]&4:
        nxt=[w(req+0x1c*j+4) for j in range(i+1,n) if w(req+0x1c*j)==1]; nx=nxt[0] if nxt else nx
    dr,u=run(q[1],nx)
    print('REQ',i,'LIST',hex(q[1]),'len',hex(nx-q[1]),'draws',dr,'uploads',len(u), 'regs',Counter(x[1] for x in u).most_common(12))
    for x in u:
        if x[1] in(86,90,0x56,0x5a) or (x[1] not in(0,3,25,11,23,22) and len(x[2])>=12 and x[1]!='BAD'): print('    draw',x[0],'c',x[1],x[2][:16],x[3:] )
    
