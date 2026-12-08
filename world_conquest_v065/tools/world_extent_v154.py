"""Offline southern trim of the installed manual World1400 derivative.

The authoritative user configuration is never modified. Crop pixels, do not
rescale geography. Runtime requires no geometry authoring dependency.
"""
import json,math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
REMOVED='World1400 District 1688'

def trim_document(document,removed):
    from tools.australia_testing import geometry_tools,rings
    Polygon,box,union=geometry_tools()
    if removed not in document.rows:raise ValueError('Missing southern province: '+removed)
    if document.rows[removed][1] in ('Sea Zone','Ocean'):raise ValueError('Choose a land province')
    if any(c.get('capital_provinces',{}).get(document.map_id)==removed for c in document.countries['countries']):raise ValueError('Cannot remove a national capital')
    old_height=document.height;polygons=document.geometry['polygons']
    removed_rings=polygons.pop(removed);document.rows.pop(removed)
    height=math.ceil(max(y for p,rs in polygons.items() if document.rows[p][1] not in ('Sea Zone','Ocean') for ring in rs for x,y in ring))
    bounds=box(0,0,document.width,height);deleted=[removed];clipped=[]
    for p in list(polygons):
        rs=polygons[p]
        if max(y for ring in rs for x,y in ring)<=height:continue
        shape=union([Polygon(r).buffer(0) for r in rs]).intersection(bounds)
        if shape.is_empty or shape.area<1e-8:
            deleted.append(p);polygons.pop(p);document.rows.pop(p);continue
        polygons[p]=rings(shape);clipped.append(p)
        from shapely.geometry import Point
        row=document.rows[p]
        if not shape.covers(Point(float(row[2]),float(row[3]))):
            center=shape.representative_point();row[2:4]=[str(center.x),str(center.y)]
    for row in document.rows.values():row[5]=';'.join(q for q in row[5].split(';') if q and q not in deleted)
    for name,catalog in document.catalogs.items():
        entry=catalog['maps'][document.map_id]
        if name=='regions.json':
            for region in entry['regions'].values():region['provinces']=[p for p in region['provinces'] if p not in deleted]
            for k,values in entry.get('initial_known_water',{}).items():entry['initial_known_water'][k]=[p for p in values if p not in deleted]
        else:
            for p in deleted:entry.pop(p,None)
    document.height=height;document.geometry['height']=height
    for key in ('shared_edges','water_boundaries','render_outlines','render_borders'):document.geometry.pop(key,None)
    document.validate()
    return dict(removed=deleted,clipped_water=clipped,old_height=old_height,height=height,removed_rings=removed_rings)

def apply():
    from core.map_editor_document import MapDocument
    from core.background_pyramid import build_pyramid
    from PIL import Image,ImageDraw,ImageFilter
    from PIL.PngImagePlugin import PngInfo
    target=ROOT/'maps/world_1400';document=MapDocument(target/'wc_world_map.txt')
    if REMOVED not in document.rows:return json.loads((target/'provenance.json').read_text())
    report=trim_document(document,REMOVED)
    background=ROOT/'assets/backgrounds/world_1400_testing_background.png'
    Image.MAX_IMAGE_PIXELS=160_000_000
    folder=background.parent/'tiles'/background.stem
    previous=json.loads((folder/'manifest.json').read_text())
    # Keep an uncropped authoring master so repeat manual imports cannot crop
    # an already-cropped image a second time.
    source=background.parent/'source/world_1400_before_southern_trim.png'
    if not source.is_file():raise ValueError('Missing uncropped authoring background: '+str(source))
    with Image.open(source) as original:
        original.load();sx=original.width/document.width;sy=original.height/report['old_height']
        image=original.crop((0,0,original.width,math.ceil(report['height']*sy))).convert('RGB')
        # Remove the discarded island's baked relief/coast, including its fringe.
        mask=Image.new('L',image.size);draw=ImageDraw.Draw(mask)
        for ring in report['removed_rings']:draw.polygon([(x*sx,y*sy) for x,y in ring],fill=255)
        mask=mask.filter(ImageFilter.MaxFilter(7))
        image.paste(original.convert('RGB').getpixel((0,original.height-1)),(0,0),mask)
        metadata=PngInfo();metadata.add_text('wc_exclusions_baked','1');metadata.add_text('wc_logical_size',f'{document.width},{document.height}')
        image.save(background,pnginfo=metadata);report['native_size']=list(image.size);image.close()
    manifest=build_pyramid(background,folder,(document.width,document.height),scales=tuple(float(k) for k in previous['levels']))
    for k in ('source_background_sha256','australia_coastline_sha256'):
        if k in previous:manifest[k]=previous[k]
    manifest['southern_trim']=REMOVED
    (folder/'manifest.json').write_text(json.dumps(manifest,indent=2))
    # Retire stale tiles only inside this specific derived pyramid, retaining all
    # surviving tile names and the other maps' background assets.
    for key,level in manifest['levels'].items():
        cols=math.ceil(level['size'][0]/manifest['tile_size']);rows=math.ceil(level['size'][1]/manifest['tile_size'])
        for p in (folder/key).glob('*_*.png'):
            x,y=map(int,p.stem.split('_'))
            if x>=cols or y>=rows:p.unlink()
    (target/'wc_world_map.txt').write_text(document.text(),encoding='utf-8')
    (target/'province_polygons.json').write_text(json.dumps(document.geometry,separators=(',',':')))
    for name,catalog in document.catalogs.items():
        path=ROOT/'data/scenarios'/name;data=json.loads(path.read_text());data['maps'][document.map_id]=catalog['maps'][document.map_id];path.write_text(json.dumps(data))
    land=sum(r[1] not in ('Sea Zone','Ocean') for r in document.rows.values())
    path=ROOT/'data/content/wc_map_registry.json';data=json.loads(path.read_text());entry=next(m for m in data['maps'] if m['id']==document.map_id)
    entry.update(name=f'World 1400 - Edited baseline ({land} land provinces)',province_count=len(document.rows),land_province_count=land,ocean_location_count=sum(r[1]=='Ocean' for r in document.rows.values()))
    path.write_text(json.dumps(data,indent=2))
    report.pop('removed_rings');report.update(land=land,water=len(document.rows)-land)
    path=target/'provenance.json';provenance=json.loads(path.read_text());provenance.update(land=land,water=len(document.rows)-land,southern_trim=report);path.write_text(json.dumps(provenance,indent=2))
    (ROOT/'validation_current/southern_trim_v154.json').write_text(json.dumps(report,indent=2))
    return provenance

if __name__=='__main__':print(json.dumps(apply()['southern_trim'],indent=2))
