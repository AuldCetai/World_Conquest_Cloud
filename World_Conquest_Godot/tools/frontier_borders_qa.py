"""Read-only topology and shoreline audit of all campaign frontier districts.

Run python tools/frontier_borders_qa.py [--output qa/frontier_borders].
Requires NumPy and Shapely 2.1. All lengths are in campaign map units.
Corner rows include every vertex of every ring. Acute-angle findings are
review suggestions. Self-crossings, broken paired edges, large gaps and
overlaps, invalid meshes and inconsistent render records fail the check.
"""
import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
import math
from pathlib import Path
import zlib

import numpy as np
import shapely as g

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT/'data'
FRONT = DATA/'regions/frontier'
START = DATA/'scenarios/japan_1400'
SEA = 'JPN-000695'
SHARP = 20.
SEVERE = 8.
ARM = 1.
SLIVER = .25
SEAM_WIDTH = .002


def read(path):
    return json.loads(path.read_bytes())


def surveyed(key):
    return g.from_wkb(zlib.decompress((FRONT/(key+'.wkbz')).read_bytes()))


def edge(a,b):
    return (a,b) if a<b else (b,a)


def cells_for(module, ids):
    return np.array([g.MultiPolygon([g.Polygon(r) for r in module['polygons'][k] if len(r)>2])
                     for k in ids])


def ledger(module):
    edges = defaultdict(list)
    rings = []
    for pid, pieces in sorted(module['polygons'].items()):
        for i,coords in enumerate(pieces):
            r = list(map(tuple,coords))
            # Rings can be wound either way. Compare half-edges with land on the same side.
            reverse = g.LinearRing(r).is_ccw
            keys = []
            for a,b in zip(r,r[1:]+r[:1]):
                key = edge(a,b)
                edges[key].append((pid,(a<b)!=reverse))
                keys.append(key)
            rings.append((pid,i,r,keys))
    return edges,rings


def topology(module,edges,provinces,issues):
    expected = Counter()
    adj = defaultdict(float)
    lengths = []
    for (a,b),records in edges.items():
        labels = sorted(k for k,_ in records)
        distance = math.dist(a,b)
        lengths.append(distance)
        if a==b or len(records)>2 or len(set(labels))!=len(records):
            issues.append(['nonmanifold_edge',a,b,labels])
        if len(records)==2:
            if records[0][1] == records[1][1]:
                issues.append(['same_direction',a,b,labels])
            adj[tuple(labels)] += distance
        if len(records)==1:
            labels = sorted(labels+[SEA])
        expected[(a,b,tuple(labels))] += 1
    actual = Counter((*edge((x,y),(u,v)),tuple(sorted((p,q))))
                     for x,y,u,v,p,q in module['render_edges'])
    for item in (expected-actual):
        issues.append(['missing_render_edge',item])
    for item in (actual-expected):
        issues.append(['extra_render_edge',item])
    for (u,v),length in adj.items():
        if length>.4 and (u not in provinces[v]['neighbors'] or v not in provinces[u]['neighbors']):
            issues.append(['missing_land_neighbor',u,v,length])
    return dict(render_edges=len(module['render_edges']),paired_segments=sum(len(q)==2 for q in edges.values()),
                external_segments=sum(len(q)==1 for q in edges.values()),shared_pairs=len(adj),
                shortest_edge=min(lengths),very_short_edges=sum(x<.01 for x in lengths))


def corners(edges,rings,provinces,folder,region=None):
    rows = []
    angles = defaultdict(list)
    fragments = []
    fields = ['id','chart','ring','index','x','y','kind','turn','degrees','shorter_arm','severity']
    counts = defaultdict(Counter)
    path = folder/'corners.csv'
    with path.open('w',encoding='utf8',newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(fields)
        for pid,i,r,keys in rings:
            province = provinces[pid]
            key = region or province['frontier_chart']
            shape = g.Polygon(r)
            home = g.Point(province['x'],province['y'])
            away = shape.distance(home)
            if shape.area<SLIVER or away>80:
                fragments.append(dict(id=pid,chart=key,ring=i,area=round(shape.area,6),
                    seat_distance=round(away,4),bounds=shape.bounds))
            orientation = -1 if shape.exterior.is_ccw else 1
            counts[key]['rings'] += 1
            for j,pt in enumerate(r):
                a,b = r[j-1],r[(j+1)%len(r)]
                ax,ay = a[0]-pt[0],a[1]-pt[1]
                bx,by = b[0]-pt[0],b[1]-pt[1]
                cross = ax*by-ay*bx
                degrees = math.degrees(math.atan2(abs(cross),ax*bx+ay*by))
                arm = min(math.hypot(ax,ay),math.hypot(bx,by))
                paired = sum(len(edges[k])>1 for k in [keys[j-1],keys[j]])
                kind = ['outline','junction','interior'][paired]
                turn = 'inlet' if orientation*cross<0 else 'tip'
                # Cancelling triangle fan diagonals can leave sub-pixel
                # numerical cracks on old Japan. Keep them in the ledger
                # but distinguish them from actual coastal tips.
                slit = region=='japan' and 2*arm*math.sin(math.radians(degrees)*.5)<.001
                severity = ('ordinary' if degrees>=SHARP else 'mesh_trace' if slit else
                            'tiny' if arm<ARM else 'severe' if degrees<SEVERE else 'sharp')
                row = [pid,key,i,j,*pt,kind,turn,round(degrees,5),round(arm,5),severity]
                writer.writerow(row)
                counts[key]['corners'] += 1
                counts[key][severity] += 1
                angles[kind].append(degrees)
                if degrees < SHARP:
                    item = dict(zip(fields,row))
                    item['priority'] = round(arm / max(.05,degrees),5)
                    item['before'] = a
                    item['after'] = b
                    rows.append(item)
    # Shore mask distance is a hint, as the coastline raster deliberately
    # closes very narrow inlets and omits the uncharted land boundary.
    if rows and region is None:
        shore = g.STRtree(g.get_parts(surveyed('shore')))
        pts = g.points([[r['x'],r['y']] for r in rows])
        distances = g.distance(pts,shore.geometries[shore.nearest(pts)])
        for row,d in zip(rows,distances):
            row['shore_mask_distance'] = round(float(d),5)
    rows.sort(key=lambda r:(r['severity'] in ('tiny','mesh_trace'),-r['priority']))
    fragments.sort(key=lambda r:-r['seat_distance'])
    return dict(counts=dict(counts),minimum_degrees={k:round(min(v),4) for k,v in angles.items()},
                review=rows,fragments=fragments)


def fills(module,ids,cells,provinces,issues):
    # Compare every rendered triangle against the province's pick polygon.
    totals = np.array([len(module['triangles'][pid])//3 for pid in ids])
    raw = np.concatenate([module['triangles'][pid] for pid in ids]).reshape(-1,3,2)
    triangles = g.polygons(raw)
    area = np.add.reduceat(g.area(triangles),np.cumsum(totals)-totals)
    delta = abs(area-g.area(cells))
    outside = ~g.covers(np.repeat(cells,totals),g.centroid(triangles))
    invalid = ~g.is_valid(triangles)
    for i in np.flatnonzero(outside | invalid):
        issues.append(['bad_triangle',ids[np.searchsorted(np.cumsum(totals),i,side='right')],raw[i].tolist()])
    for i in np.flatnonzero(delta>.01):
        issues.append(['fill_area_mismatch',ids[i],float(delta[i])])
    towns = g.points([[provinces[k]['x'],provinces[k]['y']] for k in ids])
    for i in np.flatnonzero(~g.covers(cells,towns)):
        issues.append(['seat_outside',ids[i]])
    return dict(triangles=len(raw),max_area_error=float(delta.max()),
                invalid=int(invalid.sum()),outside=int(outside.sum()))

def defects(shape):
    parts = [p for p in g.get_parts(shape) if p.area>1e-10]
    return dict(area=round(shape.area,8),count=len(parts),
                biggest=round(max((q.area for q in parts),default=0.),8),
                broad=[dict(bounds=q.bounds,area=round(q.area,7)) for q in parts
                       if not q.buffer(-SEAM_WIDTH).is_empty])


def shoreline_limits(key, reference, whole, issues):
    # The reference .wkbz predates fillets. A removed or filled area must be
    # local to an actual bend of the surveyed coast. The mesh checks and
    # shared-edge checks remain exact everywhere, including these patches.
    tips = []
    for shape in g.get_parts(reference):
        for ring in [shape.exterior,*shape.interiors]:
            p = g.get_coordinates(ring)[:-1]
            a,b = np.roll(p,1,axis=0)-p,np.roll(p,-1,axis=0)-p
            angles = np.degrees(np.arctan2(np.abs(a[:,0]*b[:,1]-a[:,1]*b[:,0]),(a*b).sum(1)))
            tips.extend(p[angles<143.1].tolist())
    tree = g.STRtree(g.points(tips)) if tips else None
    changed = reference.symmetric_difference(whole)
    ratio = changed.area / reference.area
    # Bound total coastal edits, including the wider smoothing pass on
    # jagged island inlets. At most one part in 2000 may change footprint.
    limit={'north':.00005, 'vietnam':.00015, 'philippines':.0005, 'taiwan':.0002}
    if ratio>limit[key]:
        issues.append(['survey_area_change',key,ratio])
    accepted = 0
    for part in g.get_parts(changed):
        if part.area<1.e-10:
            continue
        for patch in g.get_parts(part.buffer(-SEAM_WIDTH)):
            if patch.is_empty:
                continue
            if (key=='north' and 18.5<patch.area<19.1
                    and g.box(-1843,1071,-1817,1107).covers(patch)):
                # Four-point residual in Bohai Bay, removed deliberately.
                continue
            near = [] if tree is None else tree.query(patch,predicate='dwithin',distance=.35)
            if not any(g.dwithin(patch,tree.geometries[t],.35) and
                       g.covered_by(patch,tree.geometries[t].buffer(7.85)) for t in near):
                issues.append(['unexplained_survey_change',key,patch.bounds,patch.area])
            else:
                accepted += 1
    return dict(relative_area=ratio,coastal_fillets=accepted)


def coverage(ids,cells,provinces,issues):
    for i in np.flatnonzero(~g.is_valid(cells)):
        issues.append(['invalid_polygon',ids[i],g.is_valid_reason(cells[i])])
    invalid = g.coverage_invalid_edges(cells)
    for i in np.flatnonzero(~g.is_empty(invalid)):
        issues.append(['bad_shared_border',ids[i],g.to_wkt(invalid[i])])
    counts = {}
    groups = sorted({provinces[k]['frontier_chart'] for k in ids})
    for key in groups:
        selected = cells[[provinces[pid]['frontier_chart']==key for pid in ids]]
        ref = surveyed(key)
        whole = g.coverage_union_all(selected)
        gaps = defects(ref.difference(whole))
        extra = defects(whole.difference(ref))
        counts[key] = dict(districts=len(selected),islands=len(g.get_parts(whole)),
                           gap=gaps,excess=extra)
        counts[key].update(shoreline_limits(key,ref,whole,issues))
    return counts


def legacy(ids,cells,provinces,issues,folder):
    charts = {}
    new = g.coverage_union_all(cells)
    for key in ['ming','korea','ryukyu','japan']:
        path = START/'polygons.json' if key=='japan' else DATA/'regions'/key/'geometry.json'
        old = read(path)
        keys = [k for k in old['polygons'] if not provinces[k]['water']]
        previous = cells_for(old,keys)
        if key=='japan':
            # Some old districts store a triangle fan around lake holes.
            # Dissolve it first so internal diagonals are never counted as tips.
            previous = np.array([g.union_all(g.get_parts(shape)) for shape in previous])
            old['polygons'] = {pid:[list(ring.coords)[:-1] for part in g.get_parts(cell)
                                    for ring in [part.exterior,*part.interiors]]
                               for pid,cell in zip(keys,previous)}
        invalid = [keys[i] for i in np.flatnonzero(~g.is_valid(previous))]
        if invalid:
            previous = g.make_valid(previous)
        clean = bool(g.coverage_is_valid(previous))
        land = g.coverage_union_all(previous) if clean else g.union_all(previous)
        seam = charts[key] = dict(districts=len(previous),distance=round(land.distance(new),6),
                                  coverage_valid=clean,invalid_shapes=invalid)
        if folder:
            target = folder/key
            target.mkdir(exist_ok=True)
            edges,rings = ledger(dict(polygons={k:old['polygons'][k] for k in keys}))
            findings = corners(edges,rings,provinces,target,region=key)
            seam['angles'] = findings['counts'][key]
            seam['minimum_degrees'] = findings['minimum_degrees']
            print(key,'reference',dict(seam['angles']),'invalid shapes',len(invalid))
            (target/'geometry.json').write_text(json.dumps(findings,indent=2)+'\n',encoding='utf8')
            del edges,rings
        if land.disjoint(new):
            continue
        overlap = defects(new.intersection(land))
        a,b = g.STRtree(previous).query(cells,predicate='intersects')
        areas = g.area(g.intersection(cells[a],previous[b]))
        samples = []
        for i in np.argsort(areas)[::-1][:12]:
            if areas[i]<=1e-10: break
            samples.append(dict(frontier=ids[a[i]],other=keys[b[i]],area=round(float(areas[i]),9)))
        seam.update(overlap=overlap,examples=samples,
                    exact_shared_length=round(new.boundary.intersection(land.boundary).length,5),
                    nearby_length=round(new.boundary.intersection(land.boundary.buffer(SEAM_WIDTH)).length,5))
        if overlap['broad']:
            issues.append(['legacy_overlap',key])
    return charts


def run(folder,all_charts=True):
    folder.mkdir(exist_ok=True,parents=True)
    raw = (FRONT/'geometry.json').read_bytes()
    module = json.loads(raw)
    world = read(START/'campaign_frontier.json')
    provinces = world['provinces']
    ids = sorted(module['polygons'])
    issues = []
    digest = sha256(raw).hexdigest()
    if not any(r['id']=='frontier' and r['sha256']==digest for r in world['region_modules']):
        issues.append(['campaign_hash',digest])
    edges,rings = ledger(module)
    cells = cells_for(module,ids)
    result = dict(sha256=digest,districts=len(ids),
        thresholds=dict(sharp_deg=SHARP,severe_deg=SEVERE,shorter_arm=ARM,
                        small_piece_area=SLIVER,seam_erosion_radius=SEAM_WIDTH),
        edges=topology(module,edges,provinces,issues),
        surfaces=fills(module,ids,cells,provinces,issues),
        coverage=coverage(ids,cells,provinces,issues),
        legacy=legacy(ids,cells,provinces,issues,folder if all_charts else None),
        angles=corners(edges,rings,provinces,folder),
        issues=issues)
    if any(v<SHARP for v in result['angles']['minimum_degrees'].values()):
        issues.append(['acute_corner',result['angles']['minimum_degrees']])
    (folder/'geometry.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(len(ids),'districts',result['edges'])
    print('Triangles',result['surfaces'])
    for k,row in result['angles']['counts'].items():
        print(k,dict(row))
    print('Corner minima',result['angles']['minimum_degrees'])
    print('First five angular review points',
          [(r['id'],r['ring'],r['index'],r['degrees']) for r in result['angles']['review'][:5]])
    print('Topology errors',len(issues),issues[:6])
    if issues:
        raise SystemExit(1)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'qa/frontier_borders')
    parser.add_argument('--skip-old-corners',action='store_true',help='Only check older charts along the frontier seam')
    args = parser.parse_args()
    run(args.output,not args.skip_old_corners)

