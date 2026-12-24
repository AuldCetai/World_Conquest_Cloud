"""Bake Joseon roof plans and the game's own royal dragon banner.

The coordinates are plan views, not reconstructions of specific 1400 layouts.
Town, quarter, fort and port use independent surveyed pads and stable plots.
Run with tools/requirements-import.txt. No online assets or game saves needed.
"""
from pathlib import Path
import argparse
import hashlib
import io
import json
import math
import random
import struct

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/regions/korea"
FLAG = ROOT / "Assets/flags/countries/JJOS.png"
DEG = math.pi / 180


def color(code):
    return "#" + code if isinstance(code, str) else code


def loop(x, y, radius, count=12, ry=None, offset=0.):
    return [(x+radius*math.cos(i*math.tau/count+offset), y+(ry or radius)*math.sin(i*math.tau/count+offset))
            for i in range(count)]


def curve(points, passes=2, closed=False):
    for _ in range(passes):
        result = [] if closed else [points[0]]
        for a,b in zip(points, points[1:]+([points[0]] if closed else [])):
            result.extend([(.75*a[0]+.25*b[0],.75*a[1]+.25*b[1]),
                           (.25*a[0]+.75*b[0],.25*a[1]+.75*b[1])])
        points = result if closed else result+[points[-1]]
    return points


class Plan:
    def __init__(self, size=384, seed=145, horizontal=False):
        self.size = size
        self.seed = seed
        self.r = random.Random(seed)
        self.w = int(size * 1.5) if horizontal else size
        self.image = Image.new("RGBA", (self.w*3, self.size*3))
        self.ink = ImageDraw.Draw(self.image)
        self.zoom = self.size*3/320
        self.t = (0,0,1,0)

    def xy(self, u, v):
        x,y,c,s = self.t
        return (round((x+u*c-v*s)*self.zoom+1.5*self.w),round((y+u*s+v*c)*self.zoom+1.5*self.size))

    def poly(self, points, fill, border=None, width=1.):
        xy = [self.xy(*p) for p in points]
        self.ink.polygon(xy,fill=color(fill))
        if border:
            self.ink.line(xy+[xy[0]], color(border),max(1,round(width*self.zoom)),joint="curve")

    def line(self, points, tint, width=1.):
        self.ink.line([self.xy(*p) for p in points],color(tint),max(1,round(width*self.zoom)),joint="curve")

    def rect(self,x,y,w,h,tint,edge=None,lw=1.):
        self.poly([(x-w/2,y-h/2),(x+w/2,y-h/2),(x+w/2,y+h/2),(x-w/2,y+h/2)],tint,edge,lw)

    def dot(self,x,y,r,tint):
        px,py=self.xy(x,y)
        d=round(r*self.zoom,2)
        self.ink.ellipse((px-d,py-d,px+d,py+d),color(tint))

    def finish(self, grain=5.5):
        result = np.asarray(self.image.resize((self.w,self.size),Image.Resampling.LANCZOS)).copy()
        noise = np.random.default_rng(self.seed).normal(0,grain,result.shape[:2])
        result[:,:,:3] = np.clip(result[:,:,:3].astype(float)+noise[:,:,None],0,255).astype("u1")
        result[result[:,:,3]<4] = 0
        return Image.fromarray(result)


def banner():
    # A fictional Joseon standard. Golden dragon, wish pearl and cloud scrolls.
    # References: National Palace Museum of Korea, Legendary Dragon Flag
    # https://artsandculture.google.com/asset/legendary-dragon-flag/pAG5Om1riEle4g
    p=Plan(320,1392,True)
    p.rect(0,0,482,322,"851d25")
    p.rect(0,0,466,306,"ae262e","f0b857",3)
    p.rect(0,0,452,292,"a32129","e39e43",1.3)
    for sx in (-1,1):
        for sy in (-1,1):
            p.line([(sx*x,sy*y) for x,y in [(217,93),(217,137),(168,137),(168,126),(205,126),(205,103),(190,103),(190,114),(216,114)]],"edb04c",4)
            for x,y,k in [(168,41,.93),(118,105,.52)]:
                cloud=[(0,-11),(-11,-15),(-16,0),(-28,-1),(-32,13),(17,14),(39,7),(14,7),(15,0),(7,-5)]
                p.poly(curve([(sx*(x+a*k),sy*(y+b*k)) for a,b in cloud],2,True),"e8a343")
                p.line(curve([(sx*(x+a*k),sy*(y+b*k)) for a,b in [(-18,10),(-1,8),(3,-6),(-9,-7),(-10,2)]]),"b42f25",3)
    p.dot(0,0,134,"f3c35f")
    p.dot(0,0,129,"8e1c25")
    for a in range(0,360,10):
        p.dot(124*math.cos(a*DEG),124*math.sin(a*DEG),2.3,"eaa64d")
    # Coiling body, twisting mane and glints along the dorsal spines.
    body=curve([(-31,-49),(-56,-36),(-75,-5),(-57,39),(-9,69),(51,63),(92,28),(91,-32),(60,-82),(8,-106),(-53,-92),(-95,-56),(-112,3),(-82,71),(-36,98),(23,106),(72,80)],3)
    for w,c in [(29,"6d2023"),(22,"f5c04e"),(10,"ce7324"),(5,"ffe697")]:
        p.line(body,c,w)
    for (x,y),(xx,yy) in zip(body[::2],body[2::2]):
        a=math.atan2(yy-y,xx-x)
        c,s=math.cos(a),math.sin(a)
        p.poly([(x+u*c-v*s,y+u*s+v*c) for u,v in [(-6,7),(-9,17),(5,8)]],"f5c04e")
    for tx,ty,ang in [(50,-49,39),(-84,36,-130)]:
        p.t=(tx,ty,math.cos(ang*DEG),math.sin(ang*DEG))
        p.line([(-24,1),(-5,21),(11,5),(21,6)],"fbc662",10)
        for end in (-10,7,23):
            p.line([(19,7),(31,end),(39,end-3)],"fbc662",5)
    p.t=(0,0,1,0)
    for i in range(3):
        p.poly([(-35,-25+i*14),(-73,-24+i*17),(-53,-34+i*17),(-78,-43+i*17),(-29,-40+i*17)],"ffd772")
    p.line([(-15,-29),(-38,-62),(-55,-64),(-75,-75)],"ffde7a",7)
    p.line([(-37,-61),(-37,-78)],"ffde7a",6)
    p.poly([(-52,-36),(-8,-53),(15,-41),(11,-29),(38,-30),(44,-17),(34,-8),(3,-10),(-6,7),(34,6),(26,16),(2,20),(-15,13),(-37,28),(-30,5),(-54,8)],"ffd875","8c2120",4)
    p.poly([(-24,-35),(9,-39),(-3,-22)],"701c20")
    p.dot(-6,-32,4,"fff5c3")
    p.dot(34,-23,3,"8f1b1b")
    p.dot(48,31,16,"ec9c37")
    p.dot(48,31,10,"fff3bc")
    for f in (1,-1):
        p.line(curve([(27,-19),(47,-17),(62,-28),(66,-7),(53,-6)] if f>0 else [(-4,8),(5,28),(-15,43),(-32,28),(-23,25)]),"ffde7a",3.5)
    return p.finish(1.7)

# All brushwork uses a local square with corners at +/-160. Colors are kept
# readable at the actual 20-250 pixel range rather than architectural scale.
TILES = [
    ("6e828c","465461","354550","20333d","cbd7cf"), # gray giwa
    ("608580","3e6463","254d4d","1f353b","f7cf86"), # painted eaves
    ("808384","524f54","39373b","25262c","c9c4ad"), # soot
    ("9e987d","717261","555348","323832","e4ddbb"),
]


def roof(p,x,y,w,h,ang=0,style=0,royal=False):
    """Hip-and-gable tile roof, flared corners and exposed painted brackets."""
    prev = p.t
    p.t=(x,y,math.cos(ang*DEG),math.sin(ang*DEG))
    a,b=w/2,h/2
    ridge=max(a-b*.72,a*.35)
    north,south,hip,ink,trim = TILES[style]
    edge = min(1.7,w*.04)
    eave = [(a*u, b*(1.-.145*(1.-u*u))) for u in (-1,-.8,-.4,0,.4,.8,1)]
    lower = [(-a*.93,-b*.02),(-a*.94,b*1.14),(0,b*1.09),(a*.94,b*1.14),(a*.93,-b*.1)]
    rim = eave+[(.91*a,0),(a,-b)]+[(u,-v) for u,v in reversed(eave[:-1])]+[(-.91*a,0)]
    p.poly([(u+edge*2.,v+edge*2.7) for u,v in rim],"42352fcc")
    p.poly(lower,"a9472a" if royal else "825030",ink,edge)
    n=max(3,round(w/6.))
    for j in range(n):
        xx=((j+.5)/n-.5)*w*.84
        p.line([(xx,.84*b),(xx,1.08*b)],"37a88a" if royal else "d6af6b",edge*1.45)
    p.poly(rim,hip,ink,edge*1.3)
    for sign,fill in ((-1,north),(1,south)):
        p.poly([(u,v*sign) for u,v in eave]+[(ridge,0),(-ridge,0)],fill)
        for i in range(-n+1,n):
            u=i/n
            xx=a*u
            bottom=b*sign*(1.-.145*(1.-u*u))
            top=b*sign*max(0,(abs(xx)-ridge)/(a-ridge))
            p.line([(xx,top),(xx,bottom)],hip if sign<0 else ink,edge*.65)
            p.line([(xx+.8*edge,top),(xx+.8*edge,bottom)],trim if sign<0 else north,edge*.41)
        p.line([(u,v*sign) for u,v in eave],ink,edge*1.2)
        p.line([(u,v*sign*.91) for u,v in eave],"a3ac9e" if sign<0 else "678f85",edge*.65)
        for side in (-1,1):
            segment=[(a*side,b*sign),(ridge*side,0)]
            p.line(segment,ink,edge*2.1)
            p.line(segment,trim,edge*.94)
            if royal:p.dot(a*side,b*sign,edge*1.3,"e8b75b")
    p.line([(-ridge,0),(ridge,0)],ink,edge*2.7)
    p.line([(-ridge,-.36*edge),(ridge,-.36*edge)],trim,edge*1.2)
    if royal:
        for i in (-1,1):
            p.dot(i*ridge,-.65*edge,edge*1.6,"2c3b38")
            p.dot(i*ridge,-edge,edge*1.1,"f6ce69")
    p.t=prev


def straw(p,x,y,w,h,ang=0):
    prev=p.t
    p.t=(x,y,math.cos(ang*DEG),math.sin(ang*DEG))
    a,b=w*.5,h*.5
    rim=curve([(-a,-b),(a,-b),(a,b),(-a,b)],2,True)
    p.poly([(u+2,v+3) for u,v in rim],"483524c9")
    p.poly(rim,"ae7740","523720",1.3)
    p.poly([(u*.93,v*.76-1.6) for u,v in rim],"d8ab65")
    p.poly([(u*.8,v*.49-b*.33) for u,v in rim],"eed08b")
    for step in range(1,8):
        xx=(step/4-1)*a
        p.line([(xx*.91,-b*.76),(xx,b*.76)],"906032" if step%2==0 else "d1a462",.91)
    for sign in (-1,1):
        p.line([(-a*.82,b*.31*sign),(a*.82,b*.31*sign)],"a06b41",.8)
    p.line([(-a*.62,-1),(a*.62,-1)],"fff0b0",1.65)
    p.t=prev


def tree(p,x,y,r,tone=0):
    palette=[("263c29","456236","739044","aab964"),("203929","335943","577d49","93a85d"),
             ("702e22","af4928","dd7533","edaa53"),("884e47","c36c64","ecaca0","ffd6bf"),
             ("343b1d","72712d","a69a40","ded078")]
    a,b,c,d=palette[tone]
    p.dot(x+r*.34,y+r*.48,r,"2a2a19aa")
    p.dot(x,y,r*.79,a)
    for angle in range(0,360,60):
        k=angle*DEG+p.r.uniform(-.22,.22)
        u,v=x+math.cos(k)*r*.57,y+math.sin(k)*r*.57
        radius=p.r.uniform(.32,.54)*r
        p.dot(u,v,radius,a)
        p.dot(u-.08*r,v-.11*r,radius*.92,b)
        p.dot(u-.16*r,v-.23*r,radius*.59,c)
    p.dot(x-r*.09,y-r*.08,r*.58,b)
    p.dot(x-r*.17,y-r*.2,r*.46,c)
    for _ in range(7):
        p.dot(x+p.r.uniform(-.58,.23)*r,y+p.r.uniform(-.66,.25)*r,r*.11,d)


def ground(p,radius,fill="c1a06e"):
    # Ocher foot traffic and the mottled transition into the existing map.
    # Inside 60% radius the surface stays opaque for courtyard walls.
    rng=np.random.default_rng(p.seed)
    y,x=(np.indices((p.size,p.size))-p.size/2)/(p.size/320)
    alpha=np.hypot(x,y)/radius
    def grain(px):
        tile=Image.fromarray(rng.standard_normal((px,px)).astype("f"))
        return np.asarray(tile.resize((p.size,p.size),Image.Resampling.BICUBIC))
    speck=grain(13)*.75+grain(48)*.35+grain(113)*.18
    alpha=np.clip((1.11-alpha+speck*.091)*2.6,0.,1.)
    alpha*=np.clip((153.-np.hypot(x,y))/12.,0.,1.)
    base=np.array(tuple(bytes.fromhex(fill)),float)
    a=np.empty((p.size,p.size,4),dtype="u1")
    a[:,:,:3]=np.clip(base+(speck*10.)[:,:,None],0.,255.)
    a[:,:,3]=(255*alpha).astype("u1")
    p.image.alpha_composite(Image.fromarray(a).resize(p.image.size,Image.Resampling.BICUBIC))


def street(p,points,width=8,stone=False):
    path=curve(points,2)
    p.line(path,"977547" if not stone else "756b59",width+2.0)
    p.line(path,"e0bd85" if not stone else "c9be9e",width)
    p.line(path,"ecd19a" if not stone else "e5dfc2",width*.5)
    for a,b in zip(path,path[1:]):
        if not stone:continue
        d=math.dist(a,b)
        if d<3:continue
        nx,ny=(a[1]-b[1])/d*width*.4,(b[0]-a[0])/d*width*.4
        for j in range(round(d/5.)):
            u=a[0]+(b[0]-a[0])*j/round(d/5.)
            v=a[1]+(b[1]-a[1])*j/round(d/5.)
            p.line([(u-nx,v-ny),(u+nx,v+ny)],"96896d",.75)


def wall(p,points,w=8,stone=True):
    p.line([(x+2,y+3) for x,y in points],"54442ddd",w+3.)
    p.line(points,"3c3733",w+2.)
    p.line(points,"928c7b" if stone else "825333",w)
    p.line(points,"d2c8a9" if stone else "c59157",w*.54)
    for a,b in zip(points,points[1:]):
        count=max(1,int(math.dist(a,b)/(w*.96)))
        for j in range(count):
            u=(j+.45)/count
            x=a[0]+(b[0]-a[0])*u
            y=a[1]+(b[1]-a[1])*u
            p.dot(x,y,w*.18,"5c594d" if stone else "654220")


def pond(p,x,y,w,h,ang=0):
    body=[(u+p.r.uniform(-2.5,2.5),v+p.r.uniform(-1.6,1.6)) for u,v in loop(x,y,w/2,13,h/2,ang)]
    p.poly(curve(body,2,True),"397676","626b46",4)
    p.poly(curve([(x+(u-x)*.82,y+(v-y)*.83) for u,v in body],2,True),"498b89","588b77",2)
    for _ in range(7):
        u,v=p.r.uniform(-.3,.25)*w,p.r.uniform(-.27,.27)*h
        p.line([(x+u,y+v),(x+u+4,y+v)],"9dc1a1",.75)
    for _ in range(6):
        u=x+p.r.uniform(.06,.27)*w
        v=y+p.r.uniform(-.24,.2)*h
        p.dot(u,v,1.7,"86ab56")
        if p.r.random()<.42:p.dot(u,v,.88,"ffe0c5")


def platform(p,x,y,w,h):
    p.rect(x+2,y+3,w+4,h+4,"574836")
    p.rect(x,y,w+4,h+4,"9b9279","605745",1.1)
    p.rect(x,y,w-2,h-2,"d5c9a9","f2e7cb",1.4)
    for i in range(1,5):
        p.line([(x-w*.15,y+h*.45+2.2*i),(x+w*.15,y+h*.45+2.2*i)],"c2baa7" if i%2 else "8d816d",2.3)
    for a in range(1,7):
        for b in (-1,1):
            p.dot(x+(a-3.5)*w*.17,y+h*.46*b,1.3,"fff3cc")


def awning(p,x,y,w,h,c):
    p.rect(x+2,y+2,w+1,h+1,"513929")
    p.rect(x,y,w,h,"efe0b3","624330",1)
    for i in range(3):
        p.rect(x+(i-1)*w/3,y,w*.17,h,c)
    p.rect(x,y,w,1.3,"fff0bb")


def plaza(p,x,y,size):
    for i,tone in enumerate(("9f3524","436c70","cf8136","648449")):
        awning(p,x+size*(i%2-.5)*.51,y+size*(i//2-.5)*.34,size*.44,size*.26,tone)
    for i in range(5):
        p.rect(x+size*(i-2)*.17,y+size*.46,size*.135,size*.155,"b47437","70401d",.85)


def well(p,x,y,size):
    p.dot(x+size*.12,y+size*.2,size,"635338")
    p.dot(x,y,size,"d9c8a1")
    p.dot(x,y,size*.7,"403321")
    p.dot(x,y,size*.5,"4d8587")
    p.line([(x-size*.8,y),(x+size*.8,y)],"b9793b",size*.32)


def hill(p,x,y,r):
    p.dot(x+2,y+4,r+2,"5f5a38")
    for i in range(12):
        c=(82+8*i,100+8*i,45+5*i)
        p.dot(x-i*r*.022,y-i*r*.025,r*(1.-i*.059),c)

# Individual plans indicate the period and settlement character. These are
# silhouettes at strategy scale, including older surviving sites. Kaesong
# shows educational courts and the south gate, not a fictional intact palace
# on the Manwoldae ruins. Jeonju's school and its walls predate 1400.
# https://whc.unesco.org/en/list/1278/   https://whc.unesco.org/en/list/976/
# https://whc.unesco.org/en/list/1477/   https://hanok.jeonju.go.kr/contents/en_place
# https://royal.cha.go.kr/ENG/contents/E101010000.do
MONUMENTS = ["Kaesong","Hanyang","Gyeongju","Jeonju","Gongju","Pyongyang","Hapcheon","Ganghwa"]


def academic(p,x,y,w):
    platform(p,x,y-w*.24,w*.92,w*.39)
    roof(p,x,y-w*.24,w,w*.37,0,1,True)
    for side in (-1,1):
        roof(p,x+side*w*.38,y+w*.16,w*.39,w*.17,90)
        tree(p,x+side*w*.21,y+w*.12,w*.078)
    roof(p,x,y+w*.39,w*.43,w*.2,0,1,True)


def pagoda(p,x,y,w):
    p.rect(x,y,w,w,"bdb798","685a41",1.3)
    for i in range(3):
        size=w*(.82-i*.21)
        p.rect(x+1.3,y+1.4,size+2,size+2,"5c5446")
        p.rect(x,y,size,size,"9f9e89","e5dbc6",1.75)
        p.poly([(x-size*.5,y-size*.5),(x+size*.5,y-size*.5),(x,y)],"dfd6ba")
    p.dot(x,y,2.4,"f0bf6a")


def historic(name):
    p=Plan(384,500+MONUMENTS.index(name))
    garden=name in ("Hapcheon","Ganghwa")
    earth="91a061" if name in ("Gyeongju","Gongju") else "738347" if garden else "bea171"
    ground(p,138,earth)
    if earth=="bea171":
        street(p,[(0,143),(0,32),(0,-85)],13,True)
        street(p,[(-130,26),(-66,22),(55,27),(130,19)],10,True)
    # Peripheral orchards are deliberately broken up so roads can reach gates.
    for i in range(46):
        a=p.r.uniform(0,math.tau)
        if abs(math.cos(a))<.2 or abs(math.sin(a)-.17)<.2: continue
        radius=p.r.uniform(110,139)
        tree(p,math.cos(a)*radius,math.sin(a)*radius,p.r.uniform(6,11),p.r.choice((0,0,1,1,4,2)))
    if name=="Kaesong":
        wall(p,[(-89,-83),(-104,58),(-72,87),(0,107),(63,105),(107,57),(114,-61)],7.5)
        pond(p,78,-57,61,42)
        street(p,[(98,-68),(88,-51),(80,-15)],4)
        roof(p,86,-56,31,18,-20,1,True)
        # Remains of the old terraced royal precinct.
        for i in range(3):
            p.rect(-50,-93+i*9,58+i*4,7,"a6a183","6c674e",.9)
            for j in range(5):p.dot(-71+j*11,-93+i*9,1.8,"ece3b9")
        academic(p,-10,-20,105)
        p.line([(-99,37),(-59,36),(5,47),(65,50),(99,64)],"336a64",11)
        p.line([(-99,37),(-59,36),(5,47),(65,50),(99,64)],"619787",7)
        street(p,[(0,34),(0,57)],15,True)
        for side in (-1,1):
            plaza(p,side*52,72,41)
            roof(p,side*76,-22,61,23,-81 if side<0 else 81,0)
            roof(p,side*76,15,37,17,0,2)
            tree(p,side*83,48,9,3 if side==1 else 0)
        platform(p,0,105,73,24)
        roof(p,0,104,75,31,0,1,True)
        roof(p,0,101,50,17,0,0,True)
    elif name=="Hanyang":
        wall(p,[(-90,-90),(-90,94),(90,94),(90,-90),(-90,-90)],7)
        p.rect(0,-17,103,145,"d2b37f","e3d19e",3)
        street(p,[(0,113),(0,-58)],19,True)
        for side in (-1,1):
            for i in range(3):
                roof(p,side*55,-66+i*54,55,14,90)
                for j in range(2):
                    p.dot(side*18,6+i*15+j*6,1.7,"d2c7af")
            for j in range(2):
                roof(p,side*77,27+j*34,29,14,90,1)
            roof(p,side*41,80,54,13,0,0)
            roof(p,side*73,-75,29,12,90,1)
        pond(p,-81,-32,41,50)
        street(p,[(-82,-28),(-55,-27)],5,True)
        roof(p,-81,-29,26,18,0,1,True)
        for i in (-1,1):
            tree(p,80,-25+i*18,11,3 if i>0 else 0)
        roof(p,0,-90,83,27,0,1,True)
        platform(p,0,-24,87,56)
        roof(p,0,-28,95,47,0,1,True)
        roof(p,0,-32,73,30,0,0,True)
        roof(p,0,55,49,21,0,1,True)
        platform(p,0,100,81,25)
        roof(p,0,99,81,31,0,1,True)
        roof(p,0,97,53,18,0,0,True)
    elif name in ("Gyeongju","Gongju"):
        hills=[(-68,-46,35),(-16,-76,29),(-87,1,21),(-29,2,18)]
        for x,y,r in hills:hill(p,x,y,r)
        street(p,[(-65,98),(-73,39),(-7,33),(21,4),(27,-92)],9)
        street(p,[(0,132),(4,95),(-2,33),(54,14),(113,57)],8)
        pond(p,69,-41,64,76)
        for x,y,a in [(53,-79,-11),(87,-13,70),(33,-31,75)]:roof(p,x,y,39,19,a,1,True)
        for x,y in [(98,-51),(36,7),(-45,26),(-9,-32),(-42,88)]:
            tree(p,x,y,p.r.uniform(8,13),p.r.choice([3,3,0,1]))
        if name=="Gyeongju":
            p.dot(-31,57,20,"595846")
            for i in range(11):
                p.dot(-34-i*.35,54-i*.5,19-i*.8,"b1a589" if i%2 else "e5d7b4")
            p.dot(-37,50,9,"61584b")
            for sign in (-1,1):
                p.rect(-37+sign*10,50,4,27,"e8dfc7","928a78",.8)
                p.rect(-37,50+sign*10,27,4,"e8dfc7","928a78",.8)
        else:
            wall(p,[(-95,47),(-45,33),(18,26),(45,39),(66,77),(9,103),(-70,92),(-95,47)],8)
            roof(p,-24,61,53,28,-6,0)
            roof(p,2,97,39,22,-6,1,True)
        roof(p,51,55,56,30,21,1)
        roof(p,32,89,36,19,-6)
        straw(p,-83,67,32,22,12)
    elif name=="Jeonju":
        wall(p,[(-99,-63),(-97,62),(-55,91),(11,93),(76,87),(110,37)],9)
        academic(p,26,-42,102)
        tree(p,-48,-51,20,4)
        for x,y,w,h,ang in [(-77,-40,48,20,90),(-56,0,59,25,-3),(-56,43,59,24,-8),
                            (63,42,49,24,4),(-63,-81,34,16,2),(96,-20,57,23,80)]:
            roof(p,x,y,w,h,ang,0)
        for x,y in [(-70,68),(70,68),(-38,66)]:
            straw(p,x,y,29,15,3)
        plaza(p,23,41,37)
        wall(p,[(33,91),(31,119),(4,130),(-28,122),(-33,102)],6)
        roof(p,1,92,69,32,0,1,True)
        roof(p,1,88,45,17,0,0,True)
    elif name in ("Hapcheon","Ganghwa"):
        p.rect(0,1,150,200,"c0ae85","ecddb5",3)
        for side in (-1,1):
            for i in range(3):
                tree(p,side*98,-61+i*52,18,1)
            roof(p,side*65,2,77,18,90,2)
        street(p,[(0,139),(0,-81)],11,True)
        if name=="Hapcheon":
            roof(p,0,-94,115,23,0,2)
            roof(p,0,-66,115,20,0,0)
        else:
            pond(p,0,-74,110,52)
            roof(p,1,-74,43,23,0,1,True)
        platform(p,0,-15,85,40)
        roof(p,0,-21,92,43,0,1,True)
        roof(p,0,-22,72,27,0,0,True)
        for side in (-1,1):
            pagoda(p,side*29,32,32 if name=="Ganghwa" else 24)
            roof(p,side*54,73,56,20,90)
            tree(p,side*39,98,11,2 if side<0 else 0)
        roof(p,0,77,69,23,0,1,True)
        roof(p,0,119,42,18,0,0,True)
    else:
        wall(p,[(-101,64),(-98,-58),(-28,-95),(60,-82),(105,-28),(74,92),(48,112),(-53,92),(-101,64)],10)
        platform(p,12,-33,90,50)
        roof(p,12,-32,92,41,0,1,True)
        roof(p,12,-34,61,24,0,0,True)
        for x,y,a in [(-98,23,90),(63,80,24),(12,-86,10)]:roof(p,x,y,53,24,a,1,True)
        for x,y,a in [(-60,-32,91),(-39,70,6),(78,-28,73)]:roof(p,x,y,56,21,a)
        plaza(p,35,46,45)
        for x,y in [(-51,16),(87,25),(-34,-63)]:tree(p,x,y,12)
    return p.finish()

def fort(tier):
    p=Plan(224,1737)
    ground(p,124,"ac925f")
    # Staggered bastions and a curved outer gate screen. Never project
    # beyond the +/-160 clearance disk or block the lane at local +Y.
    outer=[(-26,112),(-70,100),(-108,56),(-115,-21),(-82,-96),(-26,-116),
           (61,-104),(111,-60),(119,24),(82,84),(39,110),(24,112)]
    if tier<2:outer=[(x*.87,y*.88+12) for x,y in outer]
    wall(p,outer,8.+tier*1.6,tier>=1)
    if tier>=2:
        wall(p,[(-26,112),(-29,134),(-9,144),(24,141),(38,127)],6+tier)
    street(p,[(0,155),(0,56),(0,-51)],11+tier*1.7,tier>=1)
    street(p,[(-75,47),(-12,39),(23,33),(81,50)],6+tier,False)
    for x,y in [(-104,-63),(-86,78),(82,82),(69,-82),(-36,-99)]:
        tree(p,x,y,10 if tier<2 else 8,p.r.choice([0,1,1,2]))
    if tier==0:
        roof(p,0,-24,79,42,0,2)
        for side in (-1,1):
            straw(p,side*52,11,45,20,side*84)
            straw(p,side*37,66,34,22,side*13)
        well(p,21,23,9)
        roof(p,0,109,55,22,0,2)
    else:
        platform(p,0,-28,83,42)
        for side in (-1,1):
            roof(p,side*63,2,63,24,90+side*7,0)
            roof(p,side*40,65,41,21,side*-9,2)
            roof(p,side*39,-66,53,17,side*5,2)
        if tier>=2:
            for x,y,a in [(-109,53,70),(109,-55,-57),(80,82,-48),(-80,-89,-42)]:
                roof(p,x,y,35,23,a,1,True)
            if tier==3:wall(p,[(-64,23),(-79,-35),(-44,-70),(60,-66),(70,19),(-64,23)],6)
            roof(p,0,21,40,18,0,1,True)
        roof(p,0,-33,90,42,0,1,True)
        if tier==3:
            roof(p,0,-35,68,23,0,0,True)
            roof(p,0,-105,60,25,4,0,True)
            for x,y in [(-82,-39),(88,24)]:roof(p,x,y,45,19,84,1,True)
        plaza(p,45,38,25)
        well(p,-35,15,7)
        roof(p,0,107,55+tier*6,28,0,1,True)
        if tier>1:roof(p,0,105,43,16,0,0,True)
        if tier==3:
            for x,y in [(-83,30),(64,-75),(-69,-77),(56,88)]:tree(p,x,y,9,1)
    return p.finish()


# Compact hand-drawn precinct plans. Town style belongs to the site, never
# the latest owner, construction queue, camera, or order in the saved game.
STYLES = ["Lotus gardens", "Market street", "Pine temple", "Harvest village",
          "Salt merchants", "Charcoal hamlet", "County court", "Potters' lane",
          "Horse relay", "Silk and mulberries"]
CHIMNEYS = [(-67,-19),(69,-36),(-48,65),(-49,-39),(61,28),
            (-27,-14),(72,32),(-30,-45),(69,-24),(-61,9)]
TOWN_PIXELS = 256


def assign_towns():
    """Colour the dry-neighbour graph, accounting for close towns across bays.

    Derive this once from the geography source before the campaign bake. No
    dependency on dynamic borders, later conquests, or current development.
    """
    coasts = json.loads((OUT/"coasts.json").read_bytes())
    region = json.loads((OUT/"region.json").read_bytes())
    rows = {r["name"]:r for r in coasts if r["name"] not in MONUMENTS}
    ports = set(region["ports"])
    for a,b in region["ferries"]: ports.update((a,b))
    # A town can have a salt store without an initial quay. Coastal candidates
    # are on the *sea* shoreline, not the rivers forming the northern border.
    coast = json.loads((OUT/"coast_input.json").read_bytes())
    shore = {tuple(round(v,2) for v in p) for line in coast["rings"] for p in line}
    shore -= {tuple(round(v,2) for v in p) for p in coast["frontier"]}
    near = {n:{m:math.dist(r["center"],q["center"]) for m,q in rows.items() if m!=n}
            for n,r in rows.items()}
    adjacent = {n:set(r["neighbors"]).intersection(rows) for n,r in rows.items()}
    for n,r in rows.items():
        for m in r["neighbors"]:
            if m in rows: adjacent[m].add(n)
    # Reserve major trading ports and provincial seats before assigning the
    # interior. Local spacing breaks up sequences even across narrow straits.
    preference = {}
    for n,r in rows.items():
        low = r["terrain"]=="Plains"
        high = r["terrain"]=="Mountains"
        maritime = n in ports or any(tuple(round(v,2) for v in p) in shore
                                      for ring in r["rings"] for p in ring)
        urban = n in region["cities"] or n in region["forts"]
        north = r["area"] in ("Hamgyeong","Pyeongan")
        south = r["area"] in ("Jeolla","Gyeongsang")
        scores = [1.85*low+.48*south, 1.5*urban+.58*low+.48*(len(adjacent[n])>=6),
                  1.27*high+.66*(not low), 2.19*low+.27*south,
                  (3.15 if n in ports else 1.2) if maritime else -100,
                  1.94*high+.76*(not low)+.42*north, 2.5*urban+.74*(len(adjacent[n])>=6),
                  .65*(not high)+.74*south, .68*north+.49*(not low)+.54*(n in ("Jeju","Daejeong","Jeongui")),
                  1.*south+.53*(not high)]
        for i in range(len(STYLES)):
            local = random.Random("district:"+r["area"]+str(i)).uniform(-.28,.28)
            scores[i] += local+random.Random("town:"+n+str(i)).uniform(-.86,.86)
        preference[n] = scores
    anchors = {"Dongnae":4,"Jeju":8,"Gwangju":1,"Incheon":4,"Daegu":6,
               "Naju":3,"Jinju":6,"Gangneung":0,"Gangjin":7,"Ganggye":5}
    chosen = {}
    counts = [0]*len(STYLES)
    for n,k in anchors.items():
        if n not in rows or k in {chosen.get(m) for m in adjacent[n]}: continue
        chosen[n] = k
        counts[k]+=1
    for _ in range(len(rows)-len(chosen)):
        def priority(n):
            used = {chosen[m] for m in adjacent[n] if m in chosen}
            return (len(used), n in ports, len(adjacent[n]), n)
        n = max((key for key in rows if key not in chosen),key=priority)
        scores = preference[n].copy()
        for other,k in chosen.items():
            distance = near[n][other]
            scores[k] -= 200 if other in adjacent[n] else max(0.,(96.-distance)/18.)**1.5
        for k,v in enumerate(counts): scores[k] -= .003*v*v
        style = max(range(len(STYLES)), key=scores.__getitem__)
        if style in {chosen.get(m) for m in adjacent[n]}: raise ValueError("Repeated neighbours at "+n)
        chosen[n]=style
        counts[style]+=1
    if not all(counts): raise ValueError("Some Korean plans were never assigned")
    print("Non-historic Korean settlements by layout:",dict(zip(STYLES,counts)))
    return dict(sorted(chosen.items()))


def cottage(p,x,y,w,h,ang=0,kind=0):
    """Three regional thatches or split wood shingles, with visible braces."""
    prev=p.t
    p.t=(x,y,math.cos(ang*DEG),math.sin(ang*DEG))
    edge,wall_t,eave,top,ridge=[
        ("52351f","815635","b17842","ddb36b","f7d798"),
        ("614124","906633","c09c54","e3c474","fff1b0"),
        ("46342a","674530","875a37","b28a52","ddbc7a"),
        ("362b24","503526","6c4a34","986e4c","cf9f63")][kind]
    a,b=w/2,h/2
    shingles=kind==3
    rim=[(-a,-b),(a,-b),(a,b),(-a,b)]
    if not shingles:
        rim=curve([(-a*.84,-b),(a*.84,-b),(a,-b*.46),(a,b*.49),
                   (a*.80,b),(-a*.84,b),(-a,b*.47),(-a,-b*.54)],2,True)
    p.poly([(u+1.6,v+3.4) for u,v in rim],"3b2a1ac5")
    p.rect(0,b*.66,w*.83,b*.92,wall_t,edge,1.3)
    p.poly(rim,eave,edge,1.6)
    p.poly([(u*.93,v*.79-1.6) for u,v in rim],top)
    count=max(5,int(w/4.7))
    for j in range(1,count):
        u=(j/count-.5)*w
        p.line([(u*.91,-b*.8),(u,b*.79)],edge if shingles else wall_t,.99)
        p.line([(u*.92+1,-b*.81),(u+1,-.7)],ridge,.68)
    for sign in (-1,1):
        p.line([(-a*.84,b*.41*sign),(a*.84,b*.41*sign)],wall_t if not shingles else edge,1.12)
        if shingles:
            for j in range(4):
                p.dot((j-1.5)*w*.19,b*.41*sign,1.4,"b8b09c")
    p.line([(-a*.68,-.65),(a*.68,-.65)],ridge,2.1)
    p.t=prev


def pavilion(p,x,y,r):
    points=loop(x,y,r,6,offset=.20)
    p.poly([(u+2,v+3) for u,v in points],"4d372b")
    p.poly(points,"346864","422a1b",3.3)
    for i,(u,v) in enumerate(points):
        q=points[i-1]
        p.poly([q,(u,v),(x,y)],["416261","2c5054","325958","588481","879e91","4c7e77"][i])
        p.line([(x,y),(u,v)],"293c3c",3.6)
        p.line([(x-1,y),(u-1,v)],"e0c989",1.3)
        p.dot(u,v,1.75,"f5c655")
    p.dot(x,y,4.4,"293c3c")
    p.dot(x-.8,y-.9,2.7,"f6d573")


def earthen_kiln(p,x,y,s):
    for dx,dy,r,c in [(2,4,1.09,"45312a"),(0,0,1.02,"56362b"),(0,0,.91,"95593c"),
                      (-2,-3,.76,"b67242"),(-4,-5,.56,"cf9060")]:
        p.dot(x+dx,y+dy,s*r,c)
    p.dot(x,y,s*.39,"5a3326")
    p.dot(x-1,y-2,s*.32,"291e1a")
    p.line([(x-s*.5,y-s*.57),(x-s*.08,y-s*.68)],"efb576",2.)
    p.rect(x,y+s*.81,s*.70,s*.48,"38291c","885734",2.)


def racks(p,x,y,length,rows,kind):
    for j in range(rows):
        v=y+9*j
        p.rect(x+1.6,v+1.6,length+2,7,"523d2c")
        p.rect(x,v,length,7,"a96b35","714831",1.)
        for k in range(int(length/5)):
            u=x-length*.5+3+k*5
            if kind==0:
                p.rect(u,v,3,7,"e3d3ad" if k%4 else "9fb0a8")
                p.line([(u+.5,v-2),(u+.5,v+2)],"fff4ca",1.25)
            elif kind==1:
                p.dot(u,v,2.6,"54331b")
                p.dot(u-.6,v-.4,2.1,"c8ceab")
            else:
                p.line([(u,v-4),(u,v+4)],"c28446",3.1)
                p.line([(u,v-4),(u,v+2)],"ebbd71",1.25)

def precinct(p,style,tier):
    """The main street always meets the surveyed road at (0,132). Other
    alleys terminate at occupied yards instead of arbitrary cardinal exits.
    Explicit lots are x, y, width, depth, angle, material. Negative materials
    are thatched or wooden, nonnegative ones are kilns' grey and glazed tile.
    """
    paved=tier>=2
    lane=lambda pts,w=8: street(p,pts,w+tier*.8,paved)
    gate=[(0,144),(0,94)]
    if style==0:  # Lotus hamlet with a timber causeway to an island pavilion.
        lane(gate+[(-9,55),(-25,24),(-39,1),(-51,-54),(-15,-74),(38,-69)])
        lane([(-17,42),(26,48),(67,26),(82,-4)],6)
        pond(p,23,-12,116,94,.7)
        pond(p,45,-41,63,42)
        for t in range(10):
            p.rect(-24+t*5,-3-t*.49,4.7,13,"c18d52","614320",1.)
        p.line([(-25,-8),(23,-13)],"7b4625",2.5)
        p.line([(-25,2),(22,-2)],"744426",2.5)
        for j in range(6):
            a=math.pi*j/3
            p.dot(26+23*math.cos(a),-10+23*math.sin(a),6,"d19c50")
        pavilion(p,26,-10,28)
        for x,y in [(51,9),(43,13),(59,-31),(3,-36),(-5,12),(15,18)]:
            p.dot(x,y,4.1,"507749")
            p.dot(x-1,y-1,2.1,"fccecb")
        houses=[(-67,-19,68,29,79,1),(-39,-42,33,17,-8,0),
                (-73,30,44,21,-32,-1),(-85,60,30,17,-27,-1),
                (4,-94,60,24,7,0),(55,-82,35,18,19,-3),(91,-36,43,20,78,-1),
                (32,65,58,26,-17,-2),(-38,69,46,22,32,-1),(68,47,38,19,-47,-3)]
        trees=[(-39,-8,15,3),(-17,-62,19,3),(72,10,16,1),(18,34,11,0),(-48,31,9,4),
               (-74,-73,13,1),(83,-69,14,3)]
    elif style==1:  # A market street set across a fork and a shaded well.
        path=[(-102,-24),(-62,-9),(-10,5),(56,-2),(109,-24)]
        p.line(curve(path),"b1976a",55)
        lane(path,15)
        lane(gate+[(14,49),(-5,5),(-15,-35),(-13,-85)],13)
        lane([(6,55),(55,68),(88,39),(93,-7)],6)
        for x,y in [(-71,-12),(-44,-3),(38,0),(64,-6)]:
            for j in (-1,1):
                tone=("ac3f33","5c8149","346578","c17d27")[(x//8+j)%4]
                awning(p,x,y+18*j,21,14,tone)
                for k in range(3):p.dot(x-5+k*5,y+9*j,2.1,"ffe495")
        well(p,15,-18,8)
        houses=[(74,-44,60,24,-15,2),(13,-52,46,22,6,0),(-51,-45,60,25,11,1),
                (-93,-56,30,17,45,-1),(-52,33,64,23,9,-3),(-53,59,48,20,5,0),
                (53,37,42,19,-12,0),(99,12,52,22,90,-1),
                (-65,-78,51,21,9,-1),(25,-81,71,26,13,0),(35,90,39,19,9,-2)]
        trees=[(-93,22,12,4),(-16,40,9,0),(-17,-61,13,2),(69,58,12,4),(86,-68,12,0)]
    elif style==2:  # A narrow pine-rimmed stepped sanctuary on a mountain shelf.
        p.poly([(-60,-66),(-44,-104),(54,-88),(74,-43),(48,25),(-48,26)],"b19f79")
        wall(p,[(-62,-54),(-58,9),(-25,24),(39,25),(65,-1),(66,-55)],5)
        lane(gate+[(3,60),(-6,35),(0,0),(0,-54)],11)
        lane([(-69,50),(-8,36),(38,54),(62,40)],6)
        for j in range(4):p.rect(0,-16+j*4,36,3,"dfd3b5","6d6d5f",.9)
        platform(p,2,-54,87,41)
        roof(p,1,-57,94,44,0,1,True)
        roof(p,1,-60,66,21,0,0,True)
        pagoda(p,-30,1,26)
        pagoda(p,32,1,26)
        roof(p,3,33,48,17,0,1,True)
        houses=[(-48,65,59,22,-18,0),(44,75,47,20,31,-1),(-72,-17,63,19,86,2),
                (75,-18,71,19,97,0),(59,24,29,15,-32,-3),(-38,92,46,19,12,-3)]
        trees=[(-40,-83,15,1),(44,-84,16,1),(83,-59,18,1),(-79,-61,21,1),
               (97,-32,13,0),(-92,19,17,1),(-65,31,13,2),(34,48,11,0),(75,60,16,1)]
    elif style==3:  # Threshing yard, sheaves and the eaves of a communal granary.
        lane(gate+[(-17,46),(-53,12),(-62,-28),(-44,-58)])
        lane([(-25,62),(42,45),(62,18),(43,-38),(13,-52)],7)
        p.poly(curve([(-46,-16),(-7,-43),(46,-21),(48,13),(14,45),(-32,35)],2,True),
               "d7b467","a97a40",3.)
        for x,y,r in [(-24,-4,16),(-2,-18,14),(20,-7,11),(4,10,16),(-21,22,9)]:
            p.dot(x+2,y+2,r+2,"8b572e")
            p.dot(x,y,r,"c2812f")
            p.dot(x-2,y-2,r*.76,"f0bf50")
            for j in range(9):
                a=j*2.39
                p.line([(x,y),(x+r*.86*math.cos(a),y+r*.86*math.sin(a))],"e3a342",1.3)
            p.dot(x-2,y-2,r*.28,"ffdd84")
        racks(p,69,-4,25,3,2)
        houses=[(-49,-39,70,31,-35,-2),(-37,-67,44,18,-20,-3),(25,-63,79,37,16,-2),
                (83,-32,46,20,50,-1),(-83,12,63,22,87,-1),(-63,59,62,28,40,-2),
                (35,68,55,23,-21,-1),(77,39,40,20,-42,3),(15,-96,37,16,-7,-3)]
        trees=[(-43,31,14,4),(34,28,11,0),(58,-79,14,4),(-102,-29,14,0),(-52,-91,12,2)]
    elif style==4:  # The salt and fish yards occupy the landward side of a port.
        lane(gate+[(18,66),(18,28),(2,-21),(-12,-54),(-53,-85)],11)
        lane([(-85,28),(-57,39),(20,28),(66,4),(85,-44)],6)
        # Shallow, timber-divided brine pans, baskets and drying fish.
        for u,v in [(-63,-19),(-26,-18),(-66,9),(-29,10)]:
            p.rect(u,v,37,28,"b38c54","5d4127",1.5)
            p.rect(u,v,30,21,"72a89b" if v>0 else "93bbae","d9d4a3",2)
            for i in range(5):p.line([(u-10+2*i,v-5+i*2),(u-5+i*3,v-5+i*2)],"e5efe0",1.6)
        racks(p,42,-19,39,4,0)
        for x,y in [(47,5),(56,10),(-34,-43),(-21,-42),(-21,69)]:
            p.dot(x,y,6,"744921")
            p.dot(x-1,y-1,4.8,"fff6dc")
        houses=[(61,28,65,25,-25,0),(65,53,43,21,-22,-3),(-57,-57,58,26,-11,-1),
                (35,-49,69,25,3,-2),(17,-83,53,22,10,3),
                (-38,55,72,25,6,-3),(-103,-13,70,23,91,2),(34,87,44,18,-18,-3),
                (-42,88,41,20,-10,-1),(94,-37,55,23,81,-3)]
        trees=[(-79,39,11,1),(78,-9,10,0),(57,-77,14,1),(-12,39,8,2)]
    elif style==5:  # Split-shingle woodcutters and a pair of earthen charcoal pits.
        lane(gate+[(-5,82),(-36,43),(26,-31),(71,-41)],8)
        lane([(-79,39),(-52,44),(-36,43),(21,28),(58,48)])
        wall(p,[(-88,22),(-89,-35),(-32,-73),(2,-67)],5)
        wall(p,[(17,2),(45,-14),(81,-13),(99,-27)],4)
        earthen_kiln(p,-27,-14,24)
        earthen_kiln(p,-63,6,15)
        racks(p,46,5,52,3,2)
        houses=[(-26,-55,48,21,-15,-4),(-77,-30,42,18,-29,-3),
                (39,-61,69,23,17,-4),(44,-90,43,17,26,-4),
                (-64,72,48,24,15,-3),(44,66,55,25,12,-4),
                (-99,40,40,18,61,-4),(16,44,29,15,-2,-1),(94,-4,42,17,-65,2)]
        trees=[(-92,-48,19,1),(-66,-79,16,1),(-14,-90,18,1),(10,-82,14,1),
               (68,-29,15,0),(80,38,19,1),(78,69,12,2),(-20,83,12,0)]
    elif style==6:  # U-shaped magistrate's court, a drum tower and a petition yard.
        p.rect(0,-25,146,133,"ccb083","826e4a",3.)
        wall(p,[(-26,38),(-74,38),(-74,-91),(72,-91),(72,38),(25,38)],6)
        lane(gate+[(0,28),(0,-41)],14)
        lane([(-92,67),(-48,56),(2,72),(40,62),(93,58)],6)
        platform(p,0,-53,90,40)
        roof(p,0,-55,103,43,0,1,True)
        roof(p,0,-57,72,23,0,2,True)
        for side in (-1,1):
            roof(p,side*54,-5,67,22,90,0)
            for x in (20,29):
                for y in (-10,6):
                    p.rect(side*x,y,6,9,"ab8e5e","695639",1.)
                    p.line([(side*x-3,y+1),(side*x+3,y+1)],"e2c482",1.3)
            tree(p,side*31,24,10,4)
        roof(p,0,39,58,25,0,0,True)
        pavilion(p,-77,33,16)
        houses=[(72,32,38,19,0,2),(96,-32,69,24,87,0),(-92,-24,67,21,89,0),
                (-59,81,62,20,20,2),(48,89,62,24,-14,0),(-23,-111,69,19,-5,0)]
        trees=[(-96,54,10,0),(69,58,13,2),(35,-111,15,0),(-103,-67,13,1),(83,-75,10,4)]
    elif style==7:  # A climbing pottery kiln, stacked jars and celadon drying shelves.
        lane(gate+[(4,78),(31,39),(23,1),(62,-32),(73,-69)])
        lane([(-72,54),(-41,19),(23,3),(72,24)],6)
        lane([(-91,-11),(-62,-35),(-29,-57),(29,-57)],6)
        for j in range(6):
            x,y=-30+j*6.4,-45+j*8.2
            p.dot(x+2,y,16,"653321")
            p.dot(x,y,14,"b1542e")
            p.dot(x-3,y-3,10,"d27a42")
            p.line([(x-11,y+2),(x+8,y-10)],"89472e",3.)
        p.rect(-30,-45,15,15,"472a23","ebb57b",3.)
        p.dot(-29,-45,4,"281d1a")
        racks(p,-57,-7,44,4,1)
        for j in range(3):
            for i in range(3):
                x,y=-23+14*i-3*j,26+13*j
                p.dot(x+2,y+2,7,"6a301f")
                p.dot(x,y,6,"9c5130")
                p.dot(x,y,4,"382218")
                p.dot(x-3,y-3,1.8,"e9b880")
        houses=[(25,-36,52,24,-9,3),(-7,-79,74,26,4,-1),
                (73,-6,57,27,19,-3),(54,53,55,26,26,0),
                (-50,71,51,24,28,-1),(-87,19,49,21,-70,-2),(-71,-57,45,21,-46,-3),
                (37,90,37,19,14,-3),(50,-75,34,22,43,-1)]
        trees=[(-20,83,13,0),(68,22,13,3),(85,-48,19,0),(-90,-32,12,4),(-73,50,12,4)]
    elif style==8:  # A horse enclosure with long low stable bays and a relay hall.
        lane(gate+[(9,78),(60,35),(65,-11),(37,-58)])
        lane([(-83,12),(-68,49),(-25,69),(21,64)],7)
        fence=[(16,36),(-42,45),(-57,19),(-44,-41),(25,-39),(47,-10),(34,21)]
        p.poly(curve(fence,2,True),"91a55a")
        wall(p,curve(fence,1),3.7,False)
        for x,y,a,color in [(-23,-18,30,"83472d"), (10,-9,52,"584037"),
                            (-34,13,-24,"cfa575"),(6,17,-31,"ecdeb7")]:
            p.t=(x,y,math.cos(a*DEG),math.sin(a*DEG))
            p.line([(-8,1),(4,1),(9,-4)],"433226",10)
            for u in (-8,4):
                p.dot(u,0,6.3,"433226")
                p.dot(u-.6,-.6,5.1,color)
            p.line([(-8,0),(5,0),(9,-5),(14,-6)],color,6)
            p.line([(-2,-3),(-2,3)],"b4814e",3.)
            p.line([(-11,-1),(-14,-1),(-19,3)],"443127",3.)
            p.line([(4,2),(9,-6)],"3c2918",2.)
            p.dot(14,-6,2.1,"50331e")
            p.t=(0,0,1,0)
        racks(p,-51,52,30,1,2)
        houses=[(88,-24,73,25,76,2),(-9,-64,108,32,5,-3),
                (-74,-6,80,23,96,-1),(-46,90,58,19,21,-2),
                (57,69,73,25,-36,-3),(10,-97,68,22,-4,-1),
                (-100,-5,51,15,85,-4)]
        trees=[(-80,-67,14,1),(-83,46,16,0),(45,-43,11,0),(74,29,14,4),(30,99,10,0)]
    else:  # A weaving village split by drying lengths of silk and mulberry rows.
        lane(gate+[(-15,77),(-8,31),(15,0),(4,-37),(-33,-62)])
        lane([(-70,40),(-37,29),(-10,36),(64,56),(94,20)],6)
        lane([(15,-32),(39,-49),(74,-39)],5)
        for j,tone in enumerate(("ab4330","f6dfb1","477483","b88548","efc66c")):
            x=29+12*j
            p.rect(x+2,-2,10,58,"6e4826")
            p.rect(x,-5,9,57,tone)
            p.rect(x-3,-5,1.5,53,"f2d89e")
            for y in (-31,21):p.dot(x,y,2.1,"684124")
        for j in range(3):
            for i in range(3):
                tree(p,-66+i*19+j*3,-47+j*18,p.r.uniform(8.8,11.),(0,4,3)[(j+i)%3])
        houses=[(-61,9,77,25,-5,-1),(-30,60,53,22,16,-3),(-66,70,44,21,-19,-2),
                (31,74,61,24,16,0),(-5,-87,74,25,10,1),(52,-70,51,21,16,-1),
                (99,-7,63,18,79,-1),(-89,-35,47,19,78,3),(-51,-79,32,16,-35,-1)]
        trees=[(57,38,13,3),(-20,-8,12,0),(13,58,9,3),(87,-53,9,1),(-89,36,14,4),
               (76,73,15,3)]
    for x,y,w,h,ang,k in houses:
        if k<0:cottage(p,x,y,w,h,ang,-1-k)
        else:roof(p,x,y,w,h,ang,k)
    for x,y,r,t in trees:tree(p,x,y,r,t)


def infill(p,style):
    # Plan once on the final street widths. Expansion fills the same parcels
    # at every earlier level. A conservative mask keeps foundations off paths.
    rng=random.Random(3100+style*23)
    occupied=np.asarray(p.image.getchannel("A").resize((320,320)),np.uint8)>62
    yy,xx=np.mgrid[-160:160,-160:160]
    occupied |= (xx*xx+yy*yy>147**2)|((yy>119)&(abs(xx)<35))
    def reserve(x,y,w,h,angle):
        d=math.ceil(max(w,h)*.6)+6
        if max(abs(x),abs(y))+d>=160: return False
        view=np.s_[160+y-d:160+y+d+1,160+x-d:160+x+d+1]
        a,b=math.cos(angle*DEG),math.sin(angle*DEG)
        u,v=xx[view]-x,yy[view]-y
        patch=(abs(u*a+v*b)<w*.5+2.)&(abs(u*b-v*a)<h*.5+3.)
        if np.any(occupied[view]&patch):return False
        occupied[view]|=patch
        return True
    lots=[]
    homes=[(4,8,12,17),(5,9,14,19),(2,5,10,14),(3,7,10,13),(4,9,13,18),
           (2,6,9,13),(5,9,13,16),(3,7,11,15),(3,7,11,15),(2,6,10,14)][style]
    count=1920
    for j in range(count):
        a=rng.uniform(-math.pi,math.pi)
        reach=rng.uniform(65,min(132,106+j*.13))
        x,y=round(reach*math.cos(a)),round(reach*math.sin(a))
        if style in (1,6,9):
            angle=rng.choice([0,0,0,90])+rng.randint(-13,13)
        elif style in (0,5,7):
            angle=math.degrees(a)+rng.randint(57,123)
        else:
            angle=rng.choice([-30,5,17,85])+rng.randint(-27,27)
        w,h=rng.uniform(26,41),rng.uniform(14,21)
        if j>620:w*=.85;h*=.84
        if not reserve(x,y,w,h,angle):continue
        material=rng.choice([[0,1,-1,-1,-2],[0,2,0,-1,-3],[0,1,-4,-1,-1],
            [-1,-2,-1,-3,3],[2,0,-3,-1,-4],[-4,-3,-4,-4,2],
            [0,2,0,0,-3],[-1,-3,0,-2,-2],[-3,-4,-1,-2,2],[0,3,-2,-1,-2]][style])
        lots.append((x,y,w,h,angle,material))
        if len(lots)==homes[-1]:break
    plants=[]
    for j in range(120):
        a=rng.uniform(-math.pi,math.pi)
        reach=rng.uniform(63,132)
        x,y=round(reach*math.cos(a)),round(reach*math.sin(a))
        radius=rng.uniform(6.,12.)
        if not reserve(x,y,radius*1.72,radius*1.72,0): continue
        tone=rng.choice([[0,0,1,3],[0,1,4,2],[1,1,2,1],[4,0,0,4],[1,1,0,4],
                         [1,1,0,1],[0,2,4,4],[4,2,0,0],[0,4,1,0],[3,3,0,4]][style])
        plants.append((x,y,radius,tone))
        if len(plants)==11:break
    if len(lots)<homes[-1]:
        homes=[max(1,round(len(lots)*n/homes[-1])) for n in homes]
    if not all(a<b for a,b in zip(homes,homes[1:])):
        raise ValueError(f"No growth room on plan {style}")
    return lots,homes,plants


def town(style,tier,layout=None):
    if layout is None:
        final=Plan(TOWN_PIXELS,501+style)
        precinct(final,style,3)
        layout=infill(final,style)
    p=Plan(TOWN_PIXELS,501+style)
    radius=[129,145,116,124,141,117,131,129,122,127][style]
    fill=["95a366","c4a070","83845d","bea45c","c2ab85",
          "918058","b49b77","b08258","a7a569","9fa462"][style]
    ground(p,radius+5*tier,fill)
    lots,homes,plants=layout
    # Faded yards include the thresholds of outlying homes. Keep paths
    # local to the occupied lots and avoid another ring around the center.
    for x,y,w,h,ang,k in lots[:homes[tier]]:
        p.t=(x,y,math.cos(ang*DEG),math.sin(ang*DEG))
        p.poly(curve([(-w*.65,-h*.72),(w*.60,-h*.85),(w*.67,h*.97),(-w*.61,h*.92)],2,True),fill+"bc")
        for side in (-1,1):
            p.line([(side*w*.58,h*.20),(side*w*.58,h*.65),(side*w*.25,h*.65)],"937440",1.3)
        p.t=(0,0,1,0)
    precinct(p,style,tier)
    for index,(x,y,w,h,angle,k) in enumerate(lots[:homes[tier]]):
        if k<0 and tier>=2 and index%3==style%3:k=(index+style)%4
        if k<0:cottage(p,x,y,w,h,angle,-k-1)
        else:roof(p,x,y,w,h,angle,k)
    for x,y,r,tone in plants:tree(p,x,y,r,tone)
    if tier>=2:
        if style in (0,2,6):
            platform(p,0,132,50,15)
            roof(p,0,130,54,22,0,1,True)
        elif style in (1,4,7,9):
            for side in (-1,1):
                awning(p,side*20,129,21,14,"a64032" if side<0 else "417475")
        else:
            for side in (-1,1):cottage(p,side*20,130,26,14,0,3 if style==5 else 1)
    if tier==3 and style in (0,2,6):roof(p,0,129,34,15,0,0,True)
    # Let the approach track show through the outer lip of the street.
    # Keep the timber gate solid even when a paved road passes underneath.
    image=p.finish()
    y,x=(np.indices((image.height,image.width))+.5)*320./TOWN_PIXELS-160.
    reach=140. if tier>=2 else 115.
    blend=np.clip((y-reach)/(146.-reach),0.,1.)
    fade=blend*blend*(3.-2.*blend)*np.clip((15.-abs(x))/6.,0.,1.)
    alpha=np.asarray(image.getchannel("A"))
    image.putalpha(Image.fromarray((alpha*(1.-fade)).astype("u1")))
    return image


def all_towns():
    result=[]
    for style in range(len(STYLES)):
        p=Plan(TOWN_PIXELS,501+style)
        precinct(p,style,3)
        layout=infill(p,style)
        result.extend(town(style,tier,layout) for tier in range(4))
    return pack(result,8)


# Permanent lots have individual silhouettes, even if a workshop shares its
# roof palette with a neighboring home. The last three cells are dock covers.
LOTS = ["Farm","Smithy","Market","Courthouse","Temple School","Academy","Wineyard","Granary",
        "Weavery","Paper Mill","Porcelain Kiln","Luxury Weavery","Glassworks","Jeweler","Armory","Fishery",
        "Lumber Camp","Warehouse","Caravan Station","Trade Center","Barracks","Training Ground","Stable","Archery School",
        "Yari School","Military Academy","Gunsmith","Cannon Foundry","Library","Printing House","Tax Office","Post Station",
        "Mine","Hanok","Thatch","Maple","Pine","Dock Tile","Dock Jade","Dock Reed"]


def lot(i):
    p=Plan(80,176+i)
    if i>=40:
        # Alternate artwork only. The first 33 simulation cells remain
        # permanent IDs, including Farm (0) and Smithy (1).
        variation=(i-40)%4
        ground(p,138,["a19a4d","beae6e","967b47","aa835a"][variation])
        if i<44:
            for j in range(6):
                p.rect(-63+j*25,58,18,59,"658343" if variation%2 else "c59e32","554925",4.)
            if variation==0:roof(p,-20,-35,178,92,3,3)
            elif variation==1:
                cottage(p,-49,-39,119,70,-6,1)
                tree(p,52,-23,41,4)
            elif variation==2:
                cottage(p,-44,-31,154,81,-21,0)
                racks(p,64,-39,61,6,2)
            else:
                cottage(p,-43,-34,139,92,0,2)
                cottage(p,67,-26,86,63,38,1)
        else:
            if variation%2:roof(p,-43,-9,185,91,90,variation%3)
            else:roof(p,-11,-62,177,71,2,variation//2)
            earthen_kiln(p,55,28,58)
            p.dot(55,28,15,"ff9b2b")
            if variation%2:racks(p,58,-76,78,4,0)
            elif variation==0:racks(p,-61,28,76,6,2)
            else:cottage(p,-62,48,118,63,90,3)
        return p.finish()
    name=LOTS[i]
    if i>=37:
        if i==39:straw(p,0,-6,276,258)
        else:roof(p,0,-10,288,251,0,1 if i==38 else 0,i==38)
        return p.finish()
    if name in ("Maple","Pine"):
        tree(p,0,-6,121,2 if i==35 else 1)
        return p.finish()
    ground(p,129,"bc995d" if i%2 else "b19964")
    if name in ("Farm","Wineyard"):
        for j in range(5):
            p.rect(42+15*j,-10,11,130,"7e8241" if name=="Farm" else "466535")
            p.line([(42+15*j,-75),(42+15*j,51)],"abc066",3)
        straw(p,-41,-21,146,101,-9)
        straw(p,-30,65,112,59,3)
        if name=="Wineyard":
            for j in range(3):well(p,28+j*26,74,14)
    elif name in ("Smithy","Cannon Foundry","Gunsmith","Armory","Mine"):
        roof(p,0,-43,220,112,0,2)
        p.rect(-24,43,142,58,"655244","3b3427",7)
        for j in range(3):
            p.rect(-39,24+20*j,92,12,"9f9e89")
        if name=="Cannon Foundry":
            for x in (-38,34):p.rect(x,54,31,104,"364646","a57d36",7)
        if name=="Armory":
            roof(p,3,68,158,68,0,0)
        else:
            p.dot(67,36,49,"74482c")
            p.dot(67,36,35,"3b3130")
            p.dot(67,36,22,"d05920")
            p.dot(67,36,12,"ffd557")
    elif name in ("Market","Caravan Station","Trade Center","Tax Office","Post Station"):
        roof(p,-1,-64,187,78,0,1 if name=="Trade Center" else 0)
        plaza(p,-18,31,150)
        for j in range(3):p.rect(86,45*j-15,37,35,"c88644","713922",4)
        if name=="Tax Office":roof(p,-5,54,176,77,0,1,True)
        if name=="Post Station":straw(p,44,32,144,76,90)
    elif name in ("Porcelain Kiln","Glassworks"):
        straw(p,-66,-4,177,70,83)
        for x,y,r in [(32,-51,65),(53,44,43),(0,83,27)]:
            p.dot(x+9,y+8,r,"643627")
            p.dot(x,y,r-4,"bf7041" if i==10 else "ae946b")
            p.dot(x,y,r*.54,"f0bf75")
            p.dot(x,y,r*.42,"4c281d")
            p.dot(x,y,r*.23,"f28837")
    elif name in ("Courthouse","Temple School","Academy","Library","Military Academy"):
        if name in ("Academy","Temple School","Library"):
            academic(p,0,1,212)
            if name=="Library":roof(p,0,23,92,35)
        else:
            platform(p,0,-22,188,115)
            roof(p,0,-29,231,124,0,1,True)
            if name=="Military Academy":roof(p,0,-33,165,73,0,0,True)
            roof(p,-3,79,132,67)
        tree(p,-89,67,24,0)
    elif name in ("Barracks","Training Ground","Stable","Archery School","Yari School"):
        roof(p,0,-65,188,67,0,2)
        for x in (-86,86):
            if name=="Stable":straw(p,x,18,124,50,90)
            else:roof(p,x,18,124,50,90,3)
        if name=="Barracks":roof(p,0,81,161,67)
        elif name=="Archery School":
            for y in (16,72):
                p.dot(0,y,26,"e5c998")
                p.dot(0,y,14,"b43221")
        else:
            for j in range(4):
                p.line([(-44,j*24),(41,j*24)],"623e24",8)
                p.line([(-40,j*24-3),(40,j*24-3)],"e5b46d",4)
    elif name in ("Granary","Warehouse","Lumber Camp","Fishery"):
        if name=="Granary":straw(p,1,-37,222,110)
        else:roof(p,0,-39,216,110,0,2)
        for j in range(4):
            x=(j-1.5)*43
            if name=="Lumber Camp":p.rect(x,62,38,86,"be8c4c","62442f",5)
            elif name=="Fishery":p.rect(x,62,36,70,"91b2b9","3a4948",5)
            else:p.rect(x,62,44,42,"d0914b","835322",5)
            p.line([(x-11,49),(x+11,75)],"825c37",5)
    elif name in ("Hanok","Thatch"):
        if i==33:roof(p,0,-12,251,149,0,0)
        else:straw(p,0,-15,254,150,0)
        tree(p,75,64,43,0)
    else:
        roof(p,0,-44,224,105,0,1 if name=="Jeweler" else 0)
        fabric=["d8cdaf","c3dace","b85429","c49546","769f90","cf9a70"][i-8 if i<14 else 2]
        awning(p,-33,54,135,80,fabric)
        well(p,68,40,40)
    return p.finish()


# All paths start at the one surveyed access lane. Branches join the main
# road at its nearest actual point after smoothing. Every quarter owns its
# own plot coordinates, so a changed road never runs under a future workshop.
DISTRICT_ROADS=[
    [[(-70,-4),(-27,-44),(14,-51),(45,-12),(31,42),(-21,51),(-44,28),(-20,-8)]],
    [[(-55,4),(-28,-19),(21,-24),(68,-8)], [(-30,-18),(-9,10),(-13,40),(-37,66)],[(17,-24),(42,3),(50,46)]],
    [[(-56,15),(-35,49),(23,51),(58,11),(39,-38),(-8,-57),(-58,-39)]],
    [[(-60,16),(-20,21),(21,5),(79,-12)], [(-19,20),(-20,-29),(-5,-66)]],
    [[(-36,4),(40,3),(63,9)],[(-36,4),(-40,-31),(-12,-66)],[(33,3),(26,36),(5,69)]],
    [[(-63,-14),(-23,-58),(22,-58),(35,-25),(-3,-8),(-34,4),(-18,50),(36,59)]],
    [[(-69,6),(-39,3),(-20,34),(24,49),(71,31)], [(-39,3),(-9,-32),(41,-59)]],
    [[(-61,-26),(-14,-16),(50,39)], [(-14,-16),(14,-47),(47,-55)],[(22,14),(-2,47),(-41,55)]],
    [[(-64,-14),(-26,-6),(-10,30),(25,59)], [(-27,-6),(11,12),(69,-19)]],
    [[(-72,7),(-53,42),(-12,63),(35,46),(54,12)], [(-51,40),(-14,28),(-4,-7),(-26,-41)]],
    [[(-49,13),(6,-14),(41,-53)], [(-12,-5),(17,19),(35,62)],[(-52,10),(-78,-27)]],
    [[(-54,-11),(-29,21),(15,12),(30,-37),(7,-71)],[(16,12),(48,-2),(72,20)]]]


def district_layout(index):
    rng=np.random.default_rng(98671+index)
    lanes=[]
    for j,path in enumerate(DISTRICT_ROADS[index]):
        pts=[(x*.01,y*.01) for x,y in path]
        if j:pts[0]=min(lanes[0],key=lambda pt:math.dist(pt,pts[0]))
        else:pts=[(-.975,0)]+pts
        lanes.append(np.round(curve(pts,3),5).tolist())
    # Reserve the full diagonal of every square plot. Select larger roadside
    # lots first. Smaller protected sites and households fill the gaps later.
    xy=rng.uniform(-1,1,(7100,2))
    xy=xy[(xy*xy).sum(axis=1)<.94**2]
    radial=np.sqrt((xy*xy).sum(axis=1))
    width=.986-radial
    station=np.zeros(len(xy),dtype=int)
    nearest=np.full(len(xy),2.)
    road=np.zeros(len(xy),dtype=int)
    for route,path in enumerate(lanes):
        for j,(a,b) in enumerate(zip(path,path[1:])):
            u,v=np.subtract(b,a)
            x,y=xy[:,0]-a[0],xy[:,1]-a[1]
            along=np.clip((x*u+y*v)/max(1e-8,u*u+v*v),0.,1.)
            distance=np.hypot(x-along*u,y-along*v)
            selected=distance<nearest
            nearest[selected]=distance[selected]
            station[selected]=j
            road[selected]=route
    width=np.minimum(width,nearest-.032)
    slots=[]
    cottages=[]
    for i in range(72+31):
        target=[.152,.113,.083,.061,.041][int(i>=9)+int(i>=22)+int(i>=49)+int(i>=72)]
        # Some districts follow one long approach, others have a market on
        # each branch. The goal is a spread of useful setbacks, not a ring.
        priority=np.minimum(width,target)-.038*radial-.156*nearest+rng.uniform(-.021,.021,len(xy))
        priority[width<target*.84]=-2.
        k=np.argmax(priority) if priority.max()>-2. else np.argmax(width)
        radius=min(width[k],target*rng.uniform(.91,1.08))-.002
        if radius<.029:
            if i>=72:continue
            raise ValueError(f"No free building pad in plan {index}/{i}")
        x,y=xy[k]
        route,step=int(road[k]),int(station[k])
        a,b=lanes[route][step:step+2]
        heading=math.atan2(b[1]-a[1],b[0]-a[0])
        heading+=rng.choice([0.,0.,0.,.5*math.pi])+rng.uniform(-.17,.17)
        if i<72:
            slots.append([*np.round([x,y,radius*1.391,heading],5).tolist(),route,step])
        else:
            cottages.append([*np.round([x,y,radius*1.75,heading],5).tolist(),route])
        width=np.minimum(width,np.hypot(xy[:,0]-x,xy[:,1]-y)-radius-.002)
    return dict(lots=slots,lanes=lanes,cottages=[cottages])


def district_assignments(layouts):
    cfg=json.loads((OUT/"coasts.json").read_bytes())
    placed={}
    for row in sorted(cfg,key=lambda r:(-len(r["neighbors"]),r["name"])):
        n=row["name"]
        rng=random.Random("quarter/"+n)
        rank=[rng.random() for _ in layouts]
        for other in cfg:
            if other["name"] not in placed:continue
            d=math.dist(row["center"],other["center"])
            weight=20 if other["name"] in row["neighbors"] else max(0.,2.8-d/34.)
            rank[placed[other["name"]][0]]-=weight
        chosen=max(range(len(rank)),key=rank.__getitem__)
        placed[n]=[chosen,rng.choice([1,-1]),rng.randrange(8)]
    return dict(sorted(placed.items()))


def plot_orders(layout,index):
    # Reorder *addresses*, not the building or level IDs. Give the first
    # farm and smithy prominent, distinct plots on every variant.
    first=addresses(layout)
    ranking=sorted(range(72),key=lambda j:-layout["lots"][j][2])
    variants=[first]
    for i in range(1,8):
        rng=random.Random(index*324+i)
        other=first[:]
        for lo,hi in ((0,9),(9,22),(22,49),(49,72)):
            group=ranking[lo:hi]
            to=group[:]
            rng.shuffle(to)
            swaps=dict(zip(group,to))
            other=[swaps.get(v,v) for v in other]
        for k in (0,1):
            target=ranking[(i+k*4)%9]
            at=other.index(target)
            other[k],other[at]=other[at],other[k]
        assert sorted(other)==list(range(72))
        variants.append(other)
    return variants


def quarter(layout,index):
    """Neutral household parcels beneath the occupied workshop plots.

    At 24x a full-size district is about 260 px across. Bake the footpaths
    and ordinary thatched cottages here instead of drawing many tiny meshes.
    """
    p=Plan(288,1304+index)
    ground(p,[91,111,97,96,109,91,105,107,99,90,101,93][index],
           ["8c984e","a78f58","9b904a","ac9c5e","9f8558","8c814f"][index%6])
    for j,row in enumerate(layout["lots"]):
        x,y,w,a,route,station=row
        extent=math.hypot(x,y)
        if extent>.6 and (j>30 or j%3==index%3):continue
        if extent>.76 and math.sin(index+4*math.atan2(y,x))<.17:continue
        x,y,w=x*160,y*160,w*157
        p.t=(x,y,math.cos(a),math.sin(a))
        fill=p.r.choice(["a29a52","bda36d","c09c60","a69d65","968845"])
        p.rect(0,0,w,w*.93,fill,"89723e",.75)
        if (j+index)%7==0 and route==0:
            for u in (-.28,0,.28):
                for v in (-.25,.04,.32):
                    p.dot(u*w,v*w,w*.105,"5b702c")
                    p.dot(u*w-.3,v*w-.5,w*.075,"a5b052")
        elif j%5 in (0,1,3):
            for u in (-.34,-.17,0,.17,.34):
                p.line([(u*w,-w*.35),(u*w,w*.35)],"77904b" if j%3 else "c3ac63",.112*w)
                p.line([((u-.04)*w,-w*.35),((u-.04)*w,w*.35)],"a3b064",.036*w)
        else:
            p.rect(0,0,w*.85,w*.81,"b29657")
            for step in range(6):
                p.dot(p.r.uniform(-.35,.35)*w,p.r.uniform(-.35,.35)*w,.9,"d7ba78")
        p.t=(0,0,1,0)
        if j%5==1:
            # Narrow field paths toward the nearest branching lane.
            target=np.array(layout["lanes"][route][station])*160.
            start=np.array([x,y])
            if np.linalg.norm(start-target)<65:
                p.line([start,(start+target)*.5+(1.,-2.),target],"d3b377",2.4)
    for lane in layout["lanes"]:
        street(p,[(x*160.,y*160.) for x,y in lane],5.,False)
    for j,row in enumerate(sum(layout["cottages"],[])):
        x,y,w,a,_=row
        x,y,w=x*160,y*160,w*157
        if j%7 in (2,4) or (math.hypot(x,y)>120 and p.r.random()<.58):continue
        if j%7==0:
            roof(p,x,y,w*.95,w*.61,a/DEG,3 if j%2 else 0)
        elif j%7 in (1,5):
            straw(p,x,y,w*.94,w*.61,a/DEG)
        else:
            tree(p,x,y,w*.5,p.r.choice([0,1,1,4,0,3]))
    return p.finish()


def addresses(layout):
    # Reserve the most legible plots for the first levels of productive
    # buildings. Subsequent upgrades occupy independent, permanent slots.
    large=sorted(range(72),key=lambda j:-layout["lots"][j][2])
    priority=[0,1,5,25,2,3,19,4,20,7,10,33,34,46,47,59,60]
    placements=[None]*72
    for i,slot in zip(priority,large):
        placements[i]=slot
    remaining=sorted(large[len(priority):])
    for i,j in enumerate(k for k in range(72) if placements[k] is None):
        placements[j]=remaining[i*17%len(remaining)]
    assert sorted(placements)==list(range(72))
    return placements


def pack(sprites,cols,round_pad=True):
    side=sprites[0].width
    atlas=Image.new("RGBA",(cols*side,side*(len(sprites)//cols)))
    y,x=(np.indices((side,side))+.5-side*.5)/(side*.5)
    dist=np.hypot(x,y)
    for i,cell in enumerate(sprites):
        if round_pad:
            alpha=np.asarray(cell.getchannel("A"))
            if np.any((dist>1.015)&(alpha>80)):
                raise ValueError(f"Outside reserved disk: tile {i}")
            cell.putalpha(Image.fromarray((alpha*np.clip((.995-dist)*160.,0,1)).astype("u1")))
        atlas.paste(cell,((i%cols)*side,(i//cols)*side))
    return atlas


def encoded(image):
    """Mipmapped atlas. Dilate transparent edges offline before GPU upload."""
    w,h=image.size
    raw=bytearray()
    while True:
        pixels=np.array(image)
        # Fill zero-alpha pixels beside roofs to avoid black rims under filtering.
        targets=pixels[:,:,3]==0
        for axis,offset in ((0,-1),(0,1),(1,-1),(1,1)):
            shifted=np.roll(pixels,offset,axis=axis)
            mask=targets & (shifted[:,:,3]!=0)
            pixels[mask,:3]=shifted[mask,:3]
        raw+=pixels.tobytes()
        if image.size==(1,1):break
        image=image.resize((max(1,image.width//2),max(1,image.height//2)),Image.Resampling.LANCZOS)
    return struct.pack("<II",w,h)+raw


def files():
    layouts=[district_layout(index) for index in range(len(DISTRICT_ROADS))]
    art={FLAG:banner(),
         OUT/"buildings_neighborhoods.bin":pack([quarter(row,i) for i,row in enumerate(layouts)],4),
         OUT/"architecture_towns.bin":all_towns(),
         OUT/"monuments_courts.bin":pack([historic(name) for name in MONUMENTS],4),
         OUT/"architecture_forts.bin":pack([fort(i) for i in range(4)],4),
         OUT/"buildings_joseon.bin":pack([lot(i) for i in range(48)],8,False)}
    for path,image in art.items():
        if path!=FLAG:
            yield path,encoded(image)
            continue
        data=io.BytesIO()
        image.save(data,format="PNG",compress_level=8)
        yield path,data.getvalue()
    meta={"monuments":MONUMENTS,"lots":LOTS,"plots":[addresses(l) for l in layouts],
          "town_names":STYLES,"town_choices":assign_towns(),"town_smoke":CHIMNEYS,
          "districts":district_assignments(layouts),
          "district_layouts":[dict(lots=[r[:4] for r in l["lots"]],lanes=l["lanes"]) for l in layouts],
          "plot_orders":[plot_orders(l,i) for i,l in enumerate(layouts)],
          "town_thresholds":[3,6,10],"lot_thresholds":[1,4,10,20]}
    yield OUT/"architecture.json",(json.dumps(meta,separators=(",",":"))+"\n").encode()


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    for path,data in files():
        if args.check:
            if path.read_bytes()!=data:raise SystemExit(f"Obsolete art: {path.name}")
        else:path.write_bytes(data)
        print(path.name,len(data),hashlib.sha256(data).hexdigest()[:10])
