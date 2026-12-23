"""Add one coastline-fitted animated Harbor plan per missing coastal province.

Retains authored plans; does not change geography, province IDs or ownership.
Run with the renderer Python environment (Shapely 2 / NumPy).
"""
import json, math
from pathlib import Path
import shapely as g
from shapely.geometry import Polygon, Point, LineString, GeometryCollection
from prepare_japan_harbors import choose_site, port_bounds

ROOT=Path(__file__).resolve().parents[1]
def read(path):return json.loads((ROOT/path).read_text(encoding='utf-8-sig'))
def small_quay(pid,region,lines,land):
    # A short local access path handles deeply indented shores where a
    # straight driveway to the inland representative point cannot fit.
    for line in sorted(lines,key=lambda s:-s.length)[:20]:
        for fraction in [.5,.25,.75,.1,.9,.4,.6]:
            at=line.interpolate(fraction,normalized=True)
            step=min(.05,line.length*.1)
            a=line.interpolate(max(0,line.length*fraction-step))
            b=line.interpolate(min(line.length,line.length*fraction+step))
            angle=math.atan2(b.y-a.y,b.x-a.x)
            for turn in [0,math.pi]:
                phi=angle+turn;dx,dy=math.cos(phi),math.sin(phi);nx,ny=-dy,dx
                for size in [.3,.2,.1,.05,.025,.0125,.00625,.003]:
                    point=[at.x,at.y]
                    row=dict(province=pid,point=point,scale=size,narrow=True,angle=phi,
                        shoreline=[[at.x+dx*size*v,at.y+dy*size*v] for v in [-1,0,1]],
                        connector=[[at.x-nx*size*v,at.y-ny*size*v] for v in [1.4,.6]],spans=[])
                    sea,yard=port_bounds(row)
                    if land.disjoint(sea) and region.covers(yard):return row
    return None
def main():
    world=read('data/scenarios/japan_1400/campaign_frontier.json')
    polys=read('data/scenarios/japan_1400/polygons.json')['polygons']
    existing={x['province'] for x in read('data/scenarios/japan_1400/harbors.json')['harbors']}
    for module in world['region_modules']:
        data=read(module['geometry'].removeprefix('res://'))
        polys.update(data.get('polygons',{}));existing.update(x['province'] for x in data.get('harbors',[]))
    shapes={k:g.union_all([g.make_valid(Polygon(r)) for r in rings if len(r)>=3]) for k,rings in polys.items() if k in world['provinces']}
    land=g.union_all([s for k,s in shapes.items() if not world['provinces'][k].get('water')])
    # Match the established coast baker: polygon seams and enclosed inland
    # holes are not shorelines, even if a broad sea polygon covers them.
    land=land.buffer(.002).buffer(-.002)
    land=g.union_all([Polygon(part.exterior) for part in g.get_parts(land) if part.geom_type=='Polygon'])
    water=g.union_all([s for k,s in shapes.items() if world['provinces'][k].get('water')])
    print('Loaded geometry; preparing coastal strips',flush=True)
    coast_outline=land.boundary.intersection(water.buffer(.003))
    chunks=[]
    for curve in g.get_parts(coast_outline):
        if curve.geom_type not in ['LineString','LinearRing']:continue
        points=list(curve.coords)
        for start in range(0,len(points)-1,31):chunks.append(LineString(points[start:start+32]))
    coast_index=g.STRtree(chunks)
    print('Indexed shoreline chunks',len(chunks),flush=True)
    g.prepare(land)
    empty=g.STRtree([])
    saved=ROOT/'data/scenarios/japan_1400/coastal_ports.json'
    cached={x['province']:x for x in json.loads(saved.read_text())['harbors']} if saved.exists() else {}
    rows=[];coasts=[];failed=[]
    for pid,p in sorted(world['provinces'].items()):
        if p.get('water') or p.get('impassable') or not p.get('habitable',True) or pid not in shapes:continue
        region=shapes[pid]
        # Ignore lakes and inland boundaries: a proper sea polygon must abut.
        near=coast_index.query(region.envelope.buffer(.004))
        if not len(near):continue
        local=g.union_all(coast_index.geometries[near])
        coast=region.boundary.intersection(local.buffer(.003))
        lines=[s for s in g.get_parts(coast) if s.geom_type=='LineString' and s.length>.02]
        if not lines:continue
        coasts.append(pid)
        if pid in existing:continue
        if pid in cached:
            sea,yard=port_bounds(cached[pid])
            if land.disjoint(sea) and region.buffer(.001).covers(yard):rows.append(cached[pid]);continue
        if len(coasts)%50==0:print('Surveyed coasts',len(coasts),flush=True)
        local_quay=small_quay(pid,region,lines,land)
        if local_quay is not None:rows.append(local_quay);continue
        line=max(lines,key=lambda s:s.length)
        town=region.representative_point()
        try:
            row=choose_site(pid,town,region,line,land,empty,empty,GeometryCollection(),[])
        except ValueError:
            # Narrow coast: preserve the same plan footprint by surveying in
            # enlarged local coordinates, then transforming the plan back.
            from shapely.affinity import scale
            origin=line.interpolate(.5,normalized=True)
            factor=max(2.,2./line.length)
            transform=lambda shape:scale(shape,xfact=factor,yfact=factor,origin=origin)
            local_land=land.intersection(region.envelope.buffer(10))
            try:row=choose_site(pid,transform(town),transform(region),transform(line),transform(local_land),empty,empty,GeometryCollection(),[])
            except ValueError:
                row=small_quay(pid,region,lines,land)
                if row is None:failed.append(pid);continue
                rows.append(row);continue
            def unpoint(v):return [origin.x+(v[0]-origin.x)/factor,origin.y+(v[1]-origin.y)/factor]
            row['point']=unpoint(row['point']);row['scale']/=factor
            for key in ['shoreline','connector']:row[key]=[unpoint(v) for v in row[key]]
        sea,yard=port_bounds(row)
        if not land.disjoint(sea) or not region.buffer(.001).covers(yard):
            row=small_quay(pid,region,lines,land)
            if row is None:failed.append(pid);continue
        rows.append(row)
    # These are quays, not a road-building pass. Keep access inside the
    # surveyed yard instead of drawing a new road to a district centroid.
    for row in rows:
        nx,ny=-math.sin(row['angle']),math.cos(row['angle'])
        row['connector']=[[row['point'][0]-nx*row['scale']*v,row['point'][1]-ny*row['scale']*v] for v in [1.4,.6]]
    # Authored regional ports also identify real shores beyond the old Japan
    # water polygons. Keep these coasts when restoring the pre-v264 water map.
    coasts=sorted(set(coasts)|{pid for pid in existing if pid in world['provinces']
        and not world['provinces'][pid].get('water') and not world['provinces'][pid].get('impassable')})
    out={'schema':1,'map_id':'japan_1400','province_setup_revision':world.get('province_setup_revision'),'harbors':rows,'coastal_provinces':coasts,'unplaced':failed}
    path=ROOT/'data/scenarios/japan_1400/coastal_ports.json'
    path.write_text(json.dumps(out,separators=(',',':'))+'\n',encoding='utf-8')
    print('Coasts',len(coasts),'existing',len(existing),'new',len(rows),'unplaced',len(failed),flush=True)
    if failed:print('Unplaced:',','.join(failed))
if __name__=='__main__':main()
