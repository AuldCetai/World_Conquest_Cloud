"""Bake 3:2 campaign flags. Original emblem designs, not historical reconstructions."""
from math import cos, sin, tau
from pathlib import Path
from PIL import Image, ImageColor, ImageDraw

# Deliberately different silhouettes even for adjacent communities of one culture.
MARKS = {
    'XNYU': 'falcon', 'XOIR': 'ger', 'XURI': 'banners', 'XBAI': 'peaks',
    'XHUL': 'bow', 'XODO': 'arrows', 'XSUN': 'elk', 'XNIV': 'salmon',
    'XAIN': 'owl', 'XEVK': 'pine', 'XSAK': 'horse', 'XYUK': 'antlers',
    'XCHK': 'walrus', 'XKOR': 'orca', 'XITL': 'volcano',
    'PTON': 'junk', 'PPAM': 'grain', 'PPAN': 'shell', 'PIFU': 'terraces',
    'PCAG': 'kingfisher', 'PBIK': 'peak', 'PMAI': 'pot', 'PPAL': 'turtle',
    'PMAD': 'blossom', 'PSUG': 'sail', 'PWAR': 'palm', 'PBUT': 'boat',
    'PLAN': 'gong', 'PMAG': 'waterbird', 'PSUL': 'pearl',
    'VDAI': 'lotus', 'VCHA': 'tower', 'VTAI': 'bamboo',
    'VJAR': 'hall', 'VKHM': 'spires',
}


def create(realm, path):
    """Write a small RGB PNG with a flat field, woven trim and one central device."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tag = realm['tag']
    mark = MARKS[tag]
    base = ImageColor.getrgb(realm['color'])
    north = tag.startswith('X')
    imperial = tag in ('VDAI', 'VCHA', 'VKHM')
    k = 3
    image = Image.new('RGB', (384*k, 256*k), base)
    draw = ImageDraw.Draw(image)
    ink = tuple(round(v*.19+w*.81) for v,w in zip(base,(13,20,27)))
    gold = '#ffcb65' if imperial or realm['style']=='steppe' else '#efb86a'
    silk = '#fff2ca' if north or imperial else '#fff3d4'
    def pt(x,y):
        return (round((192+x)*k), round((128+y)*k))

    def poly(points, fill=silk):
        draw.polygon([pt(*p) for p in points], fill)

    def stripe(points, width=8, fill=silk):
        draw.line([pt(*p) for p in points], fill, width=width*k, joint='curve')

    def dot(x,y,r,fill=silk):
        draw.ellipse([pt(x-r,y-r),pt(x+r,y+r)],fill)

    def pair(points, fill=silk):
        for d in (-1,1):
            poly([(x*d,y) for x,y in points], fill)

    def crest(points, fill=silk):
        poly(points + [(-x,y) for x,y in reversed(points)],fill)

    def radial(points, count, fill=silk, phase=0):
        for i in range(count):
            angle = tau*i/count+phase
            a,b = cos(angle),sin(angle)
            poly([(a*x-b*y,a*y+b*x) for x,y in points],fill)

    def wave(y, span=64, fill=gold):
        stripe([(-span,y-3),(-span*.5,y+5),(0,y-3),(span*.5,y+5),(span,y-3)],8,fill)

    # Narrow end bands echo woven knots, reed mats or stacked gates.
    for d in (-1,1):
        for x,w,c in [(181,16,ink),(173,4,gold),(126,4,ink)]:
            stripe([(d*x,-128),(d*x,128)],w,c)
        for y in range(-144,145,48):
            x = d*149
            if imperial:
                stripe([(x-14,y+16),(x-14,y-14),(x+14,y-14),(x+14,y+11),(x,y+11),(x,y)],7,ink)
            elif north:
                poly([(x,y-24),(x+21,y),(x,y+24),(x-21,y)],ink)
                poly([(x,y-13),(x+10,y),(x,y+13),(x-10,y)],gold)
            else:
                stripe([(x-18,y+21*d),(x+18,y),(x-18,y-21*d)],9,ink)
                dot(x-10,y,6,silk)
    if realm['style'] in ('arctic','taiga','hills'):
        for r,fill in [(118,ink),(113,gold),(108,ink)]:
            crest([(0,-r),(r*.65,-r*.65),(r,0),(r*.65,r*.65),(0,r)],fill)
    else:
        dot(0,0,116,ink)
        dot(0,0,111,gold)
        dot(0,0,105,ink)
    if mark == 'falcon':
        pair([(0,-7),(30,-42),(89,-58),(73,-36),(42,-23),(81,-30),
              (64,-11),(37,-6),(65,-4),(44,12),(21,10),(0,36)])
        poly([(-13,15),(-18,-31),(-8,-46),(11,-45),(27,-30),(10,-31),(15,15)])
        crest([(0,3),(12,12),(29,65),(0,54)],gold)
        dot(4,-37,3,ink)
        dot(0,-71,12,gold)
    elif mark == 'ger':
        dot(0,-58,17,gold)
        crest([(0,-44),(20,-44),(81,-3),(0,-3)])
        crest([(0,8),(68,8),(63,51),(0,51)])
        poly([(-14,51),(-14,17),(14,17),(14,51)],ink)
        stripe([(-54,62),(54,62)],6,gold)
    elif mark == 'banners':
        for x,y in [(-52,-39),(0,-78),(52,-39)]:
            stripe([(x,y+12),(x,53)],8,gold)
            poly([(x,y),(x+9,y+19),(x-9,y+19)])
            poly([(x-31,y+23),(x+6,y+23),(x+6,y+76),(x-12,y+62),(x-31,y+76)])
    elif mark in ('peaks','peak','volcano'):
        if mark == 'peaks':
            dot(0,-41,22,gold)
            pair([(-24,22),(32,-38),(77,22),(49,22),(32,-2),(8,22)])
        else:
            crest([(0,-44),(14,-44),(46,0),(77,22),(0,22)])
            crest([(0,-25),(7,-25),(24,1),(0,-8)],ink)
            if mark == 'volcano':
                for x in (-27,0,27):
                    stripe([(x*.45,-53),(x,-74+abs(x)*.25)],8,gold)
            else:
                dot(0,-66,12,gold)
        wave(37)
        wave(53,42,silk)
    elif mark == 'bow':
        stripe([(-72,38),(0,-47),(72,38)],5,gold)
        stripe([(-71,41),(-55,4),(-29,-26),(0,-32),(29,-26),(55,4),(71,41)],12)
        stripe([(0,-56),(0,69)],10,gold)
        crest([(0,-85),(20,-46),(0,-55)])
        pair([(0,28),(22,49),(22,68),(0,47)])
    elif mark == 'arrows':
        for d in (-1,1):
            stripe([(-d*55,55),(d*46,-46)],10,gold)
        pair([(62,-62),(50,-17),(17,-50)])
        pair([(61,37),(34,10),(33,33),(10,34),(37,61),(57,57)])
        dot(0,0,16)
        dot(0,-53,13,gold)
    elif mark in ('elk','antlers'):
        for d in (-1,1):
            for pts in [[(8,-2),(55,-29),(52,-64)],[(28,-15),(25,-55)],[(52,-28),(74,-43)]]:
                stripe([(d*x,y) for x,y in pts],10)
        if mark=='elk':
            crest([(0,-21),(20,-16),(53,-10),(26,8),(12,63),(0,67)],gold)
            pair([(9,7),(20,6),(15,17)],ink)
            dot(0,55,7,ink)
        else:
            crest([(0,-9),(38,29),(0,68)],gold)
            crest([(0,12),(17,29),(0,47)],ink)
            dot(0,-59,13,gold)
    elif mark=='salmon':
        poly([(-65,0),(-32,-31),(8,-36),(42,-16),(78,-37),(64,0),(78,37),(42,16),(7,32),(-33,28)])
        poly([(-13,-23),(14,-52),(33,-20)],gold)
        dot(-31,-7,7,ink)
        stripe([(-10,-23),(-2,0),(-10,22)],7,ink)
        wave(52,47)
    elif mark=='owl':
        crest([(0,-43),(27,-39),(63,-60),(52,7),(32,53),(0,69)])
        for d in (-1,1):
            dot(d*23,-6,21,ink)
            dot(d*23,-6,10,gold)
            dot(d*23,-6,5,ink)
        crest([(0,14),(11,19),(0,38)],ink)
    elif mark=='pine':
        crest([(0,-82),(35,-25),(18,-25),(54,9),(31,9),(65,45),(9,45),(9,69),(0,69)])
        dot(-48,-43,12,gold)
    elif mark=='horse':
        poly([(-37,60),(-32,27),(-19,4),(-44,17),(-62,2),(-27,-39),(-22,-67),(-7,-50),(17,-50),
              (45,-38),(66,4),(46,-3),(62,36),(38,25),(47,60)])
        dot(-21,-26,5,ink)
        stripe([(-7,-41),(8,-23),(13,6),(1,39)],8,ink)
        stripe([(-59,4),(-29,30),(10,29)],6,gold)
    elif mark=='walrus':
        dot(0,-14,48)
        for d in (-1,1):
            dot(d*19,-26,6,ink)
        pair([(9,5),(36,5),(29,51),(12,75)],gold)
        dot(0,-5,11,ink)
        stripe([(-65,4),(65,4)],5,ink)
    elif mark=='orca':
        poly([(-81,18),(-66,-6),(-25,-22),(-1,-64),(12,-23),(51,-6),(80,-27),(74,-2),(83,15),(49,6),(14,26),(-47,30)])
        poly([(-42,10),(-27,-6),(0,-5),(-12,10)],ink)
        wave(50,53)
    elif mark in ('junk','sail','boat'):
        crest([(0,23),(79,12),(48,49),(0,49)])
        wave(65,41)
        if mark=='junk':
            for x,y in [(-55,-35),(-14,-79),(28,-41)]:
                poly([(x+2,8),(x,y+11),(x+31,y),(x+33,8)],gold)
                stripe([(x-2,y+26),(x+35,y+18)],5,ink)
        elif mark=='sail':
            poly([(-68,9),(22,-80),(12,4)],gold)
            poly([(25,3),(37,-45),(63,-2)])
        else:
            dot(0,-29,26,gold)
            for x in (-52,-34,34,52):
                stripe([(x-9,-22),(x+9,21)],7)
    elif mark=='grain':
        stripe([(0,-45),(0,80)],9)
        crest([(0,-81),(12,-59),(0,-31)],gold)
        for y in (-40,-11,18):
            pair([(9,y+8),(44,y-14),(37,y+10),(9,y+27)])
        pair([(3,59),(58,17),(39,53),(3,72)],gold)
    elif mark=='shell':
        crest([(0,-61),(36,-55),(63,-35),(77,-6),(23,46),(32,64),(0,58)])
        for x in (-53,-20,20,53):
            poly([(x-6,-49+abs(x)*.55),(x+6,-49+abs(x)*.55),(x*.21,36)],ink)
        dot(0,44,14,gold)
    elif mark=='terraces':
        dot(0,-52,17,gold)
        for y,w in [(-14,28),(11,43),(36,60),(61,48)]:
            stripe([(-w,y-11),(0,y+1),(w,y-11)],13)
    elif mark=='kingfisher':
        poly([(-71,41),(-35,-16),(1,-25),(26,-49),(56,-46),(81,-29),(49,-28),
              (19,17),(-18,20),(-43,58),(-43,28)])
        poly([(-72,-53),(-15,-42),(13,-7),(-22,5),(-53,-9),(-26,-13)],gold)
        dot(39,-38,5,ink)
    elif mark=='pot':
        crest([(0,-63),(31,-63),(19,-40),(52,-11),(53,18),(33,58),(0,58)])
        stripe([(-30,-31),(30,-31)],7,ink)
        stripe([(-53,7),(-27,-9),(0,10),(27,-9),(53,7)],10,ink)
        stripe([(-41,35),(41,35)],8,ink)
    elif mark=='turtle':
        dot(0,-59,18,gold)
        pair([(18,-13),(65,-51),(65,-16),(21,13)],gold)
        pair([(19,20),(55,46),(43,59),(10,32)],gold)
        draw.ellipse([pt(-39,-42),pt(39,61)],silk)
        crest([(0,-31),(25,-11),(25,23),(0,47)],ink)
        crest([(0,-15),(16,4),(0,26)],gold)
    elif mark=='blossom':
        radial([(0,-80),(20,-49),(12,-25),(0,-12),(-16,-28),(-20,-49)],7)
        dot(0,0,23,ink)
        dot(0,0,16,gold)
    elif mark=='palm':
        poly([(-22,51),(-1,4),(3,-38),(13,-24),(13,9),(-2,51)],gold)
        for y in (-36,-8,20):
            pair([(0,-28),(29,y-19),(55,y-17),(74,y+8),(31,y+1)])
        wave(57,58)
    elif mark=='gong':
        dot(0,0,68,gold)
        dot(0,0,55,ink)
        dot(0,0,39)
        dot(0,0,16,gold)
        radial([(-9,-65),(0,-86),(9,-65)],8,gold)
    elif mark=='waterbird':
        stripe([(4,13),(39,-4),(52,-39),(30,-60),(2,-55)],15)
        poly([(18,-63),(-42,-40),(15,-47)],gold)
        poly([(-76,-16),(-21,-7),(49,10),(26,36),(-29,27)])
        poly([(-69,-41),(-21,-32),(5,8),(-34,3)],gold)
        dot(25,-59,4,ink)
        wave(50,53)
    elif mark=='pearl':
        dot(0,-17,32)
        pair([(0,47),(43,13),(68,-27),(68,17),(42,43),(0,63)],gold)
        pair([(0,35),(29,15),(60,-43),(69,-35),(41,13),(0,52)])
    elif mark=='lotus':
        crest([(0,-80),(22,-38),(0,7)],gold)
        pair([(3,20),(33,-35),(61,-53),(44,-2),(10,27)])
        pair([(4,37),(49,5),(88,0),(54,36),(9,46)],gold)
        dot(0,36,12)
        stripe([(-49,59),(49,59)],10)
    elif mark=='tower':
        crest([(0,-90),(17,-47),(27,-47),(27,-28),(38,-28),(38,-7),(50,-7),
               (50,42),(57,42),(57,58),(0,58)],gold)
        for y in (-41,-21,0):
            stripe([(-21,y),(21,y)],6,ink)
        stripe([(-60,67),(60,67)],9)
        crest([(0,7),(18,25),(18,58),(0,58)],ink)
    elif mark=='bamboo':
        for y in (-49,-8,33):
            stripe([(0,y),(0,y+33)],16,gold)
        for x,y in [(-1,-55),(1,-32),(-1,-5),(1,20)]:
            poly([(8*x,y),(x*28,y-27),(x*56,y-36),(x*41,y-8)])
    elif mark=='hall':
        crest([(0,-80),(43,4),(54,8),(54,17),(0,17)],gold)
        crest([(0,-42),(14,-1),(0,-7)],ink)
        for x in (-35,0,35):
            stripe([(x,11),(x,60)],11)
        stripe([(-53,42),(53,42)],8)
    elif mark=='spires':
        for x in (-48,48,0):
            y = -82 if x==0 else -44
            poly([(x,y),(x+12,y+30),(x+12,y+40),(x+20,y+48),
                  (x+20,41),(x-20,41),(x-20,y+48),(x-12,y+40),(x-12,y+30)],gold if x==0 else silk)
            stripe([(x,13),(x,41)],12,ink)
        wave(58,55)
    else:
        raise ValueError(f'No motif for {tag}')
    image.resize((384,256), Image.Resampling.LANCZOS).save(path, optimize=True)

