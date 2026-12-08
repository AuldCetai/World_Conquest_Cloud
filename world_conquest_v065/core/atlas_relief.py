"""Offline, illustrative terrain accents; no DEM or authoritative geometry edits."""
import hashlib,json
from pathlib import Path


def build_relief(geometry,territories,environments,size):
    from PIL import Image,ImageDraw,ImageChops,ImageFilter
    image=Image.new('RGBA',size);land=Image.new('L',size);land_draw=ImageDraw.Draw(land)
    for name in sorted(geometry):
        if name not in territories or territories[name][2] in ('Sea Zone','Ocean'):continue
        rings=geometry[name];terrain,vegetation=environments.get(name,('Plains','Grassland'))
        xs=[x for ring in rings for x,y in ring];ys=[y for ring in rings for x,y in ring]
        if not xs:continue
        from math import floor,ceil
        a,b,c,d=floor(min(xs)),floor(min(ys)),ceil(max(xs))+1,ceil(max(ys))+1
        mask=Image.new('L',(c-a,d-b));md=ImageDraw.Draw(mask)
        for ring in rings:
            md.polygon([(x-a,y-b) for x,y in ring],fill=255);land_draw.polygon(ring,fill=255)
        tile=Image.new('RGBA',mask.size);draw=ImageDraw.Draw(tile)
        if terrain=='Desert':draw.rectangle((0,0,c-a,d-b),fill=(196,153,81,12))
        for y in range((b//18)*18,d,18):
            for x in range((a//18)*18,c,18):
                px,py=x-a+(y//18%2)*7,y-b
                if terrain in ('Mountains','Highlands','Hills'):
                    h=7 if terrain=='Mountains' else 4
                    draw.line((px-5,py+3,px,py-h),fill=(15,25,31,32),width=1)
                    draw.line((px,py-h,px+5,py+3),fill=(246,238,212,30),width=1)
                elif vegetation in ('Forest','Jungle'):
                    draw.ellipse((px,py,px+3,py+3),fill=(17,47,35,15))
        tile.putalpha(ImageChops.multiply(tile.getchannel('A'),mask));image.alpha_composite(tile,(a,b))
    # Soft coastal depth is baked once, outside the land mask only.
    coast=land.filter(ImageFilter.GaussianBlur(6))
    coast=ImageChops.multiply(coast,ImageChops.invert(land)).point(lambda v:v//5)
    water=Image.new('RGBA',size,(97,172,182,0));water.putalpha(coast)
    return Image.alpha_composite(water,image)


def load_relief(folder,map_path,geometry_path):
    from PIL import Image
    folder=Path(folder)
    manifest_path=folder/'manifest.json'
    if not manifest_path.is_file():return None
    record=json.loads(manifest_path.read_text())
    if any(record[key]!=hashlib.sha256(Path(path).read_bytes()).hexdigest()
           for key,path in (('map_sha256',map_path),('geometry_sha256',geometry_path))):return None
    path=folder/'relief.png'
    if record['image_sha256']!=hashlib.sha256(path.read_bytes()).hexdigest():return None
    with Image.open(path) as source:return source.convert('RGBA')


class AtlasBackground:
    """Composite the baked accent crop into existing background chunks only."""
    def __init__(self,source,relief):
        self.source=source;self.relief=relief;self.size=source.size
        self.width,self.height=self.size;self.mode='RGB';self.info=source.info
    def load(self):pass
    @property
    def decoded_bytes(self):return getattr(self.source,'decoded_bytes',self.width*self.height*3)+self.relief.width*self.relief.height*4
    @property
    def tile_reads(self):return getattr(self.source,'tile_reads',0)
    def sample_chunk(self,zoom,bounds,logical_size):
        from PIL import Image
        from math import floor,ceil
        if hasattr(self.source,'sample_chunk'):base=self.source.sample_chunk(zoom,bounds,logical_size)
        else:
            sx=self.width/(logical_size[0]*zoom);sy=self.height/(logical_size[1]*zoom)
            base=self.source.resize((bounds[2]-bounds[0],bounds[3]-bounds[1]),Image.Resampling.BILINEAR,
                box=(bounds[0]*sx,bounds[1]*sy,bounds[2]*sx,bounds[3]*sy))
        left,top,right,bottom=bounds
        # Quarter-step zooms are rational: align source and target crops to the
        # same period so PIL coefficient rounding is identical across chunks.
        from fractions import Fraction
        ratio=Fraction(str(zoom)).limit_denominator(1024);n,d=ratio.numerator,ratio.denominator
        ax=(left//n-1)*d;ay=(top//n-1)*d
        bx=((right+n-1)//n+1)*d;by=((bottom+n-1)//n+1)*d
        accent=self.relief.crop((ax,ay,bx,by)).resize(((bx-ax)*n//d,(by-ay)*n//d),Image.Resampling.BILINEAR)
        ox,oy=ax*n//d,ay*n//d
        accent=accent.crop((left-ox,top-oy,right-ox,bottom-oy))
        return Image.alpha_composite(base.convert('RGBA'),accent).convert('RGB')
