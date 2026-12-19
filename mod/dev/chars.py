import struct,regs,collections,math,sys
from cs2 import *
def scan(jobi):
    q=regs.jobs[jobi]; base=q[1]; nx=[x[1] for x in regs.jobs[jobi+1:] if x[0]==1][0]
    p=base; st={}; draws=[]; idx=None
    def callee(a,sz):
        pp=a; r=[]
        if not 0x30000000<=a<0x37000000: return r
        while pp<a+sz:
            v,h=struct.unpack('<II',rd(pp,8)); k=(h>>20)&0x7ff; r.append((h&0xffff,v,[v]+list(struct.unpack('<%dI'%k,rd(pp+8,4*k))))); pp+=(8+4*k+7)&~7
        return r
    while p<nx:
        v,h=struct.unpack('<II',rd(p,8)); reg=h&0xffff; k=(h>>20)&0x7ff
        d=[v]+list(struct.unpack('<%dI'%k,rd(p+8,4*k)))
        if reg==0x2c0: idx=v
        elif reg==0x2c1 and idx==0x80000000 and k>=11: f=struct.unpack('<12f',struct.pack('<12I',*d[:12])); st['pos']=(f[0],f[4],f[8]); st['where']='inline'; st['at']=p-base
        elif reg==0x238:
            c=callee((d[2]<<3)+0x10000000,d[0]<<3); regsin=[x[0] for x in c]; ci=None
            for i,x in enumerate(c):
                if x[0]==0x242: st['attrs']=x[1]+1
                if x[0]==0x2ba: st['entry']=x[1]&0xffff
                if x[0]==0x2c0: ci=x[1]
                if x[0]==0x2c1 and ci==0x80000000 and len(x[2])>=12: f=struct.unpack('<12f',struct.pack('<12I',*x[2][:12])); st['pos']=(f[0],f[4],f[8]); st['where']='callee'
                if x[0]==0x228: st['n']=x[1]
                if x[0] in(0x22e,0x22f): draws.append((p-base,dict(st),tuple(regsin[:3]),len(c)))
        p+=(8+4*k+7)&~7
    return draws
if __name__=='__main__':
    for j in [i for i,q in enumerate(regs.jobs[:8]) if q[0]==1 and q[3]&4]:
        draws=scan(j)
        print('job',j,'draws',len(draws),'c0 set where:',dict(collections.Counter(d[1].get('where') for d in draws)),'draw-call shapes:',collections.Counter((d[2],d[3]) for d in draws).most_common(3))
        g=collections.defaultdict(lambda:[0,0,collections.Counter(),collections.Counter()])
        for o,s,_,_ in draws:
            k=tuple(round(x,1) for x in s['pos']); g[k][0]+=1; g[k][1]+=s['n']; g[k][2][s.get('attrs')]+=1; g[k][3][s.get('entry')]+=1
        for k,v in sorted(g.items(),key=lambda x:-x[1][1])[:int(sys.argv[1]) if len(sys.argv)>1 else 22]: print('  %-22s dist %5.1f draws %3d verts %5d attrs %s entry %s'%(k,math.sqrt(sum(x*x for x in k)),v[0],v[1],dict(v[2]),{hex(a):b for a,b in v[3].items()}))
