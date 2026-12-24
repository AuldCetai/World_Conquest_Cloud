"""Snow-laden larches and bathymetry. Build from the installed survey."""
import math, struct, zlib
from concurrent.futures import ThreadPoolExecutor
from PIL import Image,ImageDraw,ImageFilter
from scipy.ndimage import distance_transform_edt,gaussian_filter
from pathlib import Path
from frontier_survey import OUT, np, g, feature, GROUPS, polygons
ART = Path(__file__).resolve().parents[1]/"Assets/terrain/frontier_sources"

def pines():
    # A seamless top-down crown atlas. Each whorl has a different azimuth,
    # snow cap and shadow. RGBA layers are blended against the snow pack.
    rng=np.random.default_rng(1400)
    size=1536
    board=Image.new('RGBA',(size,size))
    coords=[]
    for x,y in rng.uniform(0,size,(3800,2)):
        if any(min(abs(a-x),size-abs(a-x))**2+min(abs(b-y),size-abs(b-y))**2<31**2 for a,b in coords):continue
        coords.append((x,y))
    for k,(x,y) in enumerate(sorted(coords,key=lambda q:q[1])):
        x,y=round(x),round(y)
        r=rng.uniform(14,32)
        sprite=Image.new('RGBA',(104,104))
        pen=ImageDraw.Draw(sprite)
        pen.ellipse([52-r*.45,52-r*.51,52+r*1.14,52+r*1.24],fill=(17,42,58,135))
        sprite=sprite.filter(ImageFilter.GaussianBlur(3.1))
        pen=ImageDraw.Draw(sprite)
        depth=rng.uniform(.28,.92)
        for t in range(6):
            n=int((7-t)*1.94)
            rad=r*(1.-t*.159)
            phase=rng.random()*6.28
            for i in range(n):
                theta=phase+6.283*i/n
                length=rad*rng.uniform(.72,1.08)
                dx,dy=math.cos(theta),math.sin(theta)
                width=length*rng.uniform(.17,.31)
                shade=1.-.17*(dx+dy)+rng.uniform(-.13,.14)
                def point(f,s=0):return (52+f*length*dx-s*width*dy,52+f*length*dy+s*width*dx)
                def paint(color):return tuple(min(255,int(c*shade)) for c in color)
                pen.polygon([point(.06),point(.44,-1.2),point(.55,-.57),point(.75,-.81),point(1.),point(.78,.68),point(.56,.51),point(.46,1.1)],fill=paint((29+5*t,61+6*t,66+5*t)))
                pen.polygon([point(.27),point(.5,-.88),point(.79,-.48),point(.99),point(.57,.51)],fill=paint((61+5*t,95+4*t,93+5*t)))
                for k in range(3):
                    a=.47+.12*k
                    pen.line([point(a,.0),point(a+.12,.77-.13*k)],fill=paint((90+6*t,121+4*t,124+3*t)),width=1)
                if rng.random()<depth+.059*t:
                    pen.polygon([point(.18),point(.41,-.86),point(.64,-.39),point(.93),point(.55,.31)],fill=paint((158+11*t,185+8*t,189+8*t)))
        for dx in (-size,0,size):
            for dy in (-size,0,size):
                if -52<x+dx<size+52 and -52<y+dy<size+52:
                    board.alpha_composite(sprite,(x+dx-52,y+dy-52))
    board.resize((1024,1024),Image.Resampling.LANCZOS).save(ART/'larch.png',optimize=True)
    print('Larches',len(coords))

def surf():
    coast=feature('shore')
    # Generate the surf distance from the playable coast. The original
    # bathymetry is used only to exclude land borders and enclosed lakes.
    from frontier_survey import read
    mesh=read(OUT/'geometry.json')
    edges=g.linestrings([[[x,y],[u,v]] for x,y,u,v,a,b in mesh['render_edges'] if b=='JPN-000695'])
    sea=g.STRtree(g.get_parts(g.segmentize(coast,10.)))
    bank=np.unique(sea.query(g.line_interpolate_point(edges,.5,normalized=True),
                             predicate="dwithin",distance=2.2)[0])
    shore=g.multilinestrings(edges[bank])
    # One texel per world unit, surveyed at 3x resolution with a matching
    # halo. The existing camera never has to regenerate a coastal distance.
    side=192
    margin=14
    swath=side+2*margin
    mask=g.STRtree(g.get_parts(shore))
    cells=set()
    for x,y in g.get_coordinates(g.segmentize(shore,5.)):
        for dx in (-13,13):
            for dy in (-13,13):
                cells.add((int((x+dx)//side)*side,int((y+dy)//side)*side))
    def tile(cell):
        x,y=cell
        bounds=g.box(x-margin,y-margin,x+side+margin,y+side+margin)
        image=Image.new('L',(swath*3,swath*3))
        draw=ImageDraw.Draw(image)
        for idx in mask.query(bounds):
            for line in g.get_parts(mask.geometries[idx].intersection(bounds)):
                if line.geom_type!='LineString':continue
                q=g.get_coordinates(line)
                v=np.rint((q-[x-margin,y-margin])*3-.5).astype(int)
                draw.line([tuple(a) for a in v],fill=255,width=1)
        if not image.getbbox():return None
        dist=distance_transform_edt(np.asarray(image)==0)/3.
        area=dist.reshape(swath,3,swath,3).mean(axis=(1,3))
        visible=np.uint8(np.clip(area[margin-1:-margin+1,margin-1:-margin+1]*21.,0,255))
        if visible.min()==255:return None
        return (cell,zlib.compress(visible.tobytes(),6))
    with ThreadPoolExecutor(max_workers=8) as pool:
        tiles=[row for row in pool.map(tile,sorted(cells)) if row]
    with (OUT/'shoals.bin').open('wb') as f:
        f.write(struct.pack('<4sII',b'SHL1',side,len(tiles)))
        for (x,y),data in tiles:
            f.write(struct.pack('<iiI',x,y,len(data)))
            f.write(data)
    print('Coast fields',len(tiles))
def meadows():
    # Keep the new Siberian forest out of camp enclosures, caravan tracks,
    # sailing channels and riverbanks, including props with a motion envelope.
    from frontier_survey import read, HERE
    from PIL import ImageFilter
    geo=read(OUT/'geometry.json')
    water=read(OUT/'water.json')
    size=(6720,2496)
    mask=Image.new('L',(size[0]*3,size[1]*3))
    brush=ImageDraw.Draw(mask)
    def xy(v):return (v[0]+7600,v[1]+5580)
    def plot(v,r):
        x,y=xy(v)
        brush.ellipse((x-r,y-r,x+r,y+r),255)
    def trail(path,width):
        brush.line([xy(p) for p in path],fill=255,width=width,joint='curve')
    for paths in geo['road_paths'].values():
        for path in paths:trail(path,3)
    for dock in geo['harbors']:
        plot(dock['point'],6.)
        trail(dock['connector'],4)
    for site in geo['fort_sites'].values():plot(site['point'],site['radius']+2.3)
    for item in geo['towns'].values():
        x,y,_,_,r=item['site']
        if y>1400:continue
        plot((x,y),min(9,r*.75)+1.4)
    for item in water['rivers']: trail(item['points'],round(item['width']*1.26)+2)
    for lake in water['lakes']:
        for ring in lake['rings']: trail(ring,6)
    with (HERE/'map/frontier_life_sites.bin').open('rb') as f:
        _,_,n=struct.unpack('<8sII',f.read(16))
        lengths=[struct.unpack('<iiI',f.read(12))[2] for _ in range(n)]
        for _ in range(sum(lengths)):
            _,kind,x,y,w,angle,reach,phase=struct.unpack('<II6f',f.read(32))
            if kind<11:plot((x,y),w*.46+1.)
            elif 16<=kind<=23:plot((x,y),abs(reach)+.9)
    mask.resize(size,Image.Resampling.BOX).filter(ImageFilter.GaussianBlur(.34)).save(ART/'glades.png',optimize=True)

if __name__=='__main__':
    pines()
    meadows()
    surf()
