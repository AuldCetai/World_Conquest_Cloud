"""Fresh anchored cells after the shared-front pass; offline candidate only.

Documented large historical fronts remain masks. Unsupported HRE seat-cell
rectangles are replaced together, rather than retained as national constraints.
"""
import copy,hashlib,json,math,random,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.europe_rebuild_v195 import STAGE,WORK,MapDocument,geometry,U,Point,parts,land,blocked,dump,write_shapes,reconcile_profiles,restore_links,reconnect,naturalize,packed
from tools.regional_rebuild_v193 import curve_network
from tools.southern_prototype_v185 import remesh_cache,support_union
from shapely.geometry import MultiPoint
from shapely import voronoi_polygons
from shapely.strtree import STRtree

def anchored_cells(shapes,anchors):
 """One cell per existing location; bounded seed relaxation retains anchors."""
 names=sorted(shapes);mask=support_union(list(shapes.values()));result={n:[]for n in names};modes=[]
 for component in parts(mask):
  ids=[n for n in names if component.contains(anchors[n])]
  if not ids:
   # Original unanchored offshore parts keep their original province/tag.
   n=max(names,key=lambda n:shapes[n].intersection(component).area);result[n].append(component);continue
  if len(ids)==1:result[ids[0]].append(component);continue
  radius={n:min(anchors[n].distance(anchors[q])for q in ids if q!=n)*.20 for n in ids};seeds={}
  for n in ids:
   rng=random.Random(hashlib.sha256(n.encode()).hexdigest());angle=rng.uniform(0,2*math.pi);r=radius[n]*.8
   p=Point(anchors[n].x+math.cos(angle)*r,anchors[n].y+math.sin(angle)*r);seeds[n]=p if component.contains(p)else anchors[n]
  local={}
  for iteration in range(3):
   cells=list(voronoi_polygons(MultiPoint(list(seeds.values())),extend_to=component.envelope.buffer(20)).geoms);tree=STRtree(cells);local={}
   for n,p in seeds.items():
    hits=[int(i)for i in tree.query(p)if cells[int(i)].covers(p)];assert len(hits)==1
    local[n]=cells[hits[0]].intersection(component);assert local[n].contains(anchors[n]),('Anchored cell lost its original location',n)
   if iteration==2:break
   for n,g in local.items():
    p=g.centroid;dx,dy=p.x-anchors[n].x,p.y-anchors[n].y;ratio=min(1.,radius[n]/max(1e-12,math.hypot(dx,dy)));q=Point(anchors[n].x+dx*ratio,anchors[n].y+dy*ratio);seeds[n]=q if component.contains(q)else anchors[n]
  # A clipped Voronoi cell can reach round a concavity into another arm.
  # Keep the anchored component, and allocate detached pieces to an actual
  # adjacent cell. No new province or sea/island bridge is created.
  for n in ids:
   for p in parts(local[n]):
    if p.contains(anchors[n]):continue
    choices=[q for q in ids if q!=n and local[q].boundary.intersection(p.boundary).length>1e-7]
    if not choices:raise ValueError(('Detached cell without a shared-edge neighbour',n,p.area))
    q=max(choices,key=lambda q:local[q].boundary.intersection(p.boundary).length);local[n]=local[n].difference(p);local[q]=local[q].union(p)
  for n,g in local.items():assert g.is_valid and g.contains(anchors[n]);result[n].append(g)
  modes.append(dict(cells=len(ids),area=component.area))
 final={n:U(v)for n,v in result.items()};assert all(not g.is_empty and g.contains(anchors[n])for n,g in final.items());assert U(list(final.values())).symmetric_difference(mask).area<1e-5
 return final,modes

def refine():
 report_path=STAGE/'report.json';complete=json.loads(report_path.read_text(encoding='utf-8'));rec=complete['maps'][0];assert not rec.get('fresh_cells'),'Preserve completed authoring result'
 baseline=json.loads((ROOT/'BASELINE_V194.json').read_text(encoding='utf-8'))
 for n in('maps/world_1400/wc_world_map.txt','maps/world_1400/province_polygons.json'):assert hashlib.sha256((ROOT/n).read_bytes()).hexdigest()==baseline['sha256'][n]
 original_doc=MapDocument(ROOT/'maps/world_1400/wc_world_map.txt');oldrows=copy.deepcopy(original_doc.rows);oldshapes={n:geometry(rs)for n,rs in original_doc.geometry['polygons'].items()if land(oldrows[n])}
 d=MapDocument(STAGE/'maps/world_1400/wc_world_map.txt')
 for n in d.catalogs:d.catalogs[n]=json.loads((STAGE/'data/scenarios'/n).read_text(encoding='utf-8'))
 source=copy.deepcopy(d.geometry);selected=rec['states'];known=set()
 for name in('historical_frontiers_1400.json','europe_frontiers_1400.json'):known.update(z['tag']for z in json.loads((ROOT/'data/scenarios'/name).read_text(encoding='utf-8'))['zones'])
 groups={};membership={}
 for n,region in selected.items():
  key='HRE seat jurisdictions'if region=='Germany and Central Europe'and d.rows[n][4]not in known else'Historical '+d.rows[n][4]
  membership[n]=key;groups.setdefault(key,[]).append(n)
 order=sorted(groups,key=lambda k:(0 if k=='HRE seat jurisdictions'else min(['Germany and Central Europe','Balkans','Rest of Europe'].index(selected[n])for n in groups[k]),k));steps=[];retiled=set()
 for key in order:
  ids=groups[key]
  if len(ids)<2:continue
  ss={n:geometry(d.geometry['polygons'][n])for n in ids};points={n:Point(*map(int,d.rows[n][2:4]))for n in ids};new,modes=anchored_cells(ss,points)
  # Only newly generated internal arcs bend. The group mask, physical coast,
  # documented political fronts, barriers and original locations stay fixed.
  for amplitude in(.35,.175,.0875):
   curved,curves=curve_network(new,1,maximum_strength=amplitude)
   if all(curved[n].contains(points[n])for n in ids):new=curved;break
  else:raise ValueError(('Smaller curves lost original anchors',key))
  write_shapes(d,new);retiled.update(ids);steps.append(dict(group=key,cells=len(ids),components=modes,curves=curves));print('Fresh cells',key,len(ids),flush=True)
 pre=WORK/'fresh/maps/world_1400';dump(pre/'province_polygons.json',d.geometry);(pre/'wc_world_map.txt').write_text(d.text(),encoding='utf-8');dump(WORK/'fresh/steps.json',steps)
 features=json.loads((ROOT/'data/scenarios/geographic_border_guides.json').read_text(encoding='utf-8'))['features'];features=[f for f in features if any(-27<x<60 and y>34 for x,y in f['coordinates'])]
 fits=naturalize(d,features,limit=500,excluded=set(d.rows)-retiled,pair_filter=lambda a,b:membership[a]==membership[b],pack=packed)
 ss={n:geometry(rs)for n,rs in d.geometry['polygons'].items()if land(d.rows[n])};changed={n for n in ss if original_doc.geometry['polygons'][n]!=d.geometry['polygons'][n]};weights=reconcile_profiles(d,oldrows,oldshapes,changed);mapped=restore_links(d,oldrows,oldshapes,weights)
 # Drop obsolete ordinary adjacency across re-tiled cells, retaining explicit
 # exploration/corridor links and reconnecting real new shared land edges.
 meta=json.loads((ROOT/'data/content/wc_connection_types.json').read_text(encoding='utf-8'));meta={mapped.get(k,k):v for k,v in meta.items()}
 for n in ss:
  for q in list(filter(None,d.rows[n][5].split(';'))):
   if q not in ss or n>=q or(n not in retiled and q not in retiled):continue
   key='|'.join(sorted((n,q)))
   if key in meta or any(json.loads(d.rows[x][12]).get('uninhabited')for x in(n,q)):continue
   if ss[n].boundary.intersection(ss[q].boundary).length<=.001:
    for a,b in((n,q),(q,n)):d.rows[a][5]=';'.join(v for v in d.rows[a][5].split(';')if v!=b)
 islands=reconnect(d,ss,oldrows,oldshapes,changed);meta.update(islands);d.validate()
 delta={n for n in selected if source['polygons'][n]!=d.geometry['polygons'][n]};print('Fresh fill',len(delta),flush=True)
 d.geometry['land_raster_cache']=remesh_cache(source,d.geometry,delta,{n:ss[n]for n in delta},diagnostics=WORK/'fresh_fill');d.geometry['land_raster_cache']['authoring_release']='v195'
 rec.update(all_changed_ids=sorted(changed),source_changed_ids=sorted(changed),changed_ids=sorted(changed),overlap_areas=weights,mapped_edges=mapped,restored_island_links=islands,fresh_cells=dict(retiled_provinces=len(retiled),groups=steps,hre_ids=groups.get('HRE seat jurisdictions',[]),geographic_fits=fits,policy='Documented large historical fronts fixed; unsupported German seat jurisdictions remeshed jointly; other multi-province owner regions remeshed internally. All original province anchors/IDs/counts/tag identities retained.'))
 out=STAGE/'maps/world_1400';dump(out/'province_polygons.json',d.geometry);(out/'wc_world_map.txt').write_text(d.text(),encoding='utf-8')
 for n,data in d.catalogs.items():dump(STAGE/'data/scenarios'/n,data)
 valid={'|'.join(sorted((n,q)))for n,r in d.rows.items()for q in filter(None,r[5].split(';'))}
 for m in('north_america','japan_1400'):
  other=MapDocument(ROOT/f'maps/{m}/wc_world_map.txt');valid.update('|'.join(sorted((n,q)))for n,r in other.rows.items()for q in filter(None,r[5].split(';')))
 dump(STAGE/'data/content/wc_connection_types.json',{k:v for k,v in meta.items()if k in valid})
 from tools import build_render_outlines
 prior=build_render_outlines.ROOT;build_render_outlines.ROOT=STAGE
 try:rec['borders']=build_render_outlines.build('world_1400')
 finally:build_render_outlines.ROOT=prior
 complete['plan']=json.loads((ROOT/'data/scenarios/europe_rebuild_195.json').read_text(encoding='utf-8'));dump(report_path,complete);print('FRESH CELL REBUILD COMPLETE',flush=True)

if __name__=='__main__':refine()
