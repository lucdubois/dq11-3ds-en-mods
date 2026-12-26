import struct,os
import emu     # frees old machines, see there
ST=os.environ.get('ST','cs')
m=open('state/%s.bin'%ST,'rb').read(); o=open('data/code.bin','rb').read()
_k=o[0x200400:0x200460]; _i=[]; _p=m.find(_k)
while _p>=0: _i.append(_p-0x200400); _p=m.find(_k,_p+1)
D=_i[-1]-0x997b0e0
TX,RO,DA,HF,LF=[x+D for x in (0x997b0e0,0x99050e0,0x98660e0,0x96260e0,0x23a00e0)]
def off(v):
    for a,b,f in ((0x100000,0x725000,TX),(0x725000,0x79b000,RO),(0x79b000,0x83a000,DA),(0x8000000,0x8240000,HF),(0x30000000,0x37000000,LF)):
        if a<=v<b: return f+v-a
def rd(v,n=4): return m[off(v):off(v)+n]
w=lambda v:struct.unpack('<I',rd(v))[0]
fl=lambda v,n:[round(x,3) for x in struct.unpack('<%df'%n,rd(v,4*n))]
if __name__=='__main__':
    print('rodata ok',m[RO:RO+0x76000]==o[0x625000:0x69b000])
    app=w(0x7be300); mgr=w(app+8); print('app',hex(app),'mgr',hex(mgr),'mode3c',rd(mgr+0x3c,4).hex())
    cm=w(mgr+0x74); print('cammgr',hex(cm),'vt',hex(w(cm)),'active idx',rd(cm+0x6c,4).hex(),'ac/ad',rd(cm+0xac,2).hex())
    i=rd(cm+0x6c,1)[0]; c=w(cm+0xc+4*i); print('active cam',hex(c),'vtable',hex(w(c)))
    print('view pos',fl(cm+0xb0,3),'target',fl(cm+0xbc,3),'up',fl(cm+0xc8,3),'fov',fl(cm+0xd4,1))
    print('second block',fl(cm+0xd8,10)); print('cam +4',fl(c+4,10)); print('cam +68',fl(c+0x68,10)); print('cam +90..',[hex(w(c+0x90+4*k)) for k in range(32)])
    cs=w(mgr+0x70); print('cutscene mgr',hex(cs),'+c id',w(cs+0xc)&0xffff,'+10',hex(w(cs+0x10)),rd(cs+0x10,24).hex())
    raw=w(0x7be370); pad=w(app+12); print('raw',hex(raw),fl(raw+0x1c,4),'pad',hex(pad),hex(w(app+16)))
    print('live code == new build?',)
    b=open('data/code.ips','rb').read(); i=5; ok=True
    while i<len(b)-3:
        a=int.from_bytes(b[i:i+3],'big'); n=int.from_bytes(b[i+3:i+5],'big'); ok&=rd(a+0x100000,n)==b[i+5:i+5+n]; i+=5+n
    print('  matches fixed mod:',ok)
