"""Bake the Korean grove layer after korea_campaign.py. Pass --check for a dry run.

All artwork is procedural. Each stand uses a surveyed, collision-tested disk
per specimen. Flight lines, political areas and simulation data are untouched.
"""
import argparse
from collections import defaultdict
from math import cos, sin, tau, dist, floor, hypot
import random
import struct
import zlib

import numpy as np
from scipy.spatial import cKDTree
import shapely as geo
from korea_architecture import Plan, curve, encoded, pack, MONUMENTS
from korea_architecture_sites import obstacles
from korea_terrain import read, REGION, reservations, PEAKS

TARGET = REGION/"groves.bin"
SPECIES = ("Ginkgo", "Pine", "Azalea", "Reeds")
CELL = 128
# Shadow through fleck. Warm red pine bark shows between separate green pads.
PALETTES = [
    ["584423 906524 c98826 e8b934 f3d951 fff191", "5a4621 956b29 b29522 c8b62d e2d052 f3eb9e",
     "674120 9e5323 c87822 df9828 f9c046 ffe480", "4b461e 746525 b59825 d8b834 f5d948 fff482"],
    ["182c1b 1c4131 275639 397342 789749 c4cb81", "162623 203f32 23583c 377351 699652 b2be78",
     "1d301e 24432a 395d2e 447038 90ac50 ced786", "17291c 1c3931 25503c 366b4b 5e8a56 aec782"],
    ["263619 3e5523 698332 944151 e5829a fdd3c1", "273423 425d2a 708e40 82354e d75f89 ffa9aa",
     "243923 3c602e 879536 95506a d386af f7cddf", "263d24 425f29 728c30 977762 ecbca0 f9efcb"],
    ["42401c 635f28 89812f b6a449 e7ca7b fdebb9","2b4422 56662c 8c923a c5b460 ecdd95 fff1be",
     "4f3518 765426 ac7939 c2974f dfbb7c f5e3b2","334629 506936 699047 96ad60 cabc78 f4e7af"]
]


def step(a,x,y,r):
    return x+r*cos(a), y+r*sin(a)


def canopy(slot):
    """Four profiles per species, designed to hold at 18–45 pixels across."""
    kind,variant=divmod(slot,4)
    colors=PALETTES[kind][variant].split()
    p=Plan(112,1441+slot*617)
    r=p.r
    pick=r.uniform
    # Soft shadow with a stronger core to the lower right.
    for j in range(24):
        p.dot(10,13,134-j*4.6,"18200c%02x" % int(2+116*(j/24)**1.35))
    if kind==3:
        # Distinctive tipped panicles drift downwind from a loose group of roots.
        for j in range(56):
            x,y=step(pick(0,tau),-6,3,pick(8,78))
            a=pick(0,tau)
            length=pick(23,53)
            tip=step(a,x+9,y-9,length)
            mid=step(a-.24,x,y,length*.62)
            light=int(min(3,max(1,2.1-(x+y)/108+pick(-.6,.6))))
            p.poly(curve([(x-5,y+5),(mid[0]-5,mid[1]+4),tip,(mid[0]+5,mid[1]-4),(x,y)]),
                   colors[0])
            p.line(curve([(x,y),mid,tip]),colors[light],6.)
            if j%3==0:
                knee=(x+pick(10,28),y-pick(12,30))
                tuft=(knee[0]+pick(13,28),knee[1]-pick(11,26))
                p.line([(x,y),knee,tuft],colors[3],3.)
                p.line([knee,tuft],colors[4],10.)
                p.line([(knee[0]-1,knee[1]-3),tuft],colors[5],4.)
        return p.finish(4.)
    # Broken branches and partly exposed crown margins keep the outline organic.
    turn=pick(0,tau)
    n=(8,6,9)[kind]
    pads=[]
    for j in range(n):
        angle=turn+tau*j/n+pick(-.16,.16)
        x,y=step(angle,-2,-4,pick(59,89))
        elbow=step(angle+.34,0,0,48.)
        p.line([(7,8),elbow,(x,y)],"332621",21)
        p.line([(6,7),elbow,(x,y)],"8a4830",14)
        p.line([(3,4),elbow,(x-2,y-2)],"bc7952",5)
        pads.append((x,y,pick(31,43),False))
    for j in range(4 if kind!=1 else 2):
        x,y=step(turn+j*2.39,-6,-8,pick(7,38))
        pads.append((x,y,pick(38,48),True))
    for x,y,size,top in sorted(pads,key=lambda v: 420*v[3]-v[0]-v[1]):
        bright=x+y<22 or top
        directions=[turn+tau*j/10+pick(-.1,.1) for j in range(10)]
        if kind==1:
            outer=[]
            for j in range(36):
                a=turn+j*tau/36
                outer.append(step(a,x,y,size*pick(.66,1.26)))
            p.poly(outer,colors[0])
            p.poly([(x+(m-x)*.86-2,y+(n-y)*.86-2) for m,n in outer],colors[1])
            for j in range(33):
                a=pick(0,tau)
                tip=step(a,x,y,size*pick(.24,1.04))
                length=pick(.10,.51)*size
                ix=2+int(bright)+int(tip[0]+tip[1]<x+y-11)
                if j%4==0:ix-=1
                p.line([step(a+3.16,*tip,length),tip],colors[ix],pick(3,8))
            for j in range(6):
                p.dot(x+pick(-26,12),y+pick(-23,10),pick(1.7,4.),colors[4+int(j==1)])
            continue
        p.dot(x+3,y+3,size*.90,colors[0])
        base=2 if kind==0 and bright else 1
        p.dot(x-3,y-3,size*.80,colors[base])
        for a in directions:
            u,v=step(a,x,y,size*pick(.43,.88))
            w=size*pick(.25,.42)
            lit=int(u+v<x+y)
            p.dot(u+2,v+2,w,colors[base-1])
            p.dot(u-2,v-2,w*.93,colors[base+lit])
        for j in range(19):
            a=pick(0,tau)
            u,v=step(a,x-3,y-4,pick(0,.82)*size)
            if kind==2:
                # Flower heads, grouped rather than scattered uniformly.
                if j>6 or (not bright and j>2):continue
                p.dot(u,v,pick(6,11),colors[3])
                for i in range(3):
                    p.dot(*step(a+i*tau/3,u-1,v-1,4.9),pick(4,6),colors[4])
                p.dot(u-5,v-5,3.8,colors[5])
            else:
                # Fan-shaped ginkgo leaves. Five opposing fans catch the light.
                value=base+1+int(u+v<x+y-10)+int(j%6==0)
                spread=pick(8,15)
                p.poly([(u,v)]+[step(a+b,u,v,spread) for b in (-.88,-.43,0,.43,.88)],colors[value])
                if j%3==0:
                    p.line([(u,v),step(a,u,v,spread*.83)],colors[min(5,value+1)],2.)
    return p.finish(6.)


def exclusion_map(data):
    """Include *all* upgrade stages, even for an idle site in 1400."""
    data["irrigation"]=read(REGION/"irrigation.json")["sites"]
    blocked=reservations(REGION,{},data)
    blocked.extend(obstacles(data,data["fort_sites"]))
    for row in np.fromfile(REGION/"relief_fields.bin","<f4").reshape(-1,16):
        axes=row[:8].reshape(2,4)
        corners=np.asarray([[-.5,-.5],[-.5,.5],[.5,.5],[.5,-.5]])
        blocked.append(geo.Polygon(corners@axes[:,:2].T+axes[:,3]))
    boundary=read(REGION/"coast_input.json")["rings"]
    land=geo.union_all([geo.Polygon(r).buffer(0.) for r in boundary])
    geo.prepare(land)
    for part in geo.get_parts(land):
        xy=geo.get_coordinates(part.exterior)
        blocked.extend(geo.LineString(xy[i:i+17]) for i in range(0,len(xy)-1,16))
    for point in PEAKS:
        blocked.append(geo.Point(point).buffer(10.))
    index=geo.STRtree(blocked)
    canopy=np.fromfile(REGION/"canopy.bin","<f4").reshape(-1,8)
    trees=cKDTree(canopy[:,:2])

    def clear(disk):
        xy=disk[:,:2]
        radii=disk[:,2]
        good=geo.contains_xy(land,*xy.T)
        # All existing crowns fit inside .65 units, including a wind gust.
        good &= trees.query(xy)[0]>radii+.68
        ids=np.flatnonzero(good)
        conflicts=index.query(geo.points(xy[ids]),predicate="dwithin",distance=radii[ids]+.085)
        good[ids[conflicts[0]]]=False
        return good
    return clear


def candidates(data):
    rng=random.Random(140071)
    pick=rng.uniform
    groups=[]
    avenues={}

    def specimen(kind,x,y,base,size=1.):
        slot=base if rng.random()<.66 else rng.randrange(4)
        diameter=pick(*[(1.38,1.94),(1.19,2.13),(.81,1.41),(.83,1.43)][kind])
        return (x,y,.5*size*diameter,kind*4+slot,pick(-.49,.49),pick(.90,1.07))

    def copse(kind,x,y,n,length,breadth,scale=1.):
        # A bending, broken axis gives each stand a taper and varied aspect.
        a=pick(0,tau)
        c,s=cos(a),sin(a)
        base=rng.randrange(4)
        drift=pick(-1.3,1.3)
        group=[]
        for i in range(n):
            u=pick(-1.,1.)
            v=drift*u*u+pick(-breadth,breadth)*(1.-.41*u*u)
            u*=length
            group.append(specimen(kind,x+c*u-s*v,y+s*u+c*v,base,scale))
        groups.append((group,2 if n<9 else 3))

    # Reed beds hug one bank at a time, leaving beaches, bridges, irrigation
    # works, navigation, and the painted water itself completely unobstructed.
    for river in read(REGION/"rivers.json")["rivers"]:
        line=geo.LineString(river["points"])
        station=pick(4.,12.)
        while station<line.length-6.:
            side=rng.choice((-1,1))
            base=rng.choice((0,1,1,2,3,3))
            group=[]
            for _ in range(rng.randrange(6,15)):
                t=station+pick(-3.75,3.75)
                a,b=line.interpolate(t-.35),line.interpolate(t+.35)
                dx,dy=b.x-a.x,b.y-a.y
                off=side*(river["width"]*.56+pick(1.03,1.98))/max(.05,hypot(dx,dy))
                group.append(specimen(3,(a.x+b.x)*.5-dy*off,(a.y+b.y)*.5+dx*off,base))
            groups.append((group,3))
            station+=pick(8.,22.)

    # Pick a real outgoing street. Keep ginkgo in planted runs by gates,
    # particularly outside the palaces. Avoid a uniform ring around every town.
    names={tuple(row["center"]):row["name"] for row in read(REGION/"coasts.json")}
    capitals=set(MONUMENTS)|{"Dongnae","Jinju","Gangneung","Jeju"}
    for pid,town in sorted(data["towns"].items()):
        x,y,r=town["site"]
        principal=names.get((x,y)) in capitals
        routes=list(data["road_paths"].get(pid,[]))
        rng.shuffle(routes)
        if principal or rng.random()<.45:
            for raw in routes:
                way=geo.LineString([point[:2] for point in raw])
                if dist(way.coords[0],(x,y))>.025:
                    if dist(way.coords[-1],(x,y))>.025:continue
                    way=way.reverse()
                if way.length<r+4.65:continue
                base=rng.choice((0,0,1,1,2,3))
                for side in (-1,1):
                    t=r+pick(1.15,1.8)
                    group=[]
                    for j in range(6 if principal else rng.randint(3,5)):
                        if way.length<t+1.12:break
                        a,b=way.interpolate(t-.4),way.interpolate(t+.4)
                        dx,dy=b.x-a.x,b.y-a.y
                        off=side*pick(1.51,1.84)/max(.05,hypot(dx,dy))
                        group.append(specimen(0,(a.x+b.x)*.5-dy*off,(a.y+b.y)*.5+dx*off,base))
                        t+=pick(1.57,2.02)
                    avenues[len(groups)]=(pid,2 if principal else 1)
                    groups.append((group,2))
        if principal or rng.random()<.55:
            for j in range(3 if principal else 1):
                copse(2,*step(pick(0,tau),x,y,r+pick(2.6,6.9)),11,3.25,1.42)
        for _ in range(rng.randint(2,4)):
            copse(1,*step(pick(0,tau),x,y,pick(10,27)),rng.randrange(8,15),4.3,1.95)

    # The same fine relief, altitude and moisture mask that shades the ground
    # picks shrub glades and mixed pine slopes. No province or grid seams.
    field=(REGION/"terrain.bin").read_bytes()
    tiles=data["land_tiles"]
    stride=tiles["cell"]
    size=tiles["pixels"]
    for ox,oy,offset,n in sorted(tiles["tiles"]):
        tile=np.frombuffer(zlib.decompress(field[offset:offset+n]),"u1").reshape(size,size,4)
        for i in range(46):
            u,v=pick(0,1),pick(0,1)
            d,h,light,alpha=tile[1+int(v*(size-2)),1+int(u*(size-2))]
            if d<153 or h>186 or alpha>105 or abs(int(light)-128)>68:continue
            x,y=ox+stride*u,oy+stride*v
            if h<148 and rng.random()<.20:
                copse(2,x,y,rng.randrange(9,24),pick(2.,5.),pick(1.45,3.35))
            elif h>54 or alpha>13 or rng.random()<.19:
                copse(1,x,y,rng.randrange(8,21),pick(3.2,6.5),pick(1.7,3.8))
    return groups,avenues


def survey(data):
    groups,avenues=candidates(data)
    clear=exclusion_map(data)
    permitted=iter(clear(np.asarray([p for group,_ in groups for p in group])))
    grid=defaultdict(list)
    result=[]
    accepted=[[p for p in group if next(permitted)] for group,_ in groups]
    # Rank candidate verges by uninterrupted planting space. Allow at most
    # one avenue per town, two at the palace and a few larger settlements.
    placed=defaultdict(int)
    ranked=sorted(avenues,key=lambda i:-len(accepted[i]))
    ranked.extend(i for i in range(len(groups)) if i not in avenues)
    for k in ranked:
        if k in avenues:
            pid,limit=avenues[k]
            if placed[pid]>=limit:continue
        selection=[]
        for p in accepted[k]:
            x,y,r,cell=p[:4]
            i,j=floor(x/3.),floor(y/3.)
            # Crown margins may mingle within a stand. Independent stands
            # keep a small gap. Narrow reed plumes grow in denser clumps.
            spacing=.57 if cell>=12 else .71
            if any(hypot(a-x,b-y)<(w+r)*spacing for a,b,w,*_ in selection):continue
            if any(hypot(a-x,b-y)<w+r+.06 for u in (i-1,i,i+1) for v in (j-1,j,j+1)
                   for a,b,w in grid.get((u,v),())):continue
            selection.append(p)
        if len(selection)<groups[k][1]: continue
        if k in avenues:placed[pid]+=1
        for p in selection:
            grid[floor(p[0]/3.),floor(p[1]/3.)].append(p[:3])
        result.extend(selection)
    plants=np.asarray(result,"<f4")
    if not clear(plants).all():raise ValueError("A quantized plant strikes a reserved site")
    return plants


def build():
    data=read(REGION/"geometry.json")
    plants=survey(data)
    batches=defaultdict(list)
    for x,y,r,cell,angle,light in plants:
        c,s=2*r*cos(angle),2*r*sin(angle)
        phase=x*.4-y*.15
        batches[floor(x/CELL),floor(y/CELL)].append([c,-s,0,x,s,c,0,y,cell,phase,angle*9.,light])
    atlas=encoded(pack([canopy(i) for i in range(16)],4))
    index=bytearray(struct.pack("<4sIII",b"KRG1",CELL,len(batches),len(atlas)))
    body=bytearray(atlas)
    start=16+len(batches)*16
    for (x,y),rows in sorted(batches.items()):
        index.extend(struct.pack("<iiII",x,y,start+len(body),len(rows)))
        body.extend(np.asarray(rows,"<f4").tobytes())
    print(len(plants),"plants,",len(batches),"chunks,",len(index)+len(body),"bytes")
    for kind,name in enumerate(SPECIES):
        xy=plants[(plants[:,3]//4)==kind,:2]
        if len(xy)<30:raise ValueError("Missing "+name)
        print(name,len(xy),"example",xy[len(xy)//2])
    return bytes(index+body)


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check",action="store_true",help="Verify all disks and compare the rebuilt payload without writing")
    args=cli.parse_args()
    raw=build()
    if args.check:
        if TARGET.read_bytes()!=raw:raise SystemExit("Obsolete grove survey. Rebuild after the final campaign survey.")
    else:
        TARGET.write_bytes(raw)
