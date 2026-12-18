"""Procedural top-down courtyard and beacon atlas for the in-game heritage layer.
Build once. Packed RGBA mip levels are streamed as one texture by Godot.
"""
import math
from random import Random
from PIL import Image,ImageDraw,ImageColor
from ming_survey import OUT
S=256
def stamp(n):
    rng=Random(n+1400)
    canvas=Image.new("RGBA",(S,S))
    brush=ImageDraw.Draw(canvas,'RGBA')
    def mix(color,k):
        return tuple(min(255,max(0,int(v*k))) for v in ImageColor.getrgb(color))
    def box(x,y,a,b,c):brush.rectangle((x-a,y-b,x+a,y+b),fill=c)
    def oval(x,y,r,c):brush.ellipse((x-r,y-r,x+r,y+r),fill=c)
    def polygon(points,c):brush.polygon(points,fill=c)
    def line(x,y,a,b,c,w=1):brush.line((x,y,a,b),fill=c,width=w)
    shadow='#42362e'; frame='#754637'; light='#f4d197'; gold='#cc8432'; teal='#487771'
    stone='#988976'; tilegray='#51616a'
    def roof(x,y,w,h,tile=tilegray):
        # Tiled hips, red posts, projecting ridges and small upturned ends.
        a=min(h*.84,w*.59)
        box(x+3,y+5,w+2,h+2,shadow)
        box(x,y,w,h,frame)
        box(x,y,w-1,h-1,light)
        box(x,y,w-1,h-2,mix(tile,.7))
        nw=(x-w,y-h);ne=(x+w,y-h);sw=(x-w,y+h);se=(x+w,y+h)
        west=(x-w+a,y);east=(x+w-a,y)
        for quad,k in [([nw,ne,east,west],1.22),([nw,west,sw],1.08),([sw,west,east,se],.83),([ne,se,east],.65)]:
            polygon(quad,mix(tile,k))
        for j in range(3,int(w*2)-2,4):
            q=x-w+j
            d=min(h,min(j,2*w-j)*h/a)
            line(q,y-h,q,y-h+d,mix(tile,1.04))
            line(q,y+h,q,y+h-d,mix(tile,.64))
        trim='#e6b96b' if tile==gold else '#b2ae98'
        for p,q in [(nw,west),(sw,west),(ne,east),(se,east),(east,west)]:
            brush.line([p,q],fill=trim,width=2)
        for p,q in (nw,ne,sw,se,*[west,east]):
            oval(p,q,1.75,trim)
    def tower(x,y,r,style,levels):
        oval(x+6,y+8,r+2,shadow)
        for z in range(levels):
            size=r*(1-.76*z/levels)
            pts=[(x+size*math.cos(j*math.pi/4+.3927),y+size*math.sin(j*math.pi/4+.3927)) for j in range(8)]
            for j in range(8):
                polygon([(x,y),pts[j],pts[j-1]],mix(style,.91-.35*math.sin(.7854*j)))
                brush.line([pts[j],pts[j-1]],fill=light,width=2)
                brush.line([pts[j],(x,y)],fill=mix(style,1.44),width=1)
            y-=1
        oval(x,y,5,shadow);oval(x-1,y-2,4,'#e9b64c');oval(x-2,y-3,2,'#fff0c8')
    def tree(x,y,r):
        color=rng.choice(['#495332','#546537','#555f2b','#49634a'])
        oval(x+3,y+4,r,'#473f2d')
        for _ in range(13):
            dx,dy=rng.uniform(-.7,.7),rng.uniform(-.7,.7)
            oval(x+r*dx,y+r*dy,r*.49,mix(color,1.08-.35*dy-.12*dx))
    def terrace(x,y,w,h):
        for d,c in [(4,shadow),(3,'#b1a184'),(0,'#e7d5a5'),(-3,'#b6a281')]:box(x,y,w+d,h+d,c)
    def wall(x,y,w,h,c=stone):
        box(x+3,y+5,w+1,h+1,shadow)
        box(x,y,w,h,c)
        line(x-w,y-h,x+w,y-h,mix(c,1.48),3)
        line(x-w,y-h,x-w,y+h,mix(c,1.35),3)
        for i in range(-int(w)+2,int(w),9):
            for d in (-1,1):box(x+i,y+d*h,2,2,mix(c,1.34))
        for i in range(-int(h)+2,int(h),9):
            for d in (-1,1):box(x+d*w,y+i,2,2,mix(c,1.34))
    if n>=30:
        gate=n in (31,32,34,35)
        major=n in (32,35)
        stone='#ab8252' if n>=33 else '#81827a'
        wall(128,128,92,70 if gate else 92,stone)
        if gate:
            box(128,128,17,85,'#745437')
            box(128,128,11,88,'#c7a779')
            for x in (74,182):
                wall(x,128,32,48,stone)
                roof(x,128,25,37,'#454e54')
            if major:
                roof(128,128,72,35,'#904a33')
                roof(128,124,57,23,'#4e5e62')
                for x in (49,207):
                    for y in (67,188):roof(x,y,12,12,frame)
            else:roof(128,126,56,28)
        else:
            wall(128,128,64,64,stone)
            for x in (80,176):
                for y in (80,176):box(x,y,9,10,shadow)
            box(128,128,29,29,'#53382b')
            for y in range(107,154,9):
                line(106,y,150,y+1,'#b07a4a',6)
        return canvas
    for _ in range(290):
        x,y=rng.uniform(29,227),rng.uniform(34,222)
        oval(x,y,rng.uniform(3,10),rng.choice(['#79723b','#7f773e','#727344','#8c824a']))
    box(128,130,86,87,shadow)
    box(126,127,85,87,'#d7c498')
    box(126,127,79,80,'#ad9268')
    for _ in range(280):
        x,y=rng.randrange(49,203),rng.randrange(49,202)
        line(x,y,x+2,y,rng.choice(['#a2855e','#b89c74','#bea37b']))
    box(128,144,9,91,'#d7bf92')
    box(128,126,76,6,'#cfb487')
    for x in (62,191):
        for y in (60,101,149,190):tree(x,y,9)
    for y in (41,212):roof(126,y,31,9,frame)
    if n in (16,17,25,26,27,0,1,8):
        tile=gold if n==16 else teal if n in (25,27) else '#5b6065'
        for x in (64,188):
            for y in (86,158):roof(x,y,12,26)
        for y,w,h in [(74,38,14),(121,42,18),(176,32,13)]:
            terrace(126,y,w+4,h+4)
            roof(126,y,w,h,tile)
            if n>=16:roof(126,y-3,w-7,h-6,tile)
        for x in (43,209):
            for y in (44,210):
                if n>=16:roof(x,y,10,10,tile)
        if n==16:roof(126,211,38,10,gold)
    elif n in (3,18,19,20,21,22,29):
        style=gold if n in (29,22) else '#766557' if n==19 else '#696f69'
        terrace(126,128,58,56)
        if n in (18,3):
            for k in range(3):roof(126,126-3*k,62-10*k,42-9*k,'#4e685f')
        elif n in (21,20):
            roof(126,79,33,12,teal)
            for x in (86,166):tower(x,150,29,style,4)
            if n==20:tower(126,103,34,'#c5b999',6)
        else:
            tower(126,124,57,style,6)
            for x in (68,184):roof(x,183,12,10)
    elif n in (4,5,11,12,23,24):
        for r,c in [(39,'#dac794'),(35,'#385a56'),(30,'#528276'),(23,'#679584')]:
            for x,y in [(96,104),(109,141),(144,146)]:oval(x,y,r,c)
        line(95,58,98,174,'#765031',12)
        for y in range(65,174,5):line(90,y,102,y,'#dcb480',3)
        roof(156,79,41,20,teal)
        tower(95,119,21,frame,2)
        for _ in range(16):tree(rng.choice([55,177])+rng.randrange(19),rng.randrange(68,184),7)
        if n in (5,11):tower(147,154,29,tilegray,3)
    elif n in (14,28):
        for x in (82,158):
            for y in (80,138):
                oval(x+3,y+6,25,shadow); oval(x,y,21,'#a25236');oval(x-2,y-3,17,'#ce885a');oval(x-3,y-4,9,'#773d2b');oval(x-3,y-4,6,'#3c3225')
        roof(121,182,56,11,tilegray)
    else:
        for x in (82,166):
            for y in (79,122,165):
                if x==166 and n in (2,15) and y==122:continue
                roof(x,y,27,13,rng.choice([frame,tilegray,teal]) if n in (6,13) else tilegray)
    return canvas

def bake():
    atlas=Image.new('RGBA',(S*6,S*6))
    for n in range(36):atlas.paste(stamp(n),(n%6*S,n//6*S))
    with (OUT/'precincts.bin').open('wb') as stream:
        while True:
            stream.write(atlas.tobytes())
            if atlas.width==1:break
            side=max(1,atlas.width//2)
            atlas=atlas.resize((side,side),Image.Resampling.BOX)
if __name__=='__main__':bake()
