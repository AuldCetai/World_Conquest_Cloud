"""Offline national-front reconstruction. No internal province allocation."""
import hashlib,json,math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from shapely.geometry import LineString,Point
from shapely.ops import linemerge
from tools.geographic_borders_v166 import parts_lines
from tools.national_fronts import replace_front
from tools.us_states_v186 import geometry,encode_compact,parts
from tools.southward_v216 import dump
from core.map_editor_document import MapDocument

def stage_for(m):return ROOT/f'validation_current/national_v220_{m}_candidate'

def curve(line,amplitude,phase):
    # Remove inherited staircase corners before adding bounded irregularity.
    base=line.simplify(amplitude*.65,preserve_topology=True)
    points=list(base.coords)
    for _ in range(3):
        smooth=[points[0]]
        for a,b in zip(points,points[1:]):
            smooth.extend(((a[0]*.75+b[0]*.25,a[1]*.75+b[1]*.25),
                           (a[0]*.25+b[0]*.75,a[1]*.25+b[1]*.75)))
        points=smooth+[points[-1]]
    base=LineString(points);out=[]
    for i in range(33):
        t=i/32;s=base.interpolate(t,normalized=True)
        a=base.interpolate(max(0,t-.002),normalized=True);b=base.interpolate(min(1,t+.002),normalized=True)
        dx,dy=b.x-a.x,b.y-a.y;n=max(math.hypot(dx,dy),1e-9)
        offset=amplitude*math.sin(math.pi*t)**2*(.7*math.sin(2*math.pi*t+phase)+.2*math.sin(7*math.pi*t-phase))
        out.append((s.x-dy/n*offset,s.y+dx/n*offset))
    out[0],out[-1]=line.coords[0],line.coords[-1]
    return LineString(out)

def rebuild(d, selected=None, precision=None, exclude_pairs=(), pair_filter=None):
    eligible={p for p,r in d.rows.items() if r[1] not in ('Sea Zone','Ocean') and not json.loads(r[12]).get('impassable')}
    if selected is not None:
        selected=set(selected)
        eligible&=selected|{q for p in selected for q in filter(None,d.rows[p][5].split(';'))}
    shapes={p:geometry(d.geometry['polygons'][p]) for p in eligible};edits=[];skips={}
    def skip(k):skips[k]=skips.get(k,0)+1
    exclude_pairs={tuple(sorted(pair)) for pair in exclude_pairs}
    for index,p in enumerate(sorted(eligible)):
        for q in sorted(filter(None,d.rows[p][5].split(';'))):
            if q<=p or q not in eligible:continue
            if not (pair_filter(p,q) if pair_filter else d.rows[p][4]!=d.rows[q][4]):continue
            if selected is not None and not ({p,q}&set(selected)):continue
            if (p,q) in exclude_pairs:continue
            # Release-specific failed fill recovery: retain the source coast.
            if d.map_id=='japan_1400' and {p,q}=={'JPN-000203','JPN-000484'}:
                skip('source_retained_after_fill_recovery_failure');continue
            source_pair=(shapes[p],shapes[q]);a,b=source_pair
            if precision is not None:
                from shapely import set_precision
                a,b=(set_precision(g,precision) for g in source_pair)
            lines=parts_lines(a.boundary.intersection(b.boundary))
            if len(lines)>1:lines=parts_lines(linemerge(lines))
            lines=[l for l in lines if l.length>=3 and not l.is_ring]
            if not lines:skip('short_or_inexact_contact');continue
            accepted=False
            for line in sorted(lines,key=lambda l:-l.length):
                # Scale with local province size, rather than a universal tiny offset.
                width=min(math.sqrt(a.area),math.sqrt(b.area))
                maximum=min(line.length*.16,width*.23)
                phase=int(hashlib.sha256((p+q).encode()).hexdigest()[:8],16)/2**32*math.tau
                for fraction in (1.,.65,.35):
                    amplitude=maximum*fraction;guide=curve(line,amplitude,phase)
                    outcome=replace_front(a,b,line,guide,[Point(*map(float,d.rows[n][2:4])) for n in (p,q)],maximum*2)
                    if outcome is None:continue
                    pair,area=outcome
                    if any(len(parts(n))>len(parts(o)) or n.area<o.area*.75 for o,n in zip(source_pair,pair)):continue
                    # The outside of the pair includes every internal border.
                    if any(o.boundary.difference(line.buffer(1e-7)).difference(n.boundary.buffer(1e-7)).length>1e-6 for o,n in zip(source_pair,pair)):continue
                    encoded=[encode_compact(g) for g in pair]
                    if any(geometry(r).symmetric_difference(g).area>1e-8 for r,g in zip(encoded,pair)):continue
                    for n,g,r in zip((p,q),pair,encoded):shapes[n]=g;d.geometry['polygons'][n]=r
                    edits.append(dict(provinces=[p,q],transferred_area=area,maximum_shift=maximum*2,amplitude=amplitude,old_length=line.length,new_length=guide.length,hausdorff=line.hausdorff_distance(guide),method='reconstruct national shared chain; internal borders fixed'))
                    accepted=True;break
                if accepted:break
            if not accepted:skip('topology_anchor_or_internal_border_guard')
        if index%150==0:print(d.map_id,index,'/',len(eligible),'national fronts',len(edits),flush=True)
    return dict(geographic_fits=[],cartographic_fits=edits,skipped=skips,changed_ids=sorted({p for e in edits for p in e['provinces']}))

def main():
    m=sys.argv[sys.argv.index('--map')+1] if '--map' in sys.argv else 'world_1400';stage=stage_for(m)
    if '--bake' in sys.argv:
        from tools.regional_mesh_bake import bake
        bake(ROOT,stage,'v220',map_id=m);return
    source=ROOT/f'maps/{m}/province_polygons.json'
    baseline=json.loads((ROOT/'BASELINE_V219.json').read_text(encoding='utf-8'))
    assert hashlib.sha256(source.read_bytes()).hexdigest()==baseline['sha256'][f'maps/{m}/province_polygons.json']
    d=MapDocument(ROOT/f'maps/{m}/wc_world_map.txt');fronts=rebuild(d);ids=fronts['changed_ids'];assert ids
    report=dict(release='v220',map=m,source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),changed_ids=ids,new_ids=[],removed_ids=[],front_neighbours=[],allocation_states={p:p for p in ids},states={p:('West' if float(d.rows[p][2])<d.width/2 else 'East') for p in ids},national_fronts=fronts,geographic_province_fits=[],islets_preserved_whole=[],policy='Only different-owner land shared boundaries; all rows and internal borders unchanged.')
    dump(stage/f'maps/{m}/province_polygons.json',d.geometry)
    (stage/f'maps/{m}/wc_world_map.txt').write_bytes((ROOT/f'maps/{m}/wc_world_map.txt').read_bytes())
    dump(stage/'report.json',report);print(m,'staged',len(fronts['cartographic_fits']),'fronts',len(ids),'provinces',fronts['skipped'],flush=True)
if __name__=='__main__':main()
