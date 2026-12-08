"""Offline shared-network rebuild. Candidate export only; never runtime work.

Move artificial junctions as shared vertices, round inherited elbows, retain
physical coasts/barriers and accepted GIS edges, and polygonize exactly once.
IDs, owners and anchors survive. No recursive splitting or per-polygon noise.
"""
import copy,hashlib,json,math,random,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.regional_rebuild_v194 import MapDocument,geometry,U,Point,land,blocked,route,dump,packed,write_shapes,restore_links,reconnect,reconcile_profiles,resolve_overlaps
from tools.southern_prototype_v185 import remesh_cache
from tools.geographic_borders_v166 import naturalize,parts_lines
from tools.australia_testing import parts
from shapely.geometry import LineString,box
from shapely.ops import linemerge,polygonize
from shapely.strtree import STRtree
from shapely import set_precision,union_all,prepare
STAGE=ROOT/'validation_current/europe_v195_candidate'
WORK=ROOT/'validation_current/europe_v195_working_candidate'
PLAN=json.loads((ROOT/'data/scenarios/europe_rebuild_195.json').read_text(encoding='utf-8'))

def chains(shapes):
 g=linemerge(U([g.boundary for g in shapes.values()]))
 return parts_lines(g)

def round_chain(coords,rounds=2):
 """Corner cutting retains exact endpoints; each edge is authored only once."""
 for _ in range(rounds):
  out=[coords[0]]
  for a,b in zip(coords,coords[1:]):
   out.extend((tuple(.75*x+.25*y for x,y in zip(a,b)),tuple(.25*x+.75*y for x,y in zip(a,b))))
  out.append(coords[-1]);coords=out
 return coords

def rebuild_network(shapes,anchors,fixed=None,maximum_shift=1.4,curve=.35,_local_retries=0):
 # Establish one planar graph BEFORE deforming it. Old independently packed
 # triangles can otherwise make duplicate near-parallel seams that separate
 # when rounded independently, even though their display pixels coincide.
 shapes={n:set_precision(shapes[n],1e-9)for n in sorted(shapes)}
 if fixed is not None:fixed=set_precision(fixed,1e-9)
 names=sorted(shapes);source=[shapes[n]for n in names];mask=U(source);edge=mask.boundary;lines=chains(shapes);tree=STRtree(source);line_tree=STRtree(lines)
 fixed=edge if fixed is None else U([fixed,edge]);fixed_chunks=[]
 for line in parts_lines(fixed):
  coords=list(line.coords)
  fixed_chunks.extend(LineString(coords[i:i+33])for i in range(0,len(coords)-1,32))
 fixed_tree=STRtree(fixed_chunks)
 def fixed_distance(p):return fixed_chunks[int(fixed_tree.nearest(p))].distance(p)
 prepare(mask)
 # GEOS union nodes the graph; identical endpoint tuples are shared identities.
 adjacency={};locked=set();active=[]
 for i,line in enumerate(lines):
  cs=list(line.coords);a,b=cs[0],cs[-1]
  nearby=[fixed_chunks[int(k)]for k in fixed_tree.query(line.buffer(1e-7))]
  band=U(nearby).buffer(1e-7)if nearby else None
  frozen=band is not None and(line.difference(band).length<1e-6 or line.intersection(band).length>1e-4)
  active.append(not frozen)
  for p,q in((a,b),(b,a)):
   adjacency.setdefault(p,[]).append((i,q))
   if frozen or fixed_distance(Point(p))<1e-6:locked.add(p)
 limits={}
 anchor_points=list(anchors.values());atree=STRtree(anchor_points)
 for p,links in adjacency.items():
  if p in locked:limits[p]=0;continue
  q=Point(p);near=anchor_points[int(atree.nearest(q))].distance(q)
  length=min(lines[i].length for i,_ in links)
  incident={i for i,_ in links};others=[int(k)for k in line_tree.query(q.buffer(maximum_shift*4))if int(k)not in incident]
  clearance=min([maximum_shift*10]+[lines[k].distance(q)for k in others])
  limits[p]=min(maximum_shift,length*.18,fixed_distance(q)*.22,near*.24,clearance*.18)
 for gain in(1.,.5,.25,.125):
  position={p:p for p in adjacency}
  for _ in range(6):
   updated={}
   for p,links in adjacency.items():
    if not limits[p]:updated[p]=p;continue
    current=position[p];force=[0.,0.]
    for i,q in links:
     line=lines[i];cs=list(line.coords);reverse=cs[-1]==p
     sample=line.interpolate(min(line.length*.35,3.),normalized=False)if not reverse else line.interpolate(max(0,line.length-min(line.length*.35,3.)))
     # Local tangent force balances a T into a softer three-way junction.
     dx,dy=sample.x-current[0],sample.y-current[1];norm=max(1e-12,math.hypot(dx,dy));force[0]+=dx/norm;force[1]+=dy/norm
    proposed=(current[0]+force[0]*limits[p]*.35*gain,current[1]+force[1]*limits[p]*.35*gain)
    dx,dy=proposed[0]-p[0],proposed[1]-p[1];norm=max(1e-12,math.hypot(dx,dy));ratio=min(1.,limits[p]*gain/norm)
    updated[p]=(p[0]+dx*ratio,p[1]+dy*ratio)
   position=updated
  network=[]
  for i,line in enumerate(lines):
   if not active[i]:network.append(line);continue
   cs=list(line.coords);a,b=cs[0],cs[-1];new=[];length=line.length
   for p in cs:
    t=line.project(Point(p))/max(length,1e-12)
    new.append((p[0]+(position[a][0]-a[0])*(1-t)+(position[b][0]-b[0])*t,p[1]+(position[a][1]-a[1])*(1-t)+(position[b][1]-b[1])*t))
   raw=LineString(new);rounded=LineString(round_chain(new));rng=random.Random(hashlib.sha256(line.wkb).hexdigest());sign=rng.choice((-1,1));points=[]
   steps=max(3,math.ceil(rounded.length/.6))
   ts=sorted({j/steps for j in range(steps+1)}|{raw.project(Point(q))/max(raw.length,1e-12)for q in new})
   for t in ts:
    base=raw.interpolate(t,normalized=True);p=rounded.interpolate(t,normalized=True);original_point=line.interpolate(t,normalized=True)
    if t in(0.,1.):points.append(position[a]if t==0 else position[b]);continue
    tangent0=rounded.interpolate(max(0,t-.001),normalized=True);tangent1=rounded.interpolate(min(1,t+.001),normalized=True);dx,dy=tangent1.x-tangent0.x,tangent1.y-tangent0.y;norm=max(math.hypot(dx,dy),1e-12)
    neighbours=[int(k)for k in line_tree.query(original_point.buffer(maximum_shift*4))if int(k)!=i]
    clearance=min([fixed_distance(original_point)]+[lines[k].distance(original_point)for k in neighbours])
    budget=min(maximum_shift*gain,clearance*.18)
    sx,sy=(p.x-base.x)*gain,(p.y-base.y)*gain;mag=max(1e-12,math.hypot(sx,sy));ratio=min(1.,budget/mag)
    amp=min(curve*gain,length*.025,budget*.4)*math.sin(math.pi*t)**2*sign
    points.append((base.x+sx*ratio-dy/norm*amp,base.y+sy*ratio+dx/norm*amp))
   candidate=LineString(points)
   # Limit every unreferenced change, including rounding old right angles.
   if candidate.hausdorff_distance(line)>maximum_shift*gain*1.8:
    candidate=LineString([position[a],*new[1:-1],position[b]])
   network.append(candidate)
  # Repeated historical overlays carry endpoint differences below a nanounit.
  # Node at explicit authoring precision before polygonizing; otherwise these
  # microscopic open seams can join two valid faces after moving a junction.
  allocated={n:[]for n in names};faces=list(polygonize(union_all([*network,edge],grid_size=1e-9)))
  for face in faces:
   if not mask.covers(face.representative_point()):continue
   hits=[names[int(i)]for i in tree.query(face)if face.contains(anchors[names[int(i)]])]
   if len(hits)>1:
    # A difficult narrow old boundary must not force every European border
    # back to an almost invisible deformation. Protect that local cell pair
    # and retry the remaining shared graph at full strength.
    if gain==1. and _local_retries<8:
     extra=U([fixed,*[shapes[n].boundary for n in hits]])
     result,rec=rebuild_network(shapes,anchors,fixed=extra,maximum_shift=maximum_shift,curve=curve,_local_retries=_local_retries+1)
     rec.setdefault('protected_unsafe_cells',[]).extend(hits);return result,rec
    if gain==1.:
     dump(WORK/'rejected_network.json',dict(lines=[list(g.coords)for g in network],source_lines=[list(g.coords)for g in lines],positions=[[p,q]for p,q in position.items()]))
    print('reject merged anchors',gain,hits,flush=True);break
   if not hits:
    candidates=[int(i)for i in tree.query(face)];hits=[names[max(candidates,key=lambda i:source[i].intersection(face).area)]]if candidates else[]
   if hits:allocated[hits[0]].append(face)
  else:
   if any(not v for v in allocated.values()):
    print('reject missing faces',gain,[n for n,v in allocated.items()if not v],flush=True);continue
   result={n:U(v)for n,v in allocated.items()}
   fragment_repairs=[]
   # Polygonized microfaces without anchors use overlap for their first owner.
   # At an old near-coincident seam that can create a detached sliver. Give
   # only those new, small fragments to a neighbour sharing an actual edge;
   # never transfer pre-existing offshore components or an anchored component.
   for n in names:
    oldparts=parts(shapes[n]);current=parts(result[n])
    if len(current)<=len(oldparts):continue
    for piece in sorted(current,key=lambda g:g.area):
     if len(parts(result[n]))<=len(oldparts):break
     if piece.contains(anchors[n])or piece.area>min(.5,shapes[n].area*.03):continue
     if any(p.covers(piece.representative_point())and p.area<=piece.area*1.05 for p in oldparts):continue
     neighbours=[q for q in names if q!=n and result[q].boundary.intersection(piece.boundary).length>1e-8]
     if not neighbours:continue
     q=max(neighbours,key=lambda q:result[q].boundary.intersection(piece.boundary).length)
     result[n]=result[n].difference(piece);result[q]=result[q].union(piece);fragment_repairs.append(dict(source=n,target=q,area=piece.area))
   invalid=[(n,g.is_valid,g.contains(anchors[n]),g.area/shapes[n].area,len(getattr(g,'geoms',[g])),len(getattr(shapes[n],'geoms',[shapes[n]])))for n,g in result.items()if not g.is_valid or not g.contains(anchors[n])or g.area<shapes[n].area*.65 or len(getattr(g,'geoms',[g]))>len(getattr(shapes[n],'geoms',[shapes[n]]))]
   if invalid:
    if gain==1. and _local_retries<8:
     protected=[n for n,*_ in invalid];extra=U([fixed,*[shapes[n].boundary for n in protected]])
     result,rec=rebuild_network(shapes,anchors,fixed=extra,maximum_shift=maximum_shift,curve=curve,_local_retries=_local_retries+1)
     rec.setdefault('protected_unsafe_cells',[]).extend(protected);return result,rec
    print('reject faces',gain,invalid[:8],flush=True);continue
   error=U(list(result.values())).symmetric_difference(mask).area
   if error>1e-5:
    print('reject coverage',gain,error,flush=True);continue
   return result,dict(gain=gain,chains=len(lines),changed_chains=sum(active),moved_junctions=sum(math.dist(p,q)>1e-6 for p,q in position.items()),maximum_junction_shift=max(math.dist(p,q)for p,q in position.items()),curve_amplitude=curve,area_error=error,fragment_repairs=fragment_repairs)
 raise ValueError('Shared Europe network failed anchor/coverage/topology checks')

def selection(d):
 previous=json.loads((ROOT/'validation_current/regions_v194.json').read_text(encoding='utf-8'))['maps'][0]['states']
 result={}
 for n,label in previous.items():
  if label!='Europe'or blocked(d.rows[n])or route(d.rows[n]):continue
  x,y=map(int,d.rows[n][2:4]);lon=x*.12-180;lat=90-(y+73)/9
  result[n]='Germany and Central Europe'if 4.5<lon<19 and 46<lat<55.5 else'Balkans'if 13<lon<30 and 34<lat<46.5 else'Rest of Europe'
 return result

def stage():
 baseline=json.loads((ROOT/'BASELINE_V194.json').read_text(encoding='utf-8'))
 for n in('maps/world_1400/wc_world_map.txt','maps/world_1400/province_polygons.json'):
  assert hashlib.sha256((ROOT/n).read_bytes()).hexdigest()==baseline['sha256'][n]
 assert not STAGE.exists(),'Preserve existing candidate'
 d=MapDocument(ROOT/'maps/world_1400/wc_world_map.txt');oldrows=copy.deepcopy(d.rows);original=copy.deepcopy(d.geometry);oldshapes={n:geometry(rs)for n,rs in original['polygons'].items()if land(d.rows[n])};selected=selection(d)
 features=json.loads((ROOT/'data/scenarios/geographic_border_guides.json').read_text(encoding='utf-8'))['features'];features=[f for f in features if any(-27<x<60 and y>34 for x,y in f['coordinates'])];fits=[];steps=[];fixed=[]
 resume=None
 if '--resume'in sys.argv and(WORK/'prefit/state.json').exists():
  resume=json.loads((WORK/'prefit/state.json').read_text(encoding='utf-8'));d.geometry=json.loads((WORK/'prefit/maps/world_1400/province_polygons.json').read_text(encoding='utf-8'));fits=resume['fits'];steps=resume.get('steps',[])
 # Priority order is explicit; GIS arcs are allowed to correct old artificial
 # political-front shapes without replacing tag identities or capitals.
 for label in PLAN['priority']:
  if resume and PLAN['priority'].index(label)<PLAN['priority'].index(resume['label']):continue
  ids={n for n,v in selected.items()if v==label};print('GIS',label,len(ids),flush=True)
  for _ in range(0 if resume and label==resume['label']else 2):
   changes=naturalize(d,features,limit=500,excluded=set(d.rows)-set(selected),pair_filter=lambda a,b:a in ids or b in ids,pack=packed);fits.extend(dict(c,region=label)for c in changes)
  print('GIS fits',len(fits),flush=True)
  # Include adjacent selected cells so regional seams aren't frozen rectangles.
  ss={n:geometry(d.geometry['polygons'][n])for n in selected}
  locks=[]
  for fit in fits:
   a,b=fit['provinces'];locks.append(ss[a].boundary.intersection(ss[b].boundary))
  # Rebuild this region jointly. Later steps use a halo and shared constraints.
  halo=set(ids)
  for n in ids:halo.update(q for q in d.rows[n][5].split(';')if q in selected)
  local={n:ss[n]for n in halo};points={n:Point(*map(int,d.rows[n][2:4]))for n in halo}
  pre=WORK/'prefit/maps/world_1400';dump(pre/'province_polygons.json',d.geometry);(pre/'wc_world_map.txt').write_text(d.text(),encoding='utf-8');dump(WORK/'prefit/state.json',dict(fits=fits,label=label,selected=selected,steps=steps))
  rebuilt,rec=rebuild_network(local,points,fixed=U(locks),maximum_shift=PLAN['junction_shift'],curve=PLAN['curve_amplitude']);write_shapes(d,rebuilt);rec.update(region=label,provinces=len(local));steps.append(rec);print('network',rec,flush=True)
  out=WORK/'maps/world_1400';dump(out/'province_polygons.json',d.geometry);(out/'wc_world_map.txt').write_text(d.text(),encoding='utf-8')
 ss={n:geometry(rs)for n,rs in d.geometry['polygons'].items()if land(d.rows[n])};repairs=resolve_overlaps(d,ss);write_shapes(d,ss)
 changed={n for n in ss if original['polygons'][n]!=d.geometry['polygons'][n]};weights=reconcile_profiles(d,oldrows,oldshapes,changed);mapped=restore_links(d,oldrows,oldshapes,weights);islands=reconnect(d,ss,oldrows,oldshapes,changed)
 d.validate();print('Remesh fill',len(changed),flush=True)
 d.geometry['land_raster_cache']=remesh_cache(original,d.geometry,changed,{n:ss[n]for n in changed},diagnostics=WORK/'fill');d.geometry['land_raster_cache']['authoring_release']='v195'
 report=dict(map='world_1400',source_baseline='v194',before=len(selected),after=len(selected),regional_selection=selected,states=selected,all_changed_ids=sorted(changed),source_changed_ids=sorted(changed),changed_ids=sorted(changed),removed_ids=[],new_ids=[],overlap_areas=weights,mapped_edges=mapped,restored_island_links=islands,geographic_fits=fits,network_steps=steps,overlap_repairs=repairs,regional_before={k:list(selected.values()).count(k)for k in PLAN['priority']},regional_targets={k:list(selected.values()).count(k)for k in PLAN['priority']})
 out=STAGE/'maps/world_1400';dump(out/'province_polygons.json',d.geometry);(out/'wc_world_map.txt').write_text(d.text(),encoding='utf-8')
 for name,data in d.catalogs.items():dump(STAGE/'data/scenarios'/name,data)
 dump(STAGE/'data/countries'/d.country_file,d.countries)
 metadata=json.loads((ROOT/'data/content/wc_connection_types.json').read_text(encoding='utf-8'));metadata={mapped.get(k,k):v for k,v in metadata.items()};metadata.update(islands)
 valid={'|'.join(sorted((n,q)))for n,r in d.rows.items()for q in filter(None,r[5].split(';'))}
 # Metadata is shared by all maintained campaigns.
 for m in('north_america','japan_1400'):
  other=MapDocument(ROOT/f'maps/{m}/wc_world_map.txt');valid.update('|'.join(sorted((n,q)))for n,r in other.rows.items()for q in filter(None,r[5].split(';')))
 dump(STAGE/'data/content/wc_connection_types.json',{k:v for k,v in metadata.items()if k in valid})
 from tools import build_render_outlines
 previous=build_render_outlines.ROOT;build_render_outlines.ROOT=STAGE
 try:report['borders']=build_render_outlines.build('world_1400')
 finally:build_render_outlines.ROOT=previous
 dump(STAGE/'report.json',dict(release='v195',maps=[report],plan=PLAN));print('COMPLETE',flush=True)

if __name__=='__main__':stage()
