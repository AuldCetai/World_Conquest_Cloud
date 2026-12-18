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
    if n<16:
        # Civic sites have their own ground plan. Link the southern verge
        # to a yard or garden path, keeping the outer canopy inside the site.
        def path(points,width=10):
            for w,c in ((width+4,'#93764f'),(width,'#d7b984')):
                brush.line(points,fill=c,width=w,joint='curve')
        def clearing(x,y,a,b):
            for _ in range(110):
                theta=rng.random()*math.tau
                k=rng.random()**.5
                px=x+a*k*math.cos(theta)
                py=y+b*k*math.sin(theta)
                oval(px,py,rng.uniform(8,16),rng.choice(('#9e875a','#ae925e','#b49a67','#ae9466')))
        def grove(x,y,r=12):
            for _ in range(7):
                tree(x+rng.randrange(-14,15),y+rng.randrange(-16,17),rng.uniform(.55,1)*r)
        def pond(points,width):
            for offset,c in ((10,'#c7af78'),(4,'#3b5342'),(0,'#42716b'),(-8,'#619183')):
                w=width+offset
                brush.line(points,fill=c,width=w)
                for x,y in points:oval(x,y,w*.5,c)
            for x,y in points:
                for _ in range(9):
                    a,b=x+rng.randrange(-9,8),y+rng.randrange(-9,8)
                    line(a,b,a+5,b,'#87a898')
        def hall(x,y,w,h,tile):
            terrace(x,y,w+4,h+4)
            roof(x,y,w,h,tile)
            roof(x,y-3,w-7,h-6,tile)
        def fence(x,y,a,b):
            for dy,w,c in ((4,6,shadow),(0,5,'#785435'),(-2,2,'#d5af74')):
                line(x,y+dy,a,b+dy,c,w)
            for i in range(10):
                t=i/9
                oval(x+(a-x)*t,y+(b-y)*t,2,light)
        # Soft soil and tree shadows break up the transition to the biome.
        for _ in range(340):
            angle=rng.random()*math.tau
            k=rng.random()**.5
            r=(91+10*math.cos(3*angle+n)+6*math.sin(5*angle+n))*k
            oval(128+r*math.cos(angle),122+r*math.sin(angle),rng.uniform(4,13),
                 rng.choice(('#78713d9f','#716d36be','#63673dc0','#8c824aa8')))
        clearing(128,130,62 if n%3 else 78,72 if n%3 else 54)
        path([(128,239),(128,205),(128 if n in (0,1,3,5,8,11) else 108+n*7%40,164),(128,118)],14)
        if n==0:  # ancestral hall, ceremonial gateway and incense court
            for x in (58,198):
                grove(x,75)
                roof(x,136,12,36)
                tree(x,180,11)
            hall(128,81,48,20,'#5b6663')
            for x in (98,158):tower(x,136,11,frame,1)
            roof(128,183,34,11,frame)
        elif n==1:  # school, crescent pool and bridge
            grove(64,84);grove(181,187);grove(144,43)
            path([(70,115),(168,115),(197,140)])
            pond([(83,158),(105,174),(138,178),(166,169)],26)
            box(128,177,10,26,shadow)
            for y in range(150,205,5):line(119,y,137,y,light,4)
            hall(139,80,40,18,teal)
            roof(65,118,16,28);roof(196,128,12,23)
        elif n in (2,15):  # relay stables or open horse pens
            grove(66,167);grove(170,59)
            clearing(119,109,66,50)
            for a,b in [((54,130),(58,74)),((59,73),(130,55)),((131,56),(158,112)),((157,112),(91,135))]:
                fence(*a,*b)
            for _ in range(8):
                x,y=rng.randint(75,135),rng.randint(80,115)
                oval(x+2,y+2,5,shadow);line(x-4,y-2,x+4,y+1,rng.choice([light,frame,'#ac733b']),5)
            roof(187,129,19,44)
            if n==2:
                roof(112,66,42,16,frame);roof(92,174,21,14)
            else:
                for x in (145,177):roof(x,181,14,9,'#b5783c')
                grove(47,116,8)
        elif n in (3,5,11):  # bell pavilion, hillside monastery, incense shrine
            for x,y in [(51,120),(77,60),(187,66),(195,164),(72,179)]:grove(x,y)
            if n==3:
                terrace(128,114,47,45)
                for i in range(3):roof(128,114-3*i,48-9*i,39-9*i,'#4e685f')
                for y in range(165,186,4):line(111,y,145,y,light,3)
            elif n==5:
                hall(116,73,43,17,frame)
                tower(165,141,33,tilegray,5)
                roof(77,139,17,30);roof(126,195,26,10,teal)
            else:
                for x,y in ((105,86),(162,106),(83,149)):
                    tower(x,y,27 if x==105 else 21,teal,3)
                roof(142,170,28,12,frame)
        elif n in (4,12):  # terraced tea rows or a dense bamboo grove
            pond([(156,63),(184,96),(183,138),(166,156)],33)
            for j in range(5):
                if n==4:
                    pts=[(x,84+15*j-13*math.cos((x-97)*.038)) for x in range(47,138,4)]
                    brush.line(pts,fill=shadow,width=11)
                    for x,y in pts:
                        oval(x,y-2,5,'#526428');oval(x-1,y-4,3,rng.choice(['#97a44b','#899740']))
                else:
                    grove(63+j*10,74+j*16,17)
            grove(186,159);grove(125,52)
            if n==4:
                roof(98,175,29,14);roof(160,113,16,21,teal)
            else:
                path([(122,174),(149,123),(170,83)],8)
                tower(155,113,31,teal,3);roof(124,187,27,10)
        elif n in (6,9,13):  # textile studios, salt sheds, canal stalls
            grove(95,55);grove(76,178)
            path([(62,130),(194,125)])
            if n==13:
                pond([(181,59),(163,101),(161,142),(184,187)],34)
                box(164,125,34,9,shadow)
                for x in range(130,200,5):line(x,117,x,133,light,3)
                for j in range(4):roof(122,76+29*j,18,11,(frame,teal,gold,tilegray)[j])
                roof(68,111,19,30)
            elif n==9:
                for x,y in ((84,101),(156,77),(156,114),(174,161)):roof(x,y,31,14)
                for x,y in ((85,149),(104,140),(109,157)):
                    oval(x+3,y+4,10,shadow);oval(x,y,9,'#eee3c5')
            else:
                roof(90,87,42,18,teal);roof(181,111,21,39);roof(128,183,32,12)
                for x,c in zip(range(72,144,14),[frame,light,teal,gold,'#a15038']):
                    box(x+3,136,6,19,shadow);box(x,133,5,19,c);line(x-3,115,x+3,115,light,2)
        elif n==7:  # sawpit and timber stacks
            for x,y in [(58,94),(179,73),(88,187),(194,145)]:grove(x,y,14)
            roof(110,80,37,17);roof(173,146,18,32,frame)
            for x,y in [(58,119),(88,153)]:
                for j in range(5):
                    a=x+rng.randint(-6,6);b=y+j*6
                    line(a,b+2,a+45,b-5,shadow,7);line(a,b,a+45,b-7,'#ad733e',4)
                    line(a,b-1,a+45,b-8,light);oval(a,b,2,light)
        elif n==8:  # staggered clan courtyards
            grove(76,70);grove(189,171)
            for x,y in ((95,136),(164,91)):
                terrace(x,y,36,35)
                roof(x,y-23,31,11)
                for a in (x-25,x+25):roof(a,y+9,9,18)
            roof(127,192,25,10,frame)
        elif n==10:  # tiled receiving hall and raised round granaries
            grove(51,120);grove(163,55)
            for x,y in ((87,79),(119,127),(178,115),(77,158)):
                oval(x+3,y+6,25,shadow)
                for i in range(16):
                    a=i*math.pi/8
                    polygon([(x,y),*( (x+24*math.cos(b),y+24*math.sin(b)) for b in (a,a+math.pi/8) )],
                            mix('#bc924a',1-.3*math.sin(a)-.13*math.cos(a)))
                oval(x,y,6,frame);oval(x-1,y-2,4,light)
            roof(160,176,35,14)
        else:  # kiln yard with varying firing pits, clay and drying shed
            grove(86,65);grove(199,133)
            for x,y,r in ((82,122,31),(142,78,22),(155,144,26)):
                oval(x+4,y+6,r+3,shadow);oval(x,y,r,'#984d33');oval(x-3,y-4,r*.83,'#d18a51')
                oval(x-2,y-2,r*.56,'#793823');oval(x,y,r*.4,'#342b26')
                for i in range(8):
                    a=math.pi*i/4
                    oval(x-3+.68*r*math.cos(a),y-3+.68*r*math.sin(a),2,light)
            roof(113,188,39,12)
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
