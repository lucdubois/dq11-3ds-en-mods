import cutpic2,sys
from PIL import Image
I=[cutpic2.pic(m,3) for m in sys.argv[2:]]
for i in I: i.thumbnail((560,760))
W=[I[:5],I[5:]]; o=Image.new('RGB',(max(sum(i.width+10 for i in r) for r in W),sum(max([i.height for i in r]+[0])+10 for r in W))); y=0
for r in W:
    x=0
    for i in r: o.paste(i,(x,y)); x+=i.width+10
    y+=max([i.height for i in r]+[0])+10
o.save(sys.argv[1]); print(o.size)
