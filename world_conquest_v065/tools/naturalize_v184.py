"""Southern L bends and T junctions; shared local patches, offline only."""
import copy,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.naturalize_v183 import southern,MAP
from tools.naturalize_v182 import geometry,reshape_junctions,reconcile_fills,dump,P,U,Point,LineString,parts,encode_compact
from tools.geographic_borders_v166 import project,parts_lines,linemerge
from tools.round_merged_corners_v158 import cut_patch
from core.map_editor_document import MapDocument
STAGE=ROOT/'validation_current/south_v184_candidate'

def guard():
 b=json.loads((ROOT/'BASELINE_V183.json').read_text(encoding='utf-8'))
 for f in('province_polygons.json','wc_world_map.txt'):
  rel=f'maps/{MAP}/{f}';assert hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()==b['sha256'][rel],rel

def author(d):
 allowed={n for n,r in d.rows.items()if southern(r)and not json.loads(r[12]).get('impassable')}
 fs=json.loads((ROOT/'data/scenarios/geographic_border_guides.json').read_text(encoding='utf-8'))['features']
 guides=[LineString([project(MAP,*p)for p in f['coordinates']])for f in fs if any(-80<x<-48 and -57<y<-32 for x,y in f['coordinates'])]
 # Preserve the freshly fitted v183 administrative edges as well as nearby guides.
 prior=json.loads((ROOT/'validation_current/naturalization_v183.json').read_text(encoding='utf-8'))
 fixed={frozenset(c['provinces'])for c in prior['changes']if c['reference_class']!='artistic'}
 def protect(p,names):
  if len({(d.rows[n][4],json.loads(d.rows[n][10])['tag'])for n in names})!=1:return 'Historical owner/controller front'
  if any(json.loads(d.rows[n][12]).get('uninhabited')for n in names):return 'Uninhabited/barrier retained'
  if any(frozenset((a,b))in fixed for a in names for b in names if a!=b):return 'v183 administrative fit retained'
  if any(g.distance(p)<1.5 for g in guides):return 'Mapped geographic/administrative guide retained'
  return None
 junction=reshape_junctions(d,eligible=allowed,protect=protect,junction_options=dict(max_gap_min=130,min_gap=45,second_gap_max=145),balanced_shift=True)
 ss={n:geometry(d.geometry['polygons'][n])for n in allowed};changes=[];used=[Point(c['point']).buffer(c['radius'])for c in junction['changes']]
 for n in sorted(allowed):
  for q in filter(None,d.rows[n][5].split(';')):
   if q<=n or q not in allowed or frozenset((n,q))in fixed:continue
   shared=ss[n].boundary.intersection(ss[q].boundary);lines=parts_lines(shared)
   if not lines:continue
   lines=parts_lines(linemerge(lines))if len(lines)>1 else lines
   for line in lines:
    coords=list(line.simplify(.6,preserve_topology=True).coords)
    for a,b,c in zip(coords,coords[1:],coords[2:]):
     p=Point(b)
     if protect(p,[n,q]):continue
     patch=cut_patch(a,b,c,4.5)
     if patch is None or any(patch.intersects(old)for old in used):continue
     # Keep the wedge strictly within the two cells; third-neighbour joints fixed.
     combined=ss[n].union(ss[q])
     if patch.difference(combined).area>1e-8:continue
     donor,target=(n,q)if ss[n].intersection(patch).area>ss[q].intersection(patch).area else(q,n)
     cut=ss[donor].intersection(patch).difference(ss[target]);new={donor:ss[donor].difference(cut),target:ss[target].union(cut)}
     if cut.area<1e-4:continue
     if any(not g.is_valid or len(parts(g))>len(parts(ss[k]))or not g.covers(Point(*map(float,d.rows[k][2:4])))for k,g in new.items()):continue
     if combined.symmetric_difference(U(list(new.values()))).area>1e-7:continue
     # The patch must not reassign any exterior boundary of the pair.
     if any(ss[k].boundary.intersection(combined.boundary).difference(g.boundary.buffer(1e-7)).length>1e-6 for k,g in new.items()):continue
     ss.update(new);used.append(patch.buffer(.01))
     changes.append(dict(point=list(b),radius=5.,provinces=[n,q],kind='L bend',coverage_error=0.,transferred_area=cut.area))
 for n in {n for c in changes for n in c['provinces']}:d.geometry['polygons'][n]=encode_compact(ss[n])
 return dict(map=MAP,scope_provinces=sorted(allowed),junctions=junction,changes=[dict(c,kind='T junction')for c in junction['changes']]+changes,L_bends=len(changes),T_junctions=len(junction['changes']))

def stage():
 guard();d=MapDocument(ROOT/f'maps/{MAP}/wc_world_map.txt');source=copy.deepcopy(d.geometry)
 report=author(d);assert report['changes'],'No safe edits';print('Accepted',report['L_bends'],'L bends and',report['T_junctions'],'T junctions',flush=True)
 # Corner wedges are inside these disks; all authoritative transfers remain local.
 report['fills']=reconcile_fills(d.geometry,source,report['changes']);d.validate()
 out=STAGE/f'maps/{MAP}';dump(out/'province_polygons.json',d.geometry);(out/'wc_world_map.txt').write_bytes(d.path.read_bytes())
 from tools import build_render_outlines
 old=build_render_outlines.ROOT;build_render_outlines.ROOT=STAGE
 try:report['borders']=build_render_outlines.build(MAP)
 finally:build_render_outlines.ROOT=old
 dump(STAGE/'report.json',report);print('Staged',len(report['changes']),'patches',flush=True)

def install():
 guard();(ROOT/f'maps/{MAP}/province_polygons.json').write_bytes((STAGE/f'maps/{MAP}/province_polygons.json').read_bytes());dump(ROOT/'validation_current/naturalization_v184.json',json.loads((STAGE/'report.json').read_text(encoding='utf-8')))

if __name__=='__main__':install()if'--install'in sys.argv else stage()
