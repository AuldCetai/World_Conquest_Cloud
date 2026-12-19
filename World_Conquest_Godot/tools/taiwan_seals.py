"""Original landscape motifs for the campaign's nine Taiwan community flags."""
from math import cos, sin, radians
from pathlib import Path
from PIL import Image, ImageColor, ImageDraw


def create(realm, path):
    """Render a 3:2 campaign banner. These designs are modern game symbols."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tag = realm['tag']
    base = ImageColor.getrgb(realm['color'])
    k = 3
    image = Image.new('RGB', (384*k, 256*k), base)
    pen = ImageDraw.Draw(image)
    ink = tuple(round(v*.18+w*.82) for v,w in zip(base,(13,20,27)))
    shell = '#fff3d4'
    rust = '#efaf5d'

    def pt(x,y):
        return (round((192+x)*k), round((128+y)*k))

    def poly(points, fill=shell):
        pen.polygon([pt(*p) for p in points], fill)

    def stripe(points, width=8, fill=shell):
        pen.line([pt(*p) for p in points], fill, width=round(width*k), joint='curve')

    def dot(x,y,r,fill=shell):
        pen.ellipse([pt(x-r,y-r),pt(x+r,y+r)],fill)

    def mirrored(points, fill=shell):
        poly(points + [(-x,y) for x,y in reversed(points)],fill)

    def tide(y):
        stripe([(-59,y),(-30,y+8),(0,y),(30,y+8),(59,y)],7,rust)

    for sign in (-1,1):
        for x,w,c in [(180,24,ink),(173,4,rust),(127,6,ink)]:
            stripe([(sign*x,-128),(sign*x,128)],w,c)
        x = sign*149
        for y in range(-144,145,48):
            poly([(x-20,y-16),(x+20,y+16),(x+20,y-16),(x-20,y+16)],ink)
            poly([(x,y-9),(x+8,y),(x,y+9),(x-8,y)],shell)
    for r,fill in [(118,ink),(113,rust),(107,ink)]:
        mirrored([(0,-r),(.72*r,-.72*r),(r,0),(.72*r,.72*r),(0,r)],fill)

    if tag == 'TKEG':  # Egret searching the shallows
        tide(60)
        for a,b in [(-17,-31),(3,15)]:
            stripe([(a,15),(a,39),(b,56)],6,rust)
        poly([(-79,-27),(-14,-16),(15,-23),(35,-10),(21,13),(-9,22),(-45,6)])
        stripe([(26,2),(22,-27),(0,-50),(15,-70),(35,-70)],14)
        dot(35,-70,11)
        poly([(44,-74),(78,-63),(44,-64)],rust)
        dot(35,-73,3,ink)
        poly([(-49,-14),(-1,-6),(10,4),(-25,0)],ink)
    elif tag == 'TTKS':  # West coast shell
        for angle in range(-72,73,18):
            a = radians(angle)
            x,y = 88*sin(a),42-110*cos(a)
            poly([(0,50),(x-12*cos(a),y-13*sin(a)),(x+12*cos(a),y+13*sin(a))])
            dot(x,y,12)
        for angle in range(-63,64,18):
            a = radians(angle)
            stripe([(0,46),(84*sin(a),42-107*cos(a))],5,ink)
        mirrored([(0,28),(32,34),(41,52),(0,52)],rust)
        dot(0,51,14,rust)
    elif tag == 'TATA':  # Mountain ridge and woven lozenge
        poly([(-86,20),(-48,-34),(-29,-18),(0,-80),(36,-10),(52,-29),(86,20)])
        mirrored([(0,-47),(36,20),(0,66)],ink)
        mirrored([(0,-28),(26,16),(0,54)],rust)
        mirrored([(0,-5),(11,16),(0,32)],ink)
        stripe([(-72,34),(-46,34),(0,82),(46,34),(72,34)],8)
    elif tag == 'TKAV':  # Raised riverside storehouse
        tide(58)
        mirrored([(0,-73),(75,-19),(57,-19),(0,-53)],rust)
        mirrored([(0,-42),(50,-10),(50,20),(0,20)])
        for x in (-39,39):
            stripe([(x,19),(x,43)],10)
        poly([(-12,20),(-12,-10),(12,-10),(12,20)],ink)
        stripe([(14,15),(32,42)],6,rust)
        stripe([(-56,26),(56,26)],6,rust)
    elif tag == 'TSIR':  # Deer of the southwestern plains
        for sign in (-1,1):
            stripe([(12*sign,-26),(54*sign,-43),(65*sign,-69)],9,rust)
            stripe([(37*sign,-36),(30*sign,-74)],8,rust)
            stripe([(46*sign,-42),(74*sign,-43)],7,rust)
        mirrored([(0,-27),(25,-23),(36,-7),(29,27),(11,66),(0,68)])
        mirrored([(0,3),(58,-16),(82,-12),(61,6),(0,18)])
        for sign in (-1,1):
            dot(17*sign,9,6,ink)
        mirrored([(0,41),(11,43),(5,52),(0,54)],ink)
    elif tag == 'TBUN':  # Millet
        stripe([(0,75),(0,-76)],9,rust)
        for sign in (-1,1):
            for y in (-40,-19,2,23):
                poly([(5*sign,y+5),(13*sign,y-12),(39*sign,y-24),(34*sign,y-6),
                      (26*sign,y),(5*sign,y+11)])
            poly([(0,66),(38*sign,19),(75*sign,6),(54*sign,33)],rust)
        mirrored([(0,-87),(11,-68),(0,-48)])
    elif tag == 'TPAI':  # Layered slate roof
        mirrored([(0,-67),(85,-21),(75,-13),(0,-49)],rust)
        for y in (-35,-13,9):
            mirrored([(0,y),(69,y+30),(69,y+44),(0,y+14)])
        for x in (-48,48):
            stripe([(x,32),(x,60)],15)
        stripe([(-56,62),(56,62)],9,rust)
    elif tag == 'TAMI':  # Flying fish
        dot(24,-46,27,rust)
        poly([(-85,-14),(-51,4),(-17,-8),(42,-18),(72,-13),(88,-3),(57,14),
              (18,21),(-44,16),(-70,44),(-66,11)])
        poly([(29,-9),(-18,-57),(-58,-65),(-26,-13),(1,0)])
        poly([(34,2),(-27,36),(-54,50),(1,44)])
        dot(56,-4,5,ink)
        stripe([(-40,11),(0,4),(27,5)],5,ink)
        tide(62)
    elif tag == 'TPYU':  # Tree fern
        mirrored([(0,-30),(9,-19),(14,64),(0,70)],rust)
        for sign in (-1,1):
            for i in range(3):
                end = [(-77,38),(-38,72),(17,84)][i]
                y,x=end
                poly([(0,-18),(x*.42*sign,y-11),(x*.8*sign,y-8),(x*sign,y+12),
                      (x*.65*sign,y+7),(x*.35*sign,y+10),(2*sign,-3)])
        mirrored([(0,-9),(38,9),(57,48),(28,29),(0,2)])
        dot(0,-16,10,rust)
    else:
        raise ValueError(f'No Taiwan flag motif for {tag}')
    image.resize((384,256),Image.Resampling.LANCZOS).save(path,'PNG',optimize=True)
