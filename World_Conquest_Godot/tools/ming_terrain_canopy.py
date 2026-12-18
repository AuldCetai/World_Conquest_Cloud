"""Grow regional crown sprites and a seamless rock microrelief for Ming."""
from pathlib import Path
import math
import random

import numpy as np
from PIL import Image,ImageDraw,ImageFilter
from scipy import ndimage as ndi

OUT = Path(__file__).resolve().parents[1] / "data/regions/ming"


def crown(species,number):
    # Local +y runs south. Morning light comes over the northwestern ridge.
    rng=random.Random(93893+number*705+species*59)
    sample=rng.uniform
    size=384
    image=Image.new("RGBA",(size,size))
    draw=ImageDraw.Draw(image)
    def xy(x,y):
        return round((x+1)*size/2),round((y+1)*size/2)
    def shift(a,r):
        return r*math.cos(a),r*math.sin(a)
    def tint(color,strength):
        return tuple(max(0,min(255,round(s*strength))) for s in color)
    def branch(a,b,width,color):
        draw.line([xy(*a),xy(*b)],color,width=round(size*width*.5))
    def leaf(x,y,angle,length,width,color):
        dx,dy=shift(angle,length)
        u,v=shift(angle+math.pi*.5,width)
        bend=sample(-.5,.5)
        base=xy(x,y)
        tip=xy(x+dx+bend*u,y+dy+bend*v)
        a=xy(x+.45*dx-u,y+.45*dy-v)
        b=xy(x+.57*dx+u,y+.57*dy+v)
        draw.polygon([base,a,tip],color)
        draw.polygon([base,b,tip],tint(color,.73))
        draw.line([base,tip],tint(color,1.30),1)
    if species==0:
        # Bamboo culms carry fanned sprays of narrow, lanceolate leaves.
        for j in range(3):
            count=14-3*j
            for i in range(count):
                angle=math.tau*i/count+sample(-.26,.26)
                length=(.54-j*.12)*sample(.7,1.03)
                dx,dy=shift(angle,length)
                brightness=.48+.27*j+.22*math.cos(angle+2.25)
                branch((-.04,-.03),(dx,dy),.017-j*.003,tint((194,193,99),brightness))
                for k in range(3):
                    a=angle+sample(-.66,.66)
                    origin=(.4+.22*k)
                    for n in range(6):
                        leaf(dx*origin,dy*origin,a+(n-2.5)*.49+sample(-.18,.18),
                             sample(.15,.38),sample(.025,.055),tint((143,184,80),brightness*sample(.63,1.1)))
        # A few long sunlit sprays emerge above each tuft. Their alternating
        # tips remain legible down to a thirty-pixel crown in the game.
        direction=-2.83+number*.67
        for i in range(3):
            theta=direction+i*2.08+sample(-.19,.19)
            end=shift(theta,sample(.52,.68))
            branch((.0,.0),end,.022,(168,184,76))
            for k,side in enumerate((1,-1,1,-1)):
                pivot=.18+.164*k
                location=(end[0]*pivot,end[1]*pivot)
                angle=theta+side*(1.17-.165*k)
                length=sample(.30,.46)
                leaf(location[0]+.018,location[1]+.045,angle,length,.071,(55,83,32))
                leaf(*location,angle,length,.057,tint((199,219,75),sample(.77,1.05)))
            leaf(end[0]*.78,end[1]*.78,theta,.34,.044,(181,211,91))
    if species==1:
        # Short whorled leaders and tight interleaved dark pine needles.
        for j in range(5):
            count=13-j*2
            for i in range(count):
                a=math.tau*i/count+sample(-.12,.12)
                length=(.71-j*.116)*sample(.81,1.10)
                dx,dy=shift(a,length)
                bright=.55+.19*j+.24*math.cos(a+2.25)
                branch((0.,0.),(dx,dy),.029,tint((129,102,72),bright))
                for k in range(7):
                    f=.37+k*.10
                    for side in (-1,1):
                        angle=a+side*sample(.53,1.20)
                        leaf(dx*f,dy*f,angle,sample(.08,.27)*(1.1-.55*f),sample(.026,.054),
                             tint((92,143,109),bright*sample(.70,1.14)))
    if species==2:
        # Deep evergreen broadleaf crowns and warm coastal fronds.
        for j in range(4):
            count=10-j*2
            for i in range(count):
                a=math.tau*i/count+sample(-.27,.27)
                dx,dy=shift(a,.41-j*.095)
                brightness=.51+.22*j+.25*math.cos(a+2.25)
                for k in range(8):
                    ang=a+sample(-1.85,1.85)
                    leaf(dx,dy,ang,sample(.19,.42),sample(.049,.114),
                         tint((90,160,79),brightness*sample(.75,1.20)))
    if species==3:
        # Dry low tussocks and little stone outcrops.
        for j in range(8):
            x,y=shift(j*math.pi/4,sample(.11,.53))
            for _ in range(21):
                a=sample(0,math.tau)
                leaf(x,y,a,sample(.06,.25),sample(.018,.056),
                     tint((174,158,78),sample(.57,1.04)+.21*math.cos(a+2.25)))
    shadow=Image.new("RGBA",image.size,(21,34,25,0))
    mask=Image.new('L',image.size)
    mask.paste(image.getchannel('A'),(round(size*.055),round(size*.065)))
    shadow.putalpha(mask.filter(ImageFilter.GaussianBlur(radius=6.)).point(lambda v:v*.91))
    frame=Image.alpha_composite(shadow,image).resize((128,128),Image.Resampling.LANCZOS)
    ys,xs=np.ogrid[-64:64,-64:64]
    a=np.asarray(frame).copy()
    a[...,3]=np.rint(a[...,3]*np.clip((63-np.hypot(xs,ys))/8.,0,1))
    return Image.fromarray(a)


def erosion():
    # A periodic, domain-warped ridged multifractal. Channel R stores raised
    # stone, G and B carry biased normals and alpha carries fine chisel marks.
    rng=np.random.default_rng(1400)
    y,x=np.mgrid[0:512,0:512]/512.
    def noise(n,x=x,y=y):
        return ndi.map_coordinates(rng.uniform(-1,1,(n,n)),[n*y,n*x],order=3,mode='grid-wrap')
    u=x+.048*noise(4)+.011*noise(11)
    v=y+.048*noise(4)+.011*noise(11)
    stone=np.zeros_like(x)
    for i,n in enumerate([5,12,24,52,115]):
        stone+=.58**i*(1.-np.abs(noise(n,u,v)))
    stone=(stone-stone.min())/np.ptp(stone)
    grad=lambda axis:(np.roll(stone,-1,axis)-np.roll(stone,1,axis))*6.2
    data=np.stack([stone,.5+grad(1),.5+grad(0),.5+.47*noise(164,u,v)],-1)
    return np.rint(255*np.clip(data,0.,1.)).astype("u1")


def write(path,image):
    with path.open('wb') as file:
        while True:
            if isinstance(image,Image.Image):
                file.write(image.tobytes())
                if image.width==1: break
                image=image.resize((image.width//2,)*2,Image.Resampling.BOX)
            else:
                file.write(image.tobytes())
                if image.shape[0]==1: break
                n=image.shape[0]//2
                image=np.rint(image.reshape(n,2,n,2,4).mean(axis=(1,3))).astype("u1")
    assert path.stat().st_size==1398100


if __name__=="__main__":
    all_trees=Image.new("RGBA",(512,512))
    for row in range(4):
        for i in range(4):
            all_trees.paste(crown(row,i),(128*i,128*row))
    write(OUT/'canopy.bin',all_trees)
    write(OUT/'erosion.bin',erosion())
