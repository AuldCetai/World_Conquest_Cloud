"""Original overhead miniatures. Render from the four gate orientations in scenery.json."""
from pathlib import Path
import json
import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

REGION = Path(__file__).resolve().parents[1] / "data/regions/ryukyu"
N, SS = 320, 3

# Draw the lower gate at (160,248) in each local plan. Shapes suggest the
# respective ridge, courts and defensive bends at the scale of a town.
PLANS = {
    "Nakijin": (
        [(160,246),(125,236),(78,240),(46,219),(22,160),(37,114),(78,123),
         (111,90),(147,70),(207,64),(226,100),(271,108),(296,147),(276,189),(243,224),(186,222)],
        [[(86,169),(107,144),(133,104),(186,88),(212,120),(226,166),(190,175),(161,207),(103,199)],
         [(31,155),(70,144),(95,161),(93,195),(58,209)]],
        [(164,133,67,38,-.22,0),(125,173,39,22,.20,1),(57,174,34,19,1.22,2),
         (254,145,35,20,.61,2),(238,194,41,20,-.41,1),(80,223,31,16,.21,2)]),
    "Urasoe": (
        [(160,247),(90,231),(47,222),(25,164),(55,109),(93,109),(118,74),
         (187,63),(239,85),(247,117),(288,146),(285,197),(241,231),(192,231)],
        [[(80,161),(97,120),(121,96),(207,93),(240,137),(226,208),(161,221),(95,202)]],
        [(161,131,84,42,-.025,0),(114,177,49,22,1.54,1),(204,175,48,22,-1.47,1),
         (161,204,39,17,0,1),(60,161,39,21,1.7,2),(64,200,30,18,.28,2),
         (259,163,40,19,1.20,1),(250,203,32,18,-.21,2)]),
    "Ozato": (
        [(160,247),(134,239),(114,213),(65,214),(34,192),(43,137),(80,114),
         (137,112),(162,79),(224,71),(280,116),(284,163),(246,176),(228,210),(195,207)],
        [[(130,150),(155,116),(204,90),(247,106),(258,149),(209,181),(196,196),(146,180)]],
        [(201,136,68,35,-.34,0),(163,163,35,18,.45,1),(91,150,56,28,-.04,2),
         (72,185,40,22,.22,1),(201,195,32,16,-.18,2)]),
    "Katsuren": (
        [(160,247),(117,222),(92,225),(48,206),(29,171),(71,134),(114,119),
         (151,94),(238,67),(281,100),(293,135),(250,161),(218,175),(189,221)],
        [[(110,162),(145,115),(215,96),(249,125),(219,165),(173,211),(138,203)],
         [(209,100),(246,83),(273,105),(277,133),(248,148),(217,139)]],
        [(167,156,62,34,-.67,0),(243,116,43,23,-.33,1),(76,171,44,22,-.51,2),
         (102,197,35,18,-.21,1)]),
}


def curve(points):
    v = np.array(points, float)
    a, b, c, d = (np.roll(v, shift, axis=0) for shift in (1,0,-1,-2))
    t = np.linspace(0, 1, 12, endpoint=False)[None, :, None]
    return (b[:,None] + .5*t*((c-a)[:,None]+t*((2*a-5*b+4*c-d)[:,None]+t*(3*b-a-3*c+d)[:,None]))).reshape(-1,2)


def miniature(site):
    rng = random.Random(site["name"])
    outer, courts, halls = PLANS[site["name"]]
    image = Image.new("RGBA", (N*SS,N*SS))
    draw = ImageDraw.Draw(image)
    angle = site["angle"]
    dx = np.array([math.cos(angle), -math.sin(angle)])
    dy = np.array([-dx[1], dx[0]])

    def coords(pts):
        return [(round(x*SS), round(y*SS)) for x,y in pts]

    def line(points, color, width=1.):
        draw.line(coords(points), color, max(1, round(width*SS)), joint="curve")

    def poly(points, color):
        draw.polygon(coords(points), color)

    def dot(pt, radius, color):
        x,y = np.round(pt*SS).astype(int)
        r = int(radius*SS)
        draw.ellipse((x-r,y-r,x+r,y+r), color)

    def enclosure(points, tint, w):
        v = curve(points)
        rim = np.vstack([v,v[0]])
        # Rock foot, battered limestone, capstones, then individual joints.
        line(rim + dx*5+dy*8, "#25261c", w+5)
        line(rim + dx*3+dy*5, "#665d48", w+4)
        line(rim + dx*1+dy*2, "#343930", w+4)
        poly(v, tint)
        for _ in range(500):
            pt = np.array(rng.choice(v))*.62 + np.array(rng.choice(v))*.23 + np.mean(v,axis=0)*.15
            dot(pt, rng.uniform(.25,1.45), rng.choice(["#98844b","#9fa254","#b4a665","#71833e"]))
        line(rim, "#3b402c", w+2)
        line(rim, "#b19f7c", w)
        line(rim - dy*2-dx, "#f5e5bb", .41*w)
        line(rim + dy*2+dx, "#84765f", .22*w)
        step = 0.
        for a,b in zip(rim,rim[1:]):
            length = math.dist(a,b)
            step += length
            if step > 6:
                normal = np.array([a[1]-b[1],b[0]-a[0]]) / length * w*.41
                line([a-normal,a+normal], "#81735a", 1.1)
                step = 0.

    def hall(x,y,w,h,ang,style):
        t = np.array([x,y])
        u = np.array([math.cos(ang),math.sin(ang)])
        v = np.array([-u[1],u[0]])
        # Deep eaves, hip rafters, and a raised ceramic ridge.
        dark,mid,light,trim = [
            ("#293342","#495760","#81959a","#ead5a3"),
            ("#5c3223","#9a4a2d","#c77742","#f1cf80"),
            ("#493724","#805f38","#b99b62","#dac38c")][style]
        corners = np.array([t+u*w*i+v*h*j for i,j in [(-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5)]])
        base = np.vstack([corners,corners[0]])
        for offset,stroke,tone in [(dx*4+dy*5,6,"#433a27"),(dy*3,5,"#5b3326"),(0,4,"#281f1b"),(0,1,trim)]:
            poly(corners+offset,tone)
            line(base+offset,tone,stroke)
        left,right = t-u*(w-h*.63)*.5,t+u*(w-h*.63)*.5
        for i,(l,r) in enumerate([(left,right),(right,right),(right,left),(left,left)]):
            a,b = base[i:i+2]
            lit = np.dot((a+b)*.5-t,dx+dy)<0
            poly([a,b,r,l], (light if lit else mid) if i%2==0 else (mid if lit else dark))
            for z in np.arange(.05,.96,2.7/math.dist(a,b)):
                line([a+(b-a)*z,l+(r-l)*z],mid if lit else dark,.82)
            line([a,l], trim, 1.65)
            dot(a,1.65,trim)
        line([left-u*3+dy,right+u*3+dy],"#1f2628",4)
        line([left-u*3,right+u*3],trim,2.35)
        if style==0:
            dot(left-u*3,2.6,"#ffdf89")
            dot(right+u*3,2.6,"#ffdf89")

    edge = curve(outer)
    for p in edge:
        for i in range(3):
            q = p + np.array([rng.gauss(0,5),rng.gauss(0,5)])
            dot(q, rng.uniform(3.,11.), rng.choice(["#525430","#646637","#7b793f","#535832"]))
    enclosure(outer, "#a49b57", 8.6)
    for i,ring in enumerate(courts):
        enclosure(ring,"#baaa70" if i==0 else "#93844a",6.6)
    for a,b,c in [((160,248),(159,192),(164,152)),((160,185),(122,180),(86,170))]:
        for tint,width in [("#987841",9),("#d8bd86",6),("#ecd297",2)]:
            line([a,b,c],tint,width)
            if width==6:
                for j in range(4,26,4):
                    line([(155,248-j),(165,248-j)],"#786545",1)
    for hall_args in halls:
        hall(*hall_args)
    hall(160,241,35,15,-.02,1)
    # Patches of evergreen scrub on the talus blend the outer silhouette.
    for p in edge[::3]:
        if abs(p[0]-160)<23 and p[1]>211:
            continue
        q = p + (p-[160,160])*.09
        for _ in range(rng.randint(1,4)):
            center = q + np.array([rng.gauss(0,4),rng.gauss(0,4)])
            r = rng.uniform(2,7)
            dot(center+dx+dy*2,r*1.08,"#2a381d")
            dot(center,r,rng.choice(["#535e21","#3a5826","#5b6e2d"]))
            dot(center-(dx+dy)*.34*r,r*.55,rng.choice(["#86923a","#6f8731","#889747"]))
    # Consistent light direction after the game rotates the castle onto its ridge.
    pixels = np.array(image.resize((N,N), Image.Resampling.LANCZOS))
    grain = np.random.default_rng(1400).normal(0,7,(N,N,1))
    pixels[:,:,:3] = np.clip(pixels[:,:,:3]+grain,0,255)
    face = Image.fromarray(pixels)
    shadow = Image.new("RGBA", face.size, (25,25,11))
    shadow.putalpha(face.getchannel("A").filter(ImageFilter.GaussianBlur(6)).point(lambda c:c*.79))
    result = Image.new("RGBA", face.size)
    result.alpha_composite(shadow, tuple(np.round(dx*4+dy*6).astype(int)))
    result.alpha_composite(face)
    return result


def bake():
    atlas = Image.new("RGBA",(N*2,N*2))
    sites = json.loads((REGION/"scenery.json").read_text(encoding="utf-8"))["sites"]
    for i, site in enumerate(sites):
        atlas.paste(miniature(site), (i%2*N,i//2*N))
    atlas.save(Path(__file__).resolve().parents[1]/"Assets/terrain/ryukyu_sources/gusuku.png", optimize=True)


if __name__=="__main__":
    bake()
