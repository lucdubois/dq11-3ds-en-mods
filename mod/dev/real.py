import struct
m=open('state/field.bin','rb').read()
TX,RO,DA=0x997b0e0,0x99050e0,0x98660e0   # file offsets of live .text/.rodata/.data
def off(v):
    if 0x100000<=v<0x725000: return TX+v-0x100000
    if 0x725000<=v<0x79b000: return RO+v-0x725000
    if 0x79b000<=v<0x83a000: return DA+v-0x79b000
W=lambda v:struct.unpack_from('<I',m,off(v))[0]
if __name__=='__main__':
    o=open('data/code.bin','rb').read()
    print('rodata match',m[RO:RO+0x76000]==o[0x625000:0x69b000])
    d=DA; print('data sample equal bytes',sum(a==b for a,b in zip(m[d:d+0x28000],o[0x69b000:0x6c3000]))/0x28000)
    print('singletons',[hex(W(a)) for a in (0x7be2fc,0x7be300,0x7be31c,0x7be320,0x7be36c,0x7be370)],'base pitch',struct.unpack_from('<2f',m,off(0x7a6070)))
    app=W(0x7be300); print('app',[hex(W(app+4*i)) for i in range(6)])
    # linear map: pointers to camera
    C=0x5898d6c
    # rail object 0x334f8e3c, list heads: solve FCRAM base F using camera+0x1b0.. pointers being page aligned candidates
    from collections import Counter
    c=Counter()
    for k in range(0,0x2000):   # any base F = e0 mod 0x1000
        F=0xe0+ k*0x1000
        va=0x30000000+C-F
        if va<0x30000000: break
        n=m.count(struct.pack('<I',va),DA,DA+0x9f000) 
        if n: c[hex(F)]=n
    print('data ptr to camera',c.most_common(5))
