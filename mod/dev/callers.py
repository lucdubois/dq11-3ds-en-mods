import re,sys
L=open('data/all.s').read().split('\n')
def fn(i):
    while i>0 and not re.search(r'(push|stmdb sp!,) \{.*lr\}',L[i]): i-=1
    return i
full=int(sys.argv[2]) if len(sys.argv)>2 else 0
for t in sys.argv[1].split(','):
    r=[i for i,l in enumerate(L) if re.search(r'\bb(l|lx)?(eq|ne|hs|lo|hi|ls|ge|lt|gt|le)? #0x'+t+'$',l)]
    r=[i for i in r if 'bl' in L[i].split()[2] or L[fn(i)][:8]!=L[fn((int(t,16)-0x100000)//4)][:8]]
    print('==',t,[(L[i][:8],'in '+L[fn(i)][:8]) for i in r][:40])
    if full:
        for i in r[:4]:
            s=fn(i); print('---',L[s][:8]); print('\n'.join(L[max(s,i-full):i+full]))
