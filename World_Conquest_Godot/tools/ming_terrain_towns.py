"""Bake the campaign's top-down Ming settlement atlas and road batches."""
from collections import defaultdict
from pathlib import Path
import argparse
import json
import math
import random
import struct
import zlib

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import shapely as geo

ROOT = Path(__file__).resolve().parents[1] / "data/regions/ming"
COLS = 11
SIZE = 160
SEATS = 6
VARIANTS = 16
PRIMARY = SEATS + 5*VARIANTS
OUTSKIRTS = (COLS*COLS-PRIMARY)//5
SHEET = 160
HALO = 20
TILE = [(86,96,98), (83,92,95), (99,103,101), (86,96,93), (115,118,113)]
VERMILION = (145,64,42)
JADE = (56,113,98)
GOLD = (218,142,40)


def tone(c,k=1.,v=0):
    return tuple(max(0,min(255,round(s*k+v))) for s in c)


def district_kind(site):
    group = dict(Plains=0,Hills=2,Mountains=4)[site['terrain']]
    return group+int(group<4 and site['site'][1]>1940)


def town(slot):
    rng = random.Random(12731+slot*1961)
    capital, imperial, annex = slot<SEATS, slot==0, slot>=PRIMARY
    group, plan = divmod(slot-PRIMARY,OUTSKIRTS) if annex else divmod(slot-SEATS,VARIANTS)
    south = group in (1,3,4)
    scale = 2 if not capital else 3
    size = scale*256
    surface = Image.new("RGBA",(size,size))
    draw = ImageDraw.Draw(surface)
    def xy(x,y):
        return (int((128+x)*scale),int((128+y)*scale))
    def path(line,c,w):
        draw.line([xy(x,y) for x,y in line],c,width=max(1,int(scale*w)),joint='curve')
    def poly(pts,c):
        draw.polygon([xy(x,y) for x,y in pts],c)
    def box(x,y,w,h,c):
        draw.rectangle([xy(x-w/2,y-h/2),xy(x+w/2,y+h/2)],c)
    def dot(x,y,r,c):
        draw.ellipse([xy(x-r,y-r),xy(x+r,y+r)],c)

    # Curved hipped roofs, projecting eaves, hip ribs, painted ridge caps.
    def roof(x,y,w,h,body,rotation=0,monument=False):
        co,si = math.cos(rotation),math.sin(rotation)
        def local(a,b):
            return x+co*a*w-si*b*h,y+si*a*w+co*b*h
        a,b,c,d = [local(i,j) for i,j in [(-.55,-.56),(.55,-.56),(.55,.56),(-.55,.56)]]
        n,e,s,v = [local(i,j) for i,j in [(0,-.45),(.45,0),(0,.45),(-.45,0)]]
        l,r = local(-.29,0),local(.29,0)
        outline = [a,n,b,e,c,s,d,v,a]
        shadow=min(3.,h*.15)
        poly([(px+.7*shadow,py+1.25*shadow) for px,py in outline],(55,40,25,206))
        path(outline,(44,37,29),1.85 if monument else 1.24)
        poly([a,n,b,r,l],tone(body,1.26,9))
        poly([b,e,c,r],tone(body,.65))
        poly([c,s,d,l,r],tone(body,.83))
        poly([d,v,a,l],tone(body,1.04))
        border = (246,200,112) if monument else tone(body,1.28,24)
        for j in np.arange(-.235,.26,.074):
            path([local(j,-.397),local(j,.40)],tone(body,.74),.38)
        for u,w1 in ((a,l),(b,r),(d,l),(c,r)):
            path([u,w1],tone(body,1.1,14),.86)
        path([l,r],border,1.28 if monument else .83)
        if monument:
            for px,py in [a,b,c,d,l,r]:
                dot(px,py,.92,(255,208,112))
            path([d,s,c],(163,58,35),1.4)

    def tree(x,y,r):
        dot(x+1.3,y+1.8,r,(46,46,26,210))
        dot(x,y,r,(34,62,43))
        pale = rng.randrange(82,137) if south else rng.randrange(99,148)
        for _ in range(10):
            a = rng.uniform(0,math.tau)
            d = r*rng.uniform(.25,.68)
            c=(pale-43,pale-10,pale//2) if south else (pale-24,pale-13,pale//2)
            dot(x+d*math.cos(a),y+d*math.sin(a),rng.uniform(.26,.46)*r,tone(c,rng.uniform(.86,1.10)))
        dot(x-r*.28,y-r*.27,.42*r,(pale,pale+17,pale//2+15))

    def pagoda(x,y,r):
        dot(x+1.6,y+2.,r+2,(53,41,23))
        for t in (1.,.72,.44):
            rim = [(x+math.cos(k*math.pi/4)*r*t,y+math.sin(k*math.pi/4)*r*t) for k in range(8)]
            for k,pt in enumerate(rim):
                poly([pt,rim[k-1],(x,y)],tone(VERMILION,.94-.41*math.sin(k*math.pi/4)))
                path([pt,(x,y)],(240,183,83),.73)
            path(rim+[rim[0]],(75,41,27),.94)
        dot(x,y,1.52,(255,206,93))

    def courtyard(x,y,w,h):
        base = rng.choice(TILE)
        if not south and rng.random()<.30: base = (135,103,76)
        box(x+1,y+1,w,h,(86,70,48))
        box(x,y,w,h,(211,185,139))
        roof(x,y-h*.28,w*.89,h*.34,base)
        for sign in (-1,1):
            if rng.random()<.13: continue
            roof(x+w*.36*sign,y+h*.13,h*.51,w*.19,tone(base,rng.uniform(.80,1.02)),math.pi/2)
        if rng.random()<.5:
            roof(x,y+h*.33,w*.43,h*.17,tone(base,.8))
        if rng.random()<.6:
            tree(x-2,y+2,rng.uniform(1.7,3.8))

    def district():
        nonlocal surface,draw
        # Each line is a settlement spine. Interior bends and branches move
        # the shop fronts off the regular compass axes of the imperial seats.
        plans = [
            [(-97,-18),(-17,41),(32,-38),(97,14)],
            [(-86,53),(-56,-9),(-36,-41),(79,-28)],
            [(-68,-67),(-80,71),(39,50),(88,-36)],
            [(-90,-32),(-48,31),(70,-6),(55,68)],
            [(-92,8),(-44,66),(30,14),(89,-33)],
            [(-98,16),(-59,-60),(61,-43),(89,35)],
            [(-89,-48),(-48,-24),(13,42),(89,11)],
            [(-90,19),(10,32),(13,30),(51,-81)],
            [(-65,76),(-83,-71),(70,-82),(77,17)],
            [(-93,-16),(-6,-13),(34,-45),(83,21)],
            [(-72,-53),(-38,-2),(-8,77),(85,31)],
            [(-96,-2),(-49,-21),(43,16),(88,47)],
            [(-72,64),(-12,10),(-27,-72),(64,-66)],
            [(-86,-44),(-29,55),(11,70),(76,-52)],
            [(-95,3),(-1,43),(36,13),(88,-31)],
            [(-84,33),(-3,19),(-14,-67),(89,-20)]]
        family = (plan + group*3) % len(plans)
        mirror = rng.choice([-1,1])
        abcd = [(x,y*mirror) for x,y in plans[family]]
        if annex:
            abcd = [(x*.80,y*.77) for x,y in abcd]
        def bend(control,t):
            w=[(1.-t)**3,3*t*(1.-t)**2,3*t*t*(1.-t),t**3]
            return tuple(sum(p[j]*a for p,a in zip(control,w)) for j in (0,1))
        def on(control,t):
            p,q = bend(control,max(0.,t-.006)),bend(control,min(1.,t+.006))
            return *bend(control,t),math.atan2(q[1]-p[1],q[0]-p[0])
        def offset(x,y,a,u,v):
            return x+math.cos(a)*u-math.sin(a)*v,y+math.sin(a)*u+math.cos(a)*v

        # A gently swept lane, a branch, or several clusters climbing a spur.
        streets = [abcd]
        if not annex:
            for j in range(1+int(plan in (1,5,7,9,13,14))):
                t = rng.uniform(.26,.65) if not j else .78
                x,y,a = on(abcd,t)
                a += (1 if (plan+j)%2 else -1)*rng.uniform(.83,1.76)
                u,v = math.cos(a),math.sin(a)
                length = 88.-(x*u+y*v)
                streets.append([(x,y),offset(x,y,a,length*.42,0),
                                offset(x,y,a,length*.67,rng.uniform(-22,22)),
                                offset(x,y,a,length,rng.uniform(-9,9))])
        lines = [[bend(st,i/34.) for i in range(35)] for st in streets]
        footprints = []
        foliage = []
        def available(x,y,r):
            if math.hypot(x,y)+r>117: return False
            if any((u-x)**2+(v-y)**2 < (.95*(r+k))**2 for u,v,k,*_ in footprints): return False
            return all((x-u)**2+(y-v)**2>(r*.75+1.)**2 for line in lines for u,v in line)
        # A district's dominant material follows its regional palette.
        colors = [
            [TILE[1],(127,99,78),(125,112,94),TILE[4]],
            [(53,72,78),(79,96,98),(69,83,93),(85,104,101)],
            [TILE[2],(125,110,93),(135,97,68),TILE[0]],
            [(78,94,88),(69,83,77),TILE[2],(116,84,66)],
            [(98,78,62),(112,91,78),(129,96,63),TILE[1]]][group]
        def place(control,t,sign,r,kind):
            x,y,a = on(control,t)
            reach = r+rng.uniform(1.,4.)
            u,v = offset(x,y,a,0,sign*reach)
            if not available(u,v,r): return
            a += rng.uniform(-.135,.135) + (math.pi if sign>0 else 0)
            footprints.append((u,v,r,a,kind))
        if not annex:
            special = ['yamen','shrine','court','hall','market','shrine','court','market'][plan%8]
            for t in (rng.uniform(.22,.74),.5,.28,.66):
                for sign in (-1,1):
                    if not footprints: place(abcd,t,sign,rng.uniform(19.,24.),special)
        for street in streets:
            for sign in (-1,1):
                attempts = [rng.uniform(.06,.94) for _ in range(28 if annex else 45)]
                for t in attempts:
                    if annex:
                        radius = rng.uniform(19.,36.)
                        kind = 'court' if plan in (1,4,6) and rng.random()<.54 else 'home'
                    else:
                        radius = rng.uniform(9.,17.) if group<4 else rng.uniform(12.,17.)
                        kind = 'court' if radius>13.7 and rng.random()<.67 else 'home'
                    place(street,t,sign,radius,kind)
        # Rear homes follow the nearest front, with lanes through the gaps.
        fronts=list(footprints)
        rng.shuffle(fronts)
        for x,y,r,a,kind in fronts:
            if rng.random() < (.24 if group<2 else .48): continue
            r2 = rng.uniform(15.,25.) if annex else rng.uniform(8.,13.)
            u,v=offset(x,y,a,rng.uniform(-r,r),-r-r2-3.)
            if available(u,v,r2):
                footprints.append((u,v,r2,a+rng.uniform(-.34,.34),'home'))
        for _ in range(44 if annex else 125):
            x,y,r,a,_kind = rng.choice(footprints)
            k=rng.uniform(6.,13.) if annex else rng.uniform(3.2,8.5)
            u,v=offset(x,y,rng.uniform(0,math.tau),r+k*.70,0)
            if math.hypot(u,v)+k>117: continue
            if any(math.hypot(u-p,v-q)<.78*(k+s) for p,q,s,*_ in footprints): continue
            if any(math.hypot(u-p,v-q)<k*.46 for p,q,s in foliage): continue
            foliage.append((u,v,k))
            if len(foliage)>=(9 if annex else (24 if group<2 else 39)):break
        # Only small swept yards receive worn clay. The terrain remains
        # visible between houses, especially on the steep western slopes.
        for x,y,r,a,kind in footprints:
            dot(x,y,r*1.04,(153,128,79,185))
            for _ in range(4):
                u,v=offset(x,y,rng.random()*math.tau,r*.69,0.)
                dot(u,v,r*rng.uniform(.49,.74),(178,148,90,rng.randrange(84,165)))
        for x,y,r in foliage: dot(x,y,r*1.36,(58,74,40,152))
        for line in lines: path(line,(138,111,66,156),11. if annex else 9.)
        surface=surface.filter(ImageFilter.GaussianBlur(radius=scale*(5. if annex else 3.2)))
        draw=ImageDraw.Draw(surface)
        lane = 5. if annex else 3.8 if group<2 else 2.85
        for line in lines:
            path(line,(110,80,54,151),lane+2.)
            path(line,(201,167,108,195),lane)
            path(line,(230,200,138,178),lane*.42)
        for x,y,r,a,kind in footprints:
            def at(u,v):
                return offset(x,y,a,r*u,r*v)
            def slab(w,h,color):
                poly([at(i*w,j*h) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]],color)
            tile=rng.choice(colors)
            if kind in ('court','yamen'):
                # Three-sided quadrangle. Pale plaster and glazed tile stand
                # out in the south, dry northern compounds use warmer earth.
                special = kind=='yamen'
                slab(.78,.74,(89,66,46))
                slab(.72,.67,(218,194,148) if south else (187,155,108))
                roof(*at(0,-.43),r*1.59,r*.59,VERMILION if special else tile,a,special)
                for side in (-1,1):
                    roof(*at(.565*side,.23),r*.73,r*.34,tile,a+math.pi/2)
                if special or rng.random()<.50:
                    roof(*at(0,.66),r*.61,r*.21,tile,a)
                if rng.random()<.56: tree(*at(-.16,.22),r*.18)
            elif kind=='shrine':
                pagoda(x,y,r*.74)
                roof(*at(.1,.77),r*.76,r*.27,tile,a)
            elif kind=='hall':
                roof(*at(.0,-.09),r*1.81,r*.91,JADE if south else VERMILION,a,True)
                roof(*at(.0,.63),r*.87,r*.30,tile,a)
            elif kind=='market':
                for j in (-1,1):
                    for i in (-1,1):
                        roof(*at(i*.47,j*.34),r*.79,r*.43,rng.choice(colors+[VERMILION]),a)
            else:
                slab(.75,.49,(213,188,144) if south else (132,98,63))
                roof(*at(0,-.09),r*1.76,r*.91,tile,a)
                if rng.random()<.49:
                    roof(*at(rng.choice([-.44,.44]),.52),r*.63,r*.38,tile,a+.09)
                elif rng.random()<.54:
                    tree(*at(.41,.44),r*.245)
        for x,y,r in foliage: tree(x,y,r)

    if not capital:
        district()
    else:
        # Regional command seats keep a walled ceremonial axis. Garden
        # edges, halls and gates retain the imperial gold palette at Nanjing.
        bounds=[(-72,-80),(65,-80),(78,-65),(78,69),(64,78),(-69,78),(-78,61),(-78,-67)]
        if slot==2:
            bounds=[(-55,-81),(42,-81),(84,-43),(84,29),(43,76),(-46,76),(-79,47),(-79,-53)]
        if slot==3:
            bounds=[(-77,-51),(-44,-51),(-44,-88),(31,-88),(68,-60),(68,11),(86,20),(86,53),(41,73),(-49,73),(-77,44)]
        if slot==4:
            bounds=[(-84,-44),(-36,-44),(-27,-76),(45,-76),(83,-39),(83,42),(54,63),(-58,63),(-84,47)]
        if slot==5:
            bounds=[(-59,-79),(55,-79),(55,-57),(67,-50),(67,49),(51,56),(51,83),(-57,83),(-57,57),(-72,47),(-72,-51),(-59,-57)]
        for x,y in bounds:
            dot(x,y,15,(135,126,70,126))
        surface=surface.filter(ImageFilter.GaussianBlur(radius=scale*4.))
        draw=ImageDraw.Draw(surface)
        poly(bounds,(184,153,106))
        path(bounds+[bounds[0]],(89,73,55),6.)
        path(bounds+[bounds[0]],(186,170,134),3.7)
        path(bounds+[bounds[0]],(129,122,105),1.35)
        for x,y in bounds[::2]:
            roof(x,y,10.,8.,(91,91,99))
        for bank in (-1.,1.):
            for _ in range(18 if imperial else 33):
                x = rng.uniform(82.,99.)*bank
                y = rng.uniform(-70.,70.)
                if abs(y)>10 and math.hypot(x,y)<111:
                    tree(x,y,rng.uniform(3.3,7.4))
            for i in range(4):
                x = bank*rng.uniform(15.,55.)
                y = rng.choice([-90.,92.])
                roof(x,y,rng.uniform(10.,17.),rng.uniform(6.7,10.),rng.choice(TILE),rng.uniform(-.21,.21))
        for angle in [0.,math.pi/2,math.pi,3*math.pi/2]:
            pts=[(math.cos(angle)*r,math.sin(angle)*r) for r in (0,89)]
            path(pts,(139,104,67),6.)
            path(pts,(224,184,117),3.7)
    if capital and slot>=2:
        # A garrison square, hillside citadel, canal gardens or a long
        # market street, each with a separate plan inside the outer wall.
        center = {2:0,3:-9,4:7,5:0}[slot]
        accent = {2:VERMILION,3:JADE,4:(126,63,38),5:TILE[1]}[slot]
        length = {2:76,3:73,4:63,5:83}[slot]
        box(center,-31,54,67,(102,66,51))
        box(center,-30,49,61,(224,194,146))
        for side in (-1,1):
            roof(center+side*22,-29,43,7,VERMILION,math.pi/2)
        roof(center,-51,38,13,accent,monument=True)
        roof(center,-27,31,11,accent,monument=True)
        roof(center,-2,23,9,accent)
        roof(0,length,26,10,accent,monument=True)
        for sign in (-1,1):
            a=sign*42
            if slot in [2,5]:
                for y in [-47,-24,-4]:
                    courtyard(a,y,19,17)
                if slot==5:
                    for y in [13,35,57]:
                        courtyard(sign*32,y,21,18)
                        roof(sign*11,y,16,8,rng.choice(TILE),math.pi/2)
                else:
                    for j in range(3):
                        roof(sign*50,11+14*j,27,9,TILE[1])
                    for j in range(4):
                        roof(sign*18,16+11*j,12,5,(161,111,72))
            else:
                for j in range(2):
                    courtyard(sign*(49+6*j),-30+20*j,21,17)
                if slot==4 and sign<0:
                    for i in range(12):
                        dot(-49+i*2.7,30+math.sin(i*.4)*8,13,(88,113,88))
                    for i in range(12):
                        dot(-49+i*2.7,30+math.sin(i*.4)*8,10,(68,122,115))
                    path([(-35,13),(-33,46)],(236,199,147),4)
                    for x,y in [(-54,12),(-44,53),(-17,11),(-63,36)]:tree(x,y,7)
                else:
                    for x,y in [(15,19),(40,16),(62,28),(39,42),(16,49)]:
                        courtyard(x*sign,y,18,16)
        if slot==2: pagoda(-37,-63,9)
        if slot==3:
            pagoda(44,-48,11)
            for x in [-35,-12,11]: tree(x,-74,6)
        if slot==4: pagoda(53,-43,12)
        if slot==5: pagoda(1,35,8)
    if capital and slot<2:
        for i in (-1,1):
            for x in (39.,62.):
                for y in range(-60,68,21):
                    if abs(y)<6: continue
                    courtyard(x*i,y,19.,17.)
        # Axial precinct, courtyards, red lacquer gates and audience halls.
        box(0,-6,57,124,(100,56,40))
        box(0,-6,52,120,(219,188,138))
        box(0,3,7,128,(237,209,161))
        accent = GOLD if imperial else [JADE,VERMILION,JADE,VERMILION,TILE[1]][slot-1]
        for j in (-1,1):
            for y in (-40.,1.,38.):
                roof(j*23.,y,27.,6.,VERMILION,math.pi/2)
            for y in (-54.,32.):
                tree(j*13.,y,4.)
        for y,w,h in [(-56,35,13),(-27,43,17),(4,33,13),(45,27,11)]:
            box(0,y+1,w+5,h+7,(241,212,172))
            roof(0,y,w,h,accent,monument=True)
        roof(0,76,23,11,accent,monument=True)
        pagoda(59 if slot%2 else -59,-50,10)
    rgba = np.asarray(surface.resize((SIZE,SIZE),Image.Resampling.LANCZOS)).copy()
    yy,xx=np.mgrid[:SIZE,:SIZE]
    radius = np.hypot((xx+.5)*256/SIZE-128,(yy+.5)*256/SIZE-128)
    # Soft earth tucked under courtyards, never a hard circular sticker.
    rgba[...,3] = np.rint(rgba[...,3]*np.clip((123-radius)/15.,0,1))
    grain = np.random.default_rng(42+slot).normal(1.,.049,(SIZE,SIZE,1))
    rgba[...,:3] = np.clip(rgba[...,:3]*grain,0,255)
    return Image.fromarray(rgba)


def atlas(region):
    side=COLS*SIZE
    sheet=Image.new("RGBA",(side,side))
    for i in range(COLS**2):
        sheet.paste(town(i),(i%COLS*SIZE,i//COLS*SIZE))
    with (region/'towns.bin').open('wb') as file:
        file.write(struct.pack('<II',COLS,SIZE))
        while True:
            file.write(sheet.tobytes())
            if side==1: break
            side//=2
            sheet=sheet.resize((side,side),Image.Resampling.BOX)
    return (region/'towns.bin').stat().st_size


def curved(path):
    # Round sharp elbows without taking a shortcut through adjacent water.
    if len(path)!=5: return path
    points = [path[0]]
    for a,b,c in zip(path,path[1:],path[2:]):
        u = [a[j]*.25+b[j]*.75 for j in (0,1)]
        v = [c[j]*.25+b[j]*.75 for j in (0,1)]
        points.extend((u,[(u[j]+2*b[j]+v[j])*.25 for j in (0,1)],v))
    return points+[path[-1]]


def suburbs(module,water,land,river_spans,road_lines):
    # Group small households along the actual road shoulders. Keep their
    # entire bounding circles clear of every district's water and fort.
    sites = module['towns']
    reserves = list(river_spans)+list(road_lines)
    reserves += [geo.Polygon(lake['rings'][0],lake['rings'][1:]) for lake in water['lakes']]
    reserves += [geo.LineString(path) for path in module['march_routes'].values()]
    for fort in module['fort_sites'].values():
        reserves.append(geo.Point(fort['point']).buffer(fort['radius']+.2))
        reserves.append(geo.LineString(fort['path']))
    for site in sites.values():
        x,y,r=site['site']
        reserves.append(geo.Point(x,y).buffer(r))
    lookup = geo.STRtree(reserves)
    rng = random.Random(20914)
    candidates = []
    for pair,path in module['march_routes'].items():
        p,q=pair.split('|')
        for town,seq in [(p,path),(q,path[::-1])]:
            if town not in sites: continue
            x,y,r = sites[town]['site']
            seat=sites[town]['seat']
            axis = math.atan2(seq[1][1]-y,seq[1][0]-x)
            for direction in [-1,1]:
                for j in range(2 if seat else 1):
                    size = rng.uniform(1.37,2.0) if seat else rng.uniform(1.25,1.77)
                    radial = r+size+rng.uniform(.09,1.65)+j*3.13
                    side = direction*(size+rng.uniform(.36,1.33))
                    a = x+radial*math.cos(axis)-side*math.sin(axis)
                    b = y+radial*math.sin(axis)+side*math.cos(axis)
                    angle = axis+rng.uniform(-.25,.25)
                    # Preserve the survey RNG stream. Artwork changes must
                    # never move a courtyard or alter any subsequent site.
                    variant = rng.randrange(36,49)
                    token = zlib.crc32(struct.pack('<ddi',a,b,variant))
                    slot = PRIMARY+district_kind(sites[town])*OUTSKIRTS+token%OUTSKIRTS
                    candidates.append((a,b,size,angle,slot,town))
    rng.shuffle(candidates)
    features = np.asarray([s[:3] for s in candidates])
    discs = geo.buffer(geo.points(features[:,:2]),features[:,2]+.32,quad_segs=6)
    clear = geo.contains(land,discs)
    mask = lookup.query(discs,predicate='intersects')[0]
    clear[mask]=False
    # Cull overlaps among accepted candidates, independent of district ID.
    nearby = geo.STRtree(discs)
    counts=defaultdict(int)
    keep=[]
    for i in np.flatnonzero(clear):
        if not clear[i]: continue
        x,y,r,angle,slot,town=candidates[i]
        site=sites[town]
        limit={1:9,2:17}.get(site['seat'],int(site['site'][2]-.45))
        if counts[town]>=limit: continue
        counts[town]+=1
        clear[nearby.query(discs[i],predicate='intersects')]=False
        keep.append((x,y,r,angle,slot))
    return keep


def reserve_edges(module,frontier):
    protected=[]
    for wall in frontier['walls']:
        protected.append(geo.LineString(wall['path']).buffer(.43))
        protected.extend(geo.Point(t['at']).buffer(3.1 if t['kind']==2 else 1.6) for t in wall['towers'])
    for fort in module['fort_sites'].values():
        protected.append(geo.Point(fort['point']).buffer(fort['radius']*math.sqrt(2)))
        protected.append(geo.LineString(fort['path']).buffer(.16))
    for port in module['harbors']:
        protected.append(geo.Point(port['point']).buffer(3.05*port['scale']))
        protected.append(geo.LineString(port['connector']).buffer(.18))
    return geo.STRtree(protected)


def bake(region):
    module = json.loads((region/'geometry.json').read_bytes())
    water = json.loads((region/'water.json').read_bytes())
    frontier = json.loads((region/'frontier.json').read_bytes())
    protected = reserve_edges(module,frontier)
    blocked = {frozenset(pair) for pair in module['ferries']}
    spans = [geo.LineString(r['points']).buffer(.5*r['width']+.26,quad_segs=3) for r in water['rivers']]
    banks = geo.STRtree(spans)
    land = geo.transform(geo.from_geojson((region/'terrain_coast.geojson').read_bytes()),
        lambda p:(p-[128.5,45.8])*[3000/17.8,-2400/16.1])
    waters = geo.STRtree(spans+[geo.Polygon(r['rings'][0],r['rings'][1:]) for r in water['lakes']])
    geo.prepare(land)
    lanes = []
    buckets = defaultdict(lambda: [[],[],[],[]])
    headings = defaultdict(list)
    halo = HALO
    bridges,roads = 0,0
    def key(x,y):
        return math.floor(x/SHEET),math.floor(y/SHEET)
    def ribbon(cell,seq,half,stops,colors):
        pos,col,idx,_ = buckets[cell]
        start = len(pos)
        n = len(stops)
        for i,(x,y) in enumerate(seq):
            ax,ay = seq[max(0,i-1)]
            bx,by = seq[min(len(seq)-1,i+1)]
            size = max(math.hypot(ax-bx,ay-by),.0001)
            dx,dy = (ay-by)*half/size,(bx-ax)*half/size
            for j,u in enumerate(stops):
                pos.append((x+dx*u,y+dy*u))
                if i and j:
                    k = start+i*n+j
                    idx.extend([k-n-1,k-n,k-1,k-1,k-n,k])
            col.extend(colors)
    road_colors = [(78,61,44,0),(106,74,45,141),(219,187,125,232),(202,166,110,218),(84,60,37,0)]
    plank_colors = [(45,34,25,186),(99,64,32,255),(210,164,92,255),(178,135,83,255),(83,58,37,254),(49,36,23,190)]
    piers = [(80,50,31,255),(235,185,118,240),(80,50,31,255)]
    for pair,points in module['march_routes'].items():
        a,b = pair.split('|')
        if frozenset([a,b]) in blocked: continue
        roads+=1
        headings[a].append(math.atan2(points[1][1]-points[0][1],points[1][0]-points[0][0]))
        headings[b].append(math.atan2(points[-2][1]-points[-1][1],points[-2][0]-points[-1][0]))
        route = geo.LineString(points)
        hit = banks.query(route,predicate='intersects')
        if not len(hit):
            arcs = curved(points)
            shape = geo.LineString(arcs)
            if (geo.contains(land,shape) and not len(waters.query(shape,predicate='intersects'))
                and not len(protected.query(route,predicate='dwithin',distance=.24))
                and not len(protected.query(shape,predicate='dwithin',distance=.24))):
                points,route = arcs,shape
        lanes.append(route)
        x,y,X,Y = route.bounds
        cell = key((x+X)*.5,(y+Y)*.5)
        halo = max(halo,math.ceil(max(X-x,Y-y)/2)+2)
        ribbon(cell,points,.273,[-1.,-.60,-.28,.44,1.],road_colors)
        if len(hit)==0: continue
        bank = spans[hit[0]] if len(hit)==1 else geo.union_all([spans[i] for i in hit])
        for piece in geo.get_parts(route.intersection(bank)):
            if piece.length<.28: continue
            bridges+=1
            seq = list(piece.coords)
            ribbon(cell,seq,.36,[-1.,-.8,-.52,.52,.8,1.],plank_colors)
            for k in range(1,min(48,int(piece.length/.29))):
                xy = piece.interpolate(k*.29)
                tangent = piece.interpolate(k*.29-.02)
                a = math.atan2(xy.y-tangent.y,xy.x-tangent.x)
                u,v = math.sin(a)*.21,math.cos(a)*.21
                ribbon(cell,[(xy.x-u,xy.y+v),(xy.x+u,xy.y-v)],.034,[-1.,1.],[(91,63,38,124)]*2)
            for first,last in [(seq[0],seq[1]),(seq[-1],seq[-2])]:
                x,y = first
                ang = math.atan2(last[1]-y,last[0]-x)
                u,v = math.sin(ang)*.39,math.cos(ang)*.39
                ribbon(cell,[(x-u,y+v),(x+u,y-v)],.096,[-1.,0.,1.],piers)
    for pid,townsite in module['towns'].items():
        x,y,r = townsite['site']
        seat = int(townsite['seat'])
        region_index = district_kind(townsite)
        seed = zlib.crc32(pid.encode())
        # Assign command styles by region rather than a random flag.
        styles = [0,1,2,2,1,5,5,2,4,3,3,3,4,4,5,4,4]
        command = int(pid.split('-')[-1])-992
        slot = 0 if seat==2 else (styles[command] if seat and 0<command<len(styles) else
                 1+seed%5 if seat else SEATS+region_index*VARIANTS+seed%VARIANTS)
        angles = headings[pid]
        angle = math.remainder(angles[seed%len(angles)],math.pi/2) if angles else 0
        if seat==2: angle = 0
        elif seat: angle *= .38
        buckets[key(x,y)][3].append((x,y,r,angle,slot))
    groups = suburbs(module,water,land,spans,lanes)
    groups = [row for row in groups if not len(protected.query(geo.Point(row[:2]),
             predicate='dwithin',distance=row[2]+.16))]
    for group in groups:
        buckets[key(*group[:2])][3].append(group)
    (region/'annexes.json').write_text(json.dumps([[round(x,5),round(y,5),round(r,5)]
        for x,y,r,*_ in groups],separators=(',',':'))+'\n',encoding="utf-8")
    print(len(groups),"additional courtyard clusters")
    with (region/'roads.bin').open('wb') as file:
        file.write(struct.pack('<8sIII',b'MINGR001',SHEET,halo,len(buckets)))
        file.seek(20+len(buckets)*24)
        rows = []
        for (x,y),(pos,col,idx,towns) in sorted(buckets.items()):
            raw = b''.join([np.array(pos,'<f4').tobytes(),(np.array(col,'<f4')/255).tobytes(),
                            np.array(idx,'<i4').tobytes(),np.array(towns,'<f4').tobytes()])
            block = zlib.compress(raw,3)
            rows.append((x,y,len(pos),len(idx),len(towns),len(block)))
            file.write(block)
        file.seek(20)
        file.write(np.array(rows,'<i4').tobytes())
    print(roads,'roads,',bridges,'bridge spans,',len(blocked),'ferries skipped,',len(buckets),'cells, margin',halo)


def check(region):
    assert (region/'towns.bin').stat().st_size>12000000
    with (region/'roads.bin').open('rb') as file:
        tag,cell,border,n=struct.unpack('<8sIII',file.read(20))
        assert tag==b'MINGR001' and cell==SHEET
        rows = np.frombuffer(file.read(n*24),'<i4').reshape(n,6)
        count = 0
        for x,y,nv,ni,nt,size in rows:
            data=zlib.decompress(file.read(size))
            assert len(data)==nv*24+ni*4+nt*20
            points=np.frombuffer(data,'<f4',nv*2).reshape(-1,2)
            indices=np.frombuffer(data,'<i4',ni,nv*24)
            sites=np.frombuffer(data,'<f4',nt*5,nv*24+ni*4).reshape(-1,5)
            assert np.all((indices>=0)&(indices<nv))
            assert np.all(np.abs(points-(np.array([x,y])+.5)*cell)<=cell/2+border)
            assert np.all((sites[:,4]>=0)&(sites[:,4]<COLS**2))
            count+=int(np.sum(sites[:,4]<PRIMARY))
        assert not file.read(1)
    module=json.loads((region/'geometry.json').read_bytes())
    assert count==len(module['towns'])
    print('Verified',count,'towns,',rows[:,2].sum(),'vertices and',rows[:,3].sum()//3,'triangles')


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--region",type=Path,default=ROOT)
    parser.add_argument("--check",action="store_true")
    parser.add_argument("--roads-only",action="store_true")
    args = parser.parse_args()
    if not args.check:
        if not args.roads_only: atlas(args.region)
        bake(args.region)
    check(args.region)
