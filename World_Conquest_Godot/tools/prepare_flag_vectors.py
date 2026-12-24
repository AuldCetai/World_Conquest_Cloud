"""Offline vector masters for the existing flat flag/mon artwork.

Retain supplied detailed heraldry as its original raster. No invented heraldry;
Japanese placeholder lettering is removed. Runtime never traces or resizes files.
Run with the map-tool Python environment (Pillow + Shapely).
"""
from pathlib import Path
import hashlib,json,math
from PIL import Image
from shapely.geometry import box,Polygon
from shapely.ops import unary_union
ROOT=Path(__file__).resolve().parents[1]
def shape(geometry,color):
 out=[]
 for p in ([geometry] if geometry.geom_type=='Polygon' else getattr(geometry,'geoms',[])):
  if p.geom_type!='Polygon' or p.area<.5:continue
  x,y,xx,yy=p.bounds;w,h=xx-x,yy-y
  if len(p.interiors)==1 and .9<w/h<1.1 and Polygon(p.exterior).area/(math.pi*w*h/4)>.95:
   inside=Polygon(p.interiors[0]);ix,iy,ixx,iyy=inside.bounds;iw,ih=ixx-ix,iyy-iy
   if .9<iw/ih<1.1 and inside.area/(math.pi*iw*ih/4)>.95:
    def ellipse(a,b,c,d):
     cx,cy=(a+c)/2,(b+d)/2;rx,ry=(c-a)/2,(d-b)/2
     return f'M {c:g},{cy:g} A {rx:g},{ry:g} 0 1 0 {a:g},{cy:g} A {rx:g},{ry:g} 0 1 0 {c:g},{cy:g} Z'
    out.append(f'<path d="{ellipse(x,y,xx,yy)} {ellipse(ix,iy,ixx,iyy)}" fill="{color}" fill-rule="evenodd"/>');continue
  if not p.interiors and p.area/(w*h)>.99:
   out.append(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="{color}"/>');continue
  if not p.interiors and .85<w/h<1.17 and p.area/(math.pi*w*h/4)>.93:
   out.append(f'<ellipse cx="{(x+xx)/2:g}" cy="{(y+yy)/2:g}" rx="{w/2:g}" ry="{h/2:g}" fill="{color}"/>');continue
  paths=[]
  for ring in [p.exterior,*p.interiors]:
   pts=list(ring.simplify(.55).coords)
   paths.append('M'+' L'.join(f'{a:.2f},{b:.2f}' for a,b in pts)+' Z')
  out.append(f'<path d="{" ".join(paths)}" fill="{color}" fill-rule="evenodd"/>')
 return ''.join(out)
def runs(image,color,japan=False):
 width,height=image.size;rects=[];pixels=image.load()
 for y in range(height-22 if japan else height):
  x=0
  while x<width:
   if pixels[x,y]!=color:x+=1;continue
   first=x;x+=1
   while x<width and pixels[x,y]==color:x+=1
   rects.append(box(first,y,x,y+1))
 return unary_union(rects) if rects else None
def main():
 dest=ROOT/'Assets/flags/vector';dest.mkdir(parents=True,exist_ok=True);records={}
 japan=json.loads((ROOT/'data/scenarios/japan_1400/map.json').read_text(encoding='utf-8-sig'))['countries']
 for src in sorted((ROOT/'Assets/flags/countries').glob('*.png')):
  image=Image.open(src).convert('RGB');width,height=image.size;is_japan=src.stem in japan and src.stem.startswith('J');bg=image.getpixel((0,0));layers=[]
  if is_japan:image=image.quantize(colors=3).convert('RGB')
  colors=image.getcolors(32)
  if colors is None:continue # Existing detailed heraldry is preferable to a lossy trace.
  if is_japan:
   # Original source is a flat ivory crest plus tag text; remove the latter by
   # component area, retaining all substantial parts of the existing emblem.
   bright=[c for _,c in colors if sum(c)>sum(bg)+40]
   geometries=[runs(image,c,True) for c in bright];geometries=[g for g in geometries if g is not None]
   if not geometries:continue
   g=unary_union(geometries);parts=[p for p in ([g] if g.geom_type=='Polygon' else g.geoms) if p.area>=65]
   if not parts:continue
   crest=unary_union(parts);x,y,xx,yy=crest.bounds
   from shapely import affinity
   crest=affinity.translate(crest,width/2-(x+xx)/2,height/2-(y+yy)/2)
   dark=tuple(round(c*.70) for c in bg);base='#'+''.join(f'{c:02x}' for c in dark)
   layers=[f'<rect width="{width}" height="{height}" fill="{base}"/>',shape(crest,'#f8f0d7')]
  else:
   colors.sort(reverse=True)
   base='#'+''.join(f'{c:02x}' for c in colors[0][1]);layers=[f'<rect width="{width}" height="{height}" fill="{base}"/>']
   for _,color in colors[1:]:
    geometry=runs(image,color)
    if geometry is not None:layers.append(shape(geometry,'#'+''.join(f'{c:02x}' for c in color)))
  svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="384" height="256" viewBox="0 0 {width} {height}">'+''.join(layers)+'</svg>\n'
  file=dest/(src.stem+'.svg');file.write_text(svg,encoding='utf-8')
  records[src.name]={'source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'vector':file.relative_to(ROOT).as_posix(),'japanese_mon':is_japan}
 (dest/'index.json').write_text(json.dumps({'version':1,'raster_size':[384,256],'flags':records},indent=2)+'\n',encoding='utf-8')
 print(f'{len(records)} vector flags; {sum(row["japanese_mon"] for row in records.values())} cleaned Japanese mon. Detailed originals retained.')
if __name__=='__main__':
 main()
 from finish_png_assets import finish
 finish()
