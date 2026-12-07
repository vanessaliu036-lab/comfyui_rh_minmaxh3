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
ORIG=None
def put_char(im,box):
    x0,y0,x1,y1=[int(v) for v in box]
    h0=y1-y0; e0=y0  # also erase head that sticks out above box
    a=np.array(im); m=np.zeros(a.shape[:2],np.uint8); m[e0:y1,max(0,x0):x1]=255
    ring=cv2.dilate(m,np.ones((25,25),np.uint8))-m
    bg=np.median(a[ring>0],axis=0).astype(np.uint8)
    a=cv2.inpaint(a,m,9,cv2.INPAINT_TELEA)
    # flatten toward ring background so no ghost smear remains
    reg=a[e0:y1,max(0,x0):x1].astype(np.float32)
    a[e0:y1,max(0,x0):x1]=(0.25*cv2.GaussianBlur(reg,(0,0),10)+0.75*bg).astype(np.uint8)
    im.paste(Image.fromarray(a))
    SX,SY0,SY1=640,160,1024
    w=x1-x0; s=min(w,h0); px=x0+(w-s)//2; py=y1-s
    if px>=0 and px+s<=SX and py>=SY0 and py+s<=SY1: 
        c=CHAR.resize((s,s),Image.LANCZOS); im.paste(c,(px,py),c); return False
    # find empty space inside safe zone, largest first, nearest to original spot
    g=cv2.Canny(cv2.cvtColor(a,cv2.COLOR_RGB2GRAY),12,40)
    if ORIG is not None: g=g|cv2.Canny(cv2.cvtColor(np.array(ORIG),cv2.COLOR_RGB2GRAY),30,90)
    q=(a[::4,::4].reshape(-1,3)//8).astype(np.int32); k=q[:,0]*1024+q[:,1]*32+q[:,2]
    mc=np.bincount(k).argmax(); pg=np.array([mc//1024,(mc//32)%32,mc%32])*8+4
    occ=(np.abs(a.astype(np.int32)-pg).sum(2)>36).astype(np.uint8)*255
    g=g|occ
    g[m>0]=0
    g=cv2.dilate(g,np.ones((13,13),np.uint8))
    ii=cv2.integral((g>0).astype(np.uint8))
    cx,cy=x0+w/2,y1
    for sz in range(min(s,260),79,-10):
        best=None
        for yy in range(SY0,SY1-sz+1,8):
            for xx in range(0,SX-sz+1,8):
                n=ii[yy+sz,xx+sz]-ii[yy,xx+sz]-ii[yy+sz,xx]+ii[yy,xx]
                if n==0:
                    d=(xx+sz/2-cx)**2+(yy+sz-cy)**2
                    if best is None or d<best[0]: best=(d,xx,yy)
        if best:
            c=CHAR.resize((sz,sz),Image.LANCZOS); im.paste(c,(best[1],best[2]),c); return True
    return 'nospace'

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
        globals()['ORIG']=o
        rs=[put_char(b,cb) for cb in sh.get('char',[])]
        if 'nospace' in rs: cap='【安全區無空位】'+cap
        elif any(r is True for r in rs): cap='【安全區移位・縮小】'+cap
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
    board(brand,f'20261205-{n}｜品牌版分鏡（逐鏡對應原片 {len(shots)} 鏡）',f'/home/claude/v/out/{n}_brand_v6.jpg')
    # side by side check sheet
    pairs=[]
    for (o,r,tg,c),(b,_,_,_) in zip(orig,brand):
        bb=b.resize((W,H)).convert('RGBA'); ov=Image.new('RGBA',(W,H),(0,0,0,0)); od=ImageDraw.Draw(ov)
        k=W/720
        for z in [(0,1024,720,1280),(640,0,720,1024),(0,0,640,160)]:
            od.rectangle([z[0]*k,z[1]*k,z[2]*k,z[3]*k],fill=(220,40,40,70))
        bb=Image.alpha_composite(bb,ov).convert('RGB')
        P=Image.new('RGB',(W*2+6,H),(255,255,255)); P.paste(o.resize((W,H)),(0,0)); P.paste(bb,(W+6,0)); pairs.append((P,r,tg,c))
    cols2=2; W2=W*2+6
    rows=(len(pairs)+cols2-1)//cols2; top=80; cap=34
    C=Image.new('RGB',(cols2*(W2+14)+14,top+rows*(H+cap+14)),(250,244,245)); d=ImageDraw.Draw(C)
    d.text((14,12),f'20261205-{n}｜原片｜品牌版 逐鏡對照 v6（左原片、右品牌版；紅色半透明＝IG 會擋住的區域）',font=F(24,'H'),fill=DEEP)
    for i,(P,r,tg,c) in enumerate(pairs):
        x=14+(i%cols2)*(W2+14); y=top+(i//cols2)*(H+cap+14); C.paste(P,(x,y))
        d.text((x+2,y+H+6),f'S{i+1:02d}｜{r}｜{tg}｜{c}',font=F(13,'B'),fill=DEEP)
    C.save(f'/home/claude/v/out/{n}_check_v6.jpg',quality=85)
    print(n,len(shots))
