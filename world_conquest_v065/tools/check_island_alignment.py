"""Read-only native-background/source-coast and independent earcut-area audit."""
import json,sys,math
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFilter
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from core.map_data import read_map_records

def main():
    import mapbox_earcut
    Image.MAX_IMAGE_PIXELS=None
    report=dict(release='v144',method='Compare source land union against exact baked water colors at native4.5x; allow3 native pixels for coastline stroke/raster rounding. Earcut area vs float64 shoelace. No data editing.',maps={})
    for scenario in ('world_1401_1350','japan_1400'):
        path=ROOT/'maps'/scenario/'wc_world_map.txt';w,h,records=read_map_records(path)
        data=json.loads(path.with_name('province_polygons.json').read_bytes())['polygons']
        land={r[0]:data[r[0]] for r in records if r[1] not in ('Sea Zone','Ocean')}
        source=ROOT/'assets/backgrounds'/f'{scenario}_background.png'
        with Image.open(source) as native:
            scale=native.width/w;mask=Image.new('L',native.size);draw=ImageDraw.Draw(mask)
            candidates=[];bad_area=[];parts=0
            for name,rings in land.items():
                xs=[x for ring in rings for x,y in ring];ys=[y for ring in rings for x,y in ring]
                bounds=(min(xs),min(ys),max(xs),max(ys))
                if max(bounds[2]-bounds[0],bounds[3]-bounds[1])<100 or len(rings)>1:candidates.append((name,bounds))
                for ring in rings:
                    if len(ring)<3:continue
                    draw.polygon([(x*scale,y*scale) for x,y in ring],fill=255)
                    points=np.asarray(ring,dtype='f8');indices=mapbox_earcut.triangulate_float64(points,np.array([len(points)],dtype='u4'))
                    area=abs(np.sum(points[:,0]*np.roll(points[:,1],-1)-np.roll(points[:,0],-1)*points[:,1]))/2
                    tri=points[indices].reshape((-1,3,2));a=tri[:,1]-tri[:,0];b=tri[:,2]-tri[:,0]
                    actual=np.abs(a[:,0]*b[:,1]-a[:,1]*b[:,0]).sum()/2;parts+=1
                    if abs(actual-area)>max(1e-7,area*1e-7):bad_area.append(dict(province=name,source_area=float(area),triangle_area=float(actual)))
            rows=[]
            for name,bounds in candidates:
                a,b,c,d=bounds;box=(max(0,math.floor(a*scale)-8),max(0,math.floor(b*scale)-8),min(native.width,math.ceil(c*scale)+9),min(native.height,math.ceil(d*scale)+9))
                if (box[2]-box[0])*(box[3]-box[1])>1800000:continue
                rgb=np.asarray(native.crop(box).convert('RGB'));water=np.zeros(rgb.shape[:2],dtype=bool)
                for color in ((16,43,60),(21,53,72),(26,64,82),(35,76,90)):water|=np.all(rgb==color,axis=2)
                expected=mask.crop(box)
                if not water.any() or not np.any(np.asarray(expected)==0):continue
                interior=np.asarray(expected.filter(ImageFilter.MinFilter(7)))>0
                exterior=np.asarray(expected.filter(ImageFilter.MaxFilter(7)))==0
                count=int(np.count_nonzero(interior&water)+np.count_nonzero(exterior&~water))
                rows.append(dict(province=name,interior_mismatch_pixels=count,box=list(box)))
            worst=sorted(rows,key=lambda r:r['interior_mismatch_pixels'],reverse=True)[:12]
            report['maps'][scenario]=dict(land_parts_checked=parts,area_mismatches=bad_area,island_or_disconnected_candidates=len(rows),
                candidates_with_interior_mismatch=sum(r['interior_mismatch_pixels']>0 for r in rows),worst=worst)
            for index,row in enumerate(worst[:3]):
                crop=native.crop(tuple(row['box'])).convert('RGB');overlay=ImageDraw.Draw(crop)
                for ring in land[row['province']]:overlay.line([(x*scale-row['box'][0],y*scale-row['box'][1]) for x,y in (*ring,ring[0])],fill='#ffd84d',width=1)
                crop.thumbnail((1000,800));crop.save(ROOT/f'validation_current/island_alignment_v144_{scenario}_{index}.png')
        del mask
        print(scenario,report['maps'][scenario]['candidates_with_interior_mismatch'],'interior mismatch candidates;',len(bad_area),'area errors',flush=True)
    (ROOT/'validation_current/island_alignment_v144.json').write_text(json.dumps(report,indent=2))

if __name__=='__main__':main()
