import json, subprocess, sys
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageFilter
FD='/home/claude/repo/剪片工作區/字體/全部字體/'
F=lambda s,w='B': ImageFont.truetype(FD+f'GenSenRounded2TW-{w}.otf',s)
CHAR=Image.open('/home/claude/comfyui_rh_minmaxh3/剪片工作區/角色/小人_去背.png').convert('RGBA')
DEEP=(90,50,60); ROSE=(196,84,116); PINK=(252,238,240); SOFT=(244,210,218)
TAG={'Hook':(214,72,96),'痛點':(200,112,30),'示範':(79,138,79),'CTA':(76,100,180),'其他':(120,120,120)}

def frame(n,t):
    p=f'/home/claude/v/out/f_{n}_{t}.png'
    subprocess.run(['ffmpeg','-y','-loglevel','error','-ss',str(t),'-i',f'/home/claude/v/{n}.mp4','-frames:v','1',p],check=True)
    return Image.open(p).convert('RGB')

def brandify(im):
    g=ImageOps.grayscale(im)
    # tritone: dark->DEEP, mid->ROSE, light->PINK
    lut=[]
    for c in range(3):
        for v in range(256):
            if v<128: a=v/128; lut.append(int(DEEP[c]*(1-a)+ROSE[c]*a))
            else: a=(v-128)/127; lut.append(int(ROSE[c]*(1-a)+PINK[c]*a))
    # stretch contrast so dark themes become light pink backgrounds: invert if mostly dark
    import statistics
    if statistics.mean(g.getdata())<110: g=ImageOps.invert(g)
    g=ImageOps.autocontrast(g,cutoff=1)
    return Image.merge('RGB',[g.point(lut[i*256:(i+1)*256]) for i in range(3)])

import numpy as np, cv2
def put_char(im,box):
    x0,y0,x1,y1=[int(v) for v in box]
    a=np.array(im); m=np.zeros(a.shape[:2],np.uint8); m[max(0,y0):y1,max(0,x0):x1]=255
    a=cv2.inpaint(a,m,9,cv2.INPAINT_TELEA)
    # soften inpaint with blurred surround
    reg=a[max(0,y0):y1,max(0,x0):x1]; a[max(0,y0):y1,max(0,x0):x1]=cv2.GaussianBlur(reg,(0,0),6)
    im.paste(Image.fromarray(a))
    w,h=x1-x0,y1-y0; s=min(w,h); c=CHAR.resize((s,s),Image.LANCZOS)
    im.paste(c,(x0+(w-s)//2,y1-s),c)

def mask(im,box):
    ImageDraw.Draw(im).rounded_rectangle(box,8,fill=PINK)

spec=json.load(open(sys.argv[1]))
for n,v in spec.items():
    shots=v['shots']; W=240; H=427; cols=4
    brand=[];orig=[]
    for sh in shots:
        t,rng,tag,cap=sh['t'],sh['r'],sh['tag'],sh['cap']
        o=frame(n,t); b=brandify(o)
        for m in sh.get('mask',[]): mask(b,m)
        for cb in sh.get('char',[]): put_char(b,cb)
        orig.append((o,rng,tag,cap)); brand.append((b,rng,tag,cap))
    def board(items,title,fn,pair=None):
        rows=(len(items)+cols-1)//cols; cap=48; top=80
        B=Image.new('RGB',(cols*(W+14)+14,top+rows*(H+cap+14)+10),(250,244,245)); d=ImageDraw.Draw(B)
        d.text((14,12),title,font=F(26,'H'),fill=DEEP); d.text((14,48),v['sub'],font=F(14,'M'),fill=(120,90,100))
        for i,(im,rng,tag,c) in enumerate(items):
            x=14+(i%cols)*(W+14); y=top+(i//cols)*(H+cap+14)
            B.paste(im.resize((W,H)),(x,y))
            lab=f'S{i+1:02d}｜{rng}｜{tag}'; tw=d.textlength(lab,font=F(13,'B'))
            d.rounded_rectangle([x+4,y+4,x+tw+16,y+26],10,fill=TAG[tag]); d.text((x+10,y+6),lab,font=F(13,'B'),fill=(255,255,255))
            cc=c
            while d.textlength(cc,font=F(13,'M'))>W-4: cc=cc[:-1]
            d.text((x+2,y+H+6),cc,font=F(13,'M'),fill=DEEP)
        B.save(fn,quality=88)
    board(brand,f'20261205-{n}｜品牌版分鏡（逐鏡對應原片 {len(shots)} 鏡）',f'/home/claude/v/out/{n}_brand_v5.jpg')
    # side by side check sheet
    pairs=[]
    for (o,r,tg,c),(b,_,_,_) in zip(orig,brand):
        P=Image.new('RGB',(W*2+6,H),(255,255,255)); P.paste(o.resize((W,H)),(0,0)); P.paste(b.resize((W,H)),(W+6,0)); pairs.append((P,r,tg,c))
    cols2=2; W2=W*2+6
    rows=(len(pairs)+cols2-1)//cols2; top=80; cap=34
    C=Image.new('RGB',(cols2*(W2+14)+14,top+rows*(H+cap+14)),(250,244,245)); d=ImageDraw.Draw(C)
    d.text((14,12),f'20261205-{n}｜原片｜品牌版 逐鏡對照（左原片、右品牌版）',font=F(24,'H'),fill=DEEP)
    for i,(P,r,tg,c) in enumerate(pairs):
        x=14+(i%cols2)*(W2+14); y=top+(i//cols2)*(H+cap+14); C.paste(P,(x,y))
        d.text((x+2,y+H+6),f'S{i+1:02d}｜{r}｜{tg}｜{c}',font=F(13,'B'),fill=DEEP)
    C.save(f'/home/claude/v/out/{n}_check.jpg',quality=85)
    print(n,len(shots))
