"""Offline v182 density reduction and shared T-junction reshaping; never imported by game."""
import copy,hashlib,heapq,json,math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.australia_testing import geometry_tools,parts
P,_,U=geometry_tools()
from shapely.geometry import Point,LineString
from shapely.ops import split
from shapely.strtree import STRtree
from core.map_editor_document import MapDocument
from tools.compact_water_v160 import encode_compact
from tools.density_history_v178 import physical_links,lonlat as regional_lonlat,land,retained_fill_cache
from tools.sea_connectors_v168 import components
MAPS=('world_1400','north_america','japan_1400')
STAGE=ROOT/'validation_current/junction_v182_candidate'
def geometry(rings):return U([P(r).buffer(0)for r in rings])
def lonlat(m,p):
 if m=='japan_1400':return 128.5+p.x*17.8/3000,45.8-p.y*16.1/2400
 return regional_lonlat(m,p)
def dump(p,v):
 p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,ensure_ascii=False,separators=(',',':')),encoding='utf-8')

def density_regions(d,ss):
 """Densest half of substantial non-European regions; Africa/S America explicit."""
 memberships={n:k for k,v in d.catalogs['regions.json']['maps'][d.map_id]['regions'].items() for n in v['provinces']}
 buckets={}
 for n,r in d.rows.items():
  if not land(r) or r[1]=='Europe':continue
  key=r[1] if r[1] in ('Africa','South America') else memberships.get(n,r[1])
  buckets.setdefault(key,[]).append(n)
 ranking=[]
 for key,names in buckets.items():
  if len(names)<40:continue
  area=sum(ss[n].area*max(.05,math.cos(math.radians(lonlat(d.map_id,ss[n].centroid)[1])))for n in names)
  ranking.append(dict(region=key,count=len(names),mean_geographic_area=area/len(names)))
 ranking.sort(key=lambda v:v['mean_geographic_area'])
 selected={v['region']for v in ranking[:math.ceil(len(ranking)/2)]}|({'Africa','South America'}&set(buckets))
 return {n:k for k,names in buckets.items()if k in selected for n in names},dict(ranking=ranking,selected=sorted(selected))

def junctions(ss,max_gap_min=165,min_gap=65,second_gap_max=115):
 """Audit noded network, ignoring degree-two vertices and ring fill cuts."""
 import shapely
 network=shapely.union_all([g.boundary for g in ss.values()],grid_size=.001)
 adj={}
 for line in getattr(network,'geoms',[network]):
  pts=list(line.coords)
  for a,b in zip(pts,pts[1:]):
   if a==b:continue
   adj.setdefault(a,set()).add(b);adj.setdefault(b,set()).add(a)
 result=[]
 for p,near in adj.items():
  if len(near)!=3:continue
  branches=[]
  for q in near:
   path=[p,q];prev=p
   while len(adj[q])==2 and len(path)<10000:
    nxt=next(x for x in adj[q]if x!=prev);path.append(nxt);prev,q=q,nxt
   branches.append(LineString(path))
  # Assess directions a little beyond sub-pixel precision noise.
  reach=min(2.,min(b.length for b in branches)*.5)
  if reach<.05:continue
  angles=sorted(math.atan2(b.interpolate(reach).y-p[1],b.interpolate(reach).x-p[0])for b in branches)
  gaps=[(angles[(i+1)%3]-angles[i])%(2*math.pi)*180/math.pi for i in range(3)]
  if max_gap_min<=max(gaps)<=195 and min(gaps)>=min_gap and sorted(gaps)[1]<=second_gap_max:
   result.append((p,branches,gaps))
 return result

def reshape_junctions(d,eligible=None,protect=None,junction_options=None,balanced_shift=False):
 """Repartition only local three-cell patches, keeping their exact outer coverage."""
 ss={n:geometry(rs)for n,rs in d.geometry['polygons'].items()if eligible is None or n in eligible}
 original=ss.copy();europe=U([g for n,g in ss.items()if d.rows[n][1]=='Europe'])
 names=sorted(ss);tree=STRtree([ss[n]for n in names]);candidates=[]
 # Match the retained border baker: node land and water separately. Combining
 # almost-coincident coast linework invents microscopic junctions and is costly.
 for is_land in (True,False):
  print(d.map_id,'noding','land'if is_land else'water',flush=True)
  candidates.extend(junctions({n:g for n,g in ss.items()if land(d.rows[n])==is_land},**(junction_options or {})))
 print(d.map_id,'T candidates',len(candidates),flush=True)
 changes=[];blocked=[];touched=set();centres={n:Point(*map(float,r[2:4]))for n,r in d.rows.items()}
 # Sequential patches can share provinces, but do not share patch interiors.
 used=[]
 for index,(pos,branches,angles)in enumerate(candidates):
  if index and index%100==0:print(d.map_id,'junction audit',index,'/',len(candidates),'changed',len(changes),flush=True)
  p=Point(pos);near=[names[int(i)]for i in tree.query(p.buffer(.003))if original[names[int(i)]].boundary.distance(p)<.003]
  reason=None
  if len(near)!=3:reason='Coast/frame or precision-scale junction'
  elif any(d.rows[n][1]=='Europe'for n in near):reason='Europe excluded'
  elif len({land(d.rows[n])for n in near})!=1:reason='Coastline retained'
  elif protect is not None:reason=protect(p,near)
  if reason:blocked.append(dict(point=pos,reason=reason));continue
  # Only a <=6-unit patch can change. Restrict three-cell unions and pair
  # intersections to a 12-unit neighbourhood instead of entire ocean polygons.
  local=p.buffer(12,quad_segs=16)
  small={n:U(parts(ss[n].intersection(local)))for n in near}
  if any(s.is_empty for s in small.values()):
   blocked.append(dict(point=pos,reason='No polygonal local patch'));continue
  mask=U([s for n in near for s in parts(small[n])]);radius=min(6.,math.sqrt(min(ss[n].area for n in near))*.24,
          min(b.length for b in branches)*.27,mask.boundary.distance(p)*.65,
          min(centres[n].distance(p)for n in near)*.6)
  if not europe.is_empty:radius=min(radius,europe.distance(p)*.6)
  for old,r in used:radius=min(radius,max(0,p.distance(old)-r)*.65)
  if radius<.35:blocked.append(dict(point=pos,reason='Insufficient room without touching another boundary/centre'));continue
  disk=p.buffer(radius,quad_segs=16);patch=mask.intersection(disk)
  ends=[]
  for b in branches:
   # Branches are noded to 0.001; derive the cut on authoritative shared geometry.
   probe=b.interpolate(radius*.8)
   pair=sorted(near,key=lambda n:small[n].boundary.distance(probe))[:2]
   edge=small[pair[0]].boundary.intersection(small[pair[1]].boundary)
   hits=edge.intersection(disk.boundary)
   points=[v for v in getattr(hits,'geoms',[hits])if v.geom_type=='Point'and not v.is_empty]
   if not points:break
   ends.append(min(points,key=lambda q:q.distance(b.interpolate(radius))))
  if len(ends)!=3:blocked.append(dict(point=pos,reason='Authoritative branch intersection unavailable'));continue
  # The odd arm of a T becomes the stem of a balanced three-way junction.
  units=[((q.x-p.x)/radius,(q.y-p.y)/radius)for q in ends]
  stem=min(range(3),key=lambda i:sum(units[j][0]*units[k][0]+units[j][1]*units[k][1]for j in range(3)for k in range(j+1,3)if i not in (j,k)))
  shift=min(.4,max(0.,(max(angles)-120)/150))if balanced_shift else .4
  j=Point(p.x+units[stem][0]*radius*shift,p.y+units[stem][1]*radius*shift)
  directions=sorted(math.atan2(q.y-j.y,q.x-j.x)for q in ends)
  after_angles=[(directions[(i+1)%3]-directions[i])%(2*math.pi)*180/math.pi for i in range(3)]
  if balanced_shift and max(after_angles)>=max(angles):
   blocked.append(dict(point=pos,reason='Junction balance did not improve'));continue
  paths=[]
  for q in ends:
   # Cubic branch: old radial tangent at patch edge, soft direction at new joint.
   c1=(j.x+(q.x-j.x)*.34,j.y+(q.y-j.y)*.34)
   c2=(q.x+(p.x-q.x)*.30,q.y+(p.y-q.y)*.30)
   pts=[]
   for k in range(9):
    t=k/8;u=1-t;pts.append((u**3*j.x+3*u*u*t*c1[0]+3*u*t*t*c2[0]+t**3*q.x,u**3*j.y+3*u*u*t*c1[1]+3*u*t*t*c2[1]+t**3*q.y))
   # Extend outside patch so GEOS split does not depend on endpoint rounding.
   pts.append((q.x+(q.x-p.x)*.05,q.y+(q.y-p.y)*.05));paths.append(pts)
  try:
   first=split(patch,LineString(list(reversed(paths[0]))+paths[1][1:]))
   pieces=[]
   for face in first.geoms:
    line=LineString([(j.x+(j.x-paths[2][1][0])*.1,j.y+(j.y-paths[2][1][1])*.1)]+paths[2])
    pieces.extend(split(face,line).geoms)
   pieces=[f for f in pieces if f.area>1e-8]
   assigned={n:[]for n in near}
   for face in pieces:assigned[max(near,key=lambda n:face.intersection(ss[n]).area)].append(face)
   if len(pieces)!=3 or any(not v for v in assigned.values()):raise ValueError('Patch did not produce exactly three cells')
   new={n:U(parts(ss[n].difference(patch).union(U(assigned[n]))))for n in near}
   if any(not s.is_valid or len(parts(s))>len(parts(ss[n]))or not s.covers(centres[n])for n,s in new.items()):raise ValueError('Invalid shape/component/centre')
   error=patch.symmetric_difference(U([s.intersection(patch)for s in new.values()])).area
   if error>1e-6:raise ValueError('Coverage changed')
   if any(U(assigned[a]).intersection(U(assigned[b])).area>1e-7 for i,a in enumerate(near)for b in near[i+1:]):raise ValueError('Overlap')
   for n,s in new.items():ss[n]=s
   used.append((p,radius));touched.update(near)
   changes.append(dict(point=pos,new_point=[j.x,j.y],radius=radius,provinces=near,before_angles=angles,after_angles=after_angles,endpoints=[[q.x,q.y]for q in ends],coverage_error=error))
  except Exception as ex:blocked.append(dict(point=pos,reason=str(ex)))
 print(d.map_id,'encoding',len(touched),'reshaped cells',flush=True)
 for index,n in enumerate(sorted(touched)):
  if index%100==0:print(d.map_id,'encoded',index,'/',len(touched),flush=True)
  d.geometry['polygons'][n]=encode_compact(ss[n])
 return dict(audited_T_junctions=len(candidates),changes=changes,blocked=blocked,changed_provinces=sorted(touched))

def repair_cache_cut(shape,original):
 """Close Boolean roundoff slits, clipped to the existing raster footprint."""
 return shape.buffer(1e-8,join_style=2).buffer(-1e-8,join_style=2).intersection(original)

def reconcile_fills(payload,source,changes):
 """Repartition only disjoint junction disks; retain original fills elsewhere."""
 audits={};changed={n for c in changes for n in c['provinces']}
 for cache in ('land_raster_cache','water_raster_cache'):
  old=source[cache];fills=copy.deepcopy(old['polygons']);names=sorted(changed&set(fills))
  if not names:continue
  oldshapes={n:geometry(fills[n])for n in names};mask=U(list(oldshapes.values()))
  radius=max(.001,old.get('radius',old.get('epsilon',0)));new={n:geometry(payload['polygons'][n]).buffer(radius,join_style=3)for n in names}
  patches={n:[]for n in names};extra={n:[]for n in names}
  for c in changes:
   if c['provinces'][0]not in fills:continue
   disk=Point(c['point']).buffer(c['radius'],quad_segs=16)
   covered=U([new[q].intersection(disk)for q in c['provinces']])
   for n in c['provinces']:patches[n].append((disk,covered,c['provinces']))
  for n in names:
   result=[]
   for ring in old['polygons'][n]:
    original=P(ring).buffer(0);remaining=original
    for disk,covered,targets in patches[n]:
     if not original.intersects(disk):continue
     cut=original.intersection(disk)
     remaining=remaining.difference(disk).union(cut.intersection(new[n])).union(cut.difference(covered))
     # Overlap the artificial cache cut, not the geographic boundary. Otherwise
     # differently subdivided float32 circle edges can leave a one-pixel water
     # ID crack. Clip to the original fill so total raster coverage cannot grow.
     transfer=original.intersection(disk.buffer(.01))if cache=='water_raster_cache'else cut
     for q in targets:
      if q!=n:extra[q].extend(encode_compact(transfer.intersection(new[q])))
    if cache=='water_raster_cache'and not original.equals(remaining):remaining=repair_cache_cut(remaining,original)
    result.extend([ring]if original.equals(remaining)else encode_compact(remaining))
   fills[n]=result
  for n in names:fills[n].extend(extra[n])
  error=mask.symmetric_difference(U([geometry(fills[n])for n in names])).area
  assert error<1e-5,(cache,'fill coverage changed',error)
  digest=hashlib.sha256(json.dumps({n:payload['polygons'][n]for n in fills},sort_keys=True,separators=(',',':')).encode()).hexdigest()
  payload[cache]=dict(old,radius=radius,polygons=fills,source_sha256=digest)
  audits[cache]=dict(changed=len(names),coverage_error=error,localized_patches=True,unchanged_fill_cuts_retained=True,numerical_slit_repair=cache=='water_raster_cache')
 return audits

def stage():
 baseline=json.loads((ROOT/'BASELINE_V181.json').read_text(encoding='utf-8'));reports={};catalogs=None
 maps=MAPS
 if '--map' in sys.argv:
  maps=(sys.argv[sys.argv.index('--map')+1],);assert maps[0]in MAPS
  reports=json.loads((STAGE/'report.json').read_text(encoding='utf-8'))
  catalogs=json.loads((STAGE/'catalogs.json').read_text(encoding='utf-8'))
 for m in maps:
  for f in ('wc_world_map.txt','province_polygons.json'):
   rel=f'maps/{m}/{f}';assert hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()==baseline['sha256'][rel],rel
  d=MapDocument(ROOT/f'maps/{m}/wc_world_map.txt');old=copy.deepcopy(d.geometry)
  if catalogs:d.catalogs=copy.deepcopy(catalogs)
  ss={n:geometry(rs)for n,rs in old['polygons'].items()}
  checkpoint=STAGE/'merged'/m
  if '--resume' in sys.argv and (checkpoint/'report.json').exists():
   saved=MapDocument(checkpoint/'wc_world_map.txt');d.rows=saved.rows;d.geometry=saved.geometry
   cats=json.loads((checkpoint/'catalogs.json').read_text(encoding='utf-8'))
   for key in cats:d.catalogs[key]['maps'][m]=cats[key]['maps'][m]
   report=json.loads((checkpoint/'report.json').read_text(encoding='utf-8'));print(m,'resumed merges',flush=True)
  else:
   regions,ranking=density_regions(d,ss);print(m,'density selection',ranking['selected'],flush=True)
   report=consolidate(d,ss,regions);report['density_selection']=ranking;report['retain_source_fill_parts']=True
   report['merge_fills']=retained_fill_cache(d.geometry,old,report)
   dump(checkpoint/'province_polygons.json',d.geometry);dump(checkpoint/'report.json',report);dump(checkpoint/'catalogs.json',d.catalogs)
   (checkpoint/'wc_world_map.txt').write_text(d.text(),encoding='utf-8')
  merged=copy.deepcopy(d.geometry)
  checkpoint=STAGE/'junctions'/m
  if '--resume' in sys.argv and (checkpoint/'report.json').exists():
   d.geometry=json.loads((checkpoint/'province_polygons.json').read_text(encoding='utf-8'))
   report['junctions']=json.loads((checkpoint/'report.json').read_text(encoding='utf-8'))
  else:
   report['junctions']=reshape_junctions(d)
   dump(checkpoint/'province_polygons.json',d.geometry);dump(checkpoint/'report.json',report['junctions'])
  print(m,'merged',len(report['aliases']),'T junctions',report['junctions']['audited_T_junctions'],'changed',len(report['junctions']['changes']),flush=True)
  report['fill_audit']=reconcile_fills(d.geometry,merged,report['junctions']['changes'])
  europe=[n for n,r in d.rows.items()if r[1]=='Europe']
  assert all(d.geometry['polygons'][n]==old['polygons'][n]for n in europe),'Europe geometry changed'
  report['europe_unchanged']=len(europe);d.validate();catalogs=d.catalogs
  out=STAGE/f'maps/{m}';dump(out/'province_polygons.json',d.geometry)
  (out/'wc_world_map.txt').write_text(d.text().replace('v181 editor export','v182 editor export'),encoding='utf-8')
  reports[m]=report;dump(STAGE/'report.json',reports)
 dump(STAGE/'catalogs.json',catalogs)
 from tools import build_render_outlines
 prior=build_render_outlines.ROOT;build_render_outlines.ROOT=STAGE
 try:
  for m in maps:reports[m]['borders']=build_render_outlines.build(m);print(m,'baked',flush=True)
 finally:build_render_outlines.ROOT=prior
 dump(STAGE/'report.json',reports)

def install():
    reports=json.loads((STAGE/'report.json').read_text(encoding='utf-8'));baseline=json.loads((ROOT/'BASELINE_V181.json').read_text(encoding='utf-8'))
    for rel in ('data/scenarios/regions.json','data/scenarios/historical_demographics_1400.json'):
        assert hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()==baseline['sha256'][rel],rel
    for m in MAPS:
        for f in('wc_world_map.txt','province_polygons.json'):
            rel=f'maps/{m}/{f}';actual=hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()
            assert actual in(baseline['sha256'][rel],hashlib.sha256((STAGE/rel).read_bytes()).hexdigest()),rel
    for m in MAPS:
        if not reports[m]['aliases']:continue
        for f in('wc_world_map.txt','province_polygons.json'):(ROOT/f'maps/{m}/{f}').write_bytes((STAGE/f'maps/{m}/{f}').read_bytes())
    for name,data in json.loads((STAGE/'catalogs.json').read_text(encoding='utf-8')).items():dump(ROOT/'data/scenarios'/name,data)
    docs={m:MapDocument(ROOT/f'maps/{m}/wc_world_map.txt')for m in MAPS}
    live=set().union(*(set(d.rows)for d in docs.values()))
    pairs=set().union(*({'|'.join(sorted((n,q)))for n,r in d.rows.items()for q in filter(None,r[5].split(';'))}for d in docs.values()))
    p=ROOT/'data/content/wc_connection_types.json';updated={}
    for key,value in json.loads(p.read_text(encoding='utf-8')).items():
        a,b=key.split('|')
        if key in pairs:updated[key]=value
        for report in reports.values():
            aa,bb=report['aliases'].get(a,a),report['aliases'].get(b,b);k='|'.join(sorted((aa,bb)))
            if aa!=bb and k in pairs:updated[k]='sea'if value=='sea'or updated.get(k)=='sea'else'land'
    dump(p,updated)
    removed=set().union(*(set(v['aliases'])for v in reports.values()))-live
    p=ROOT/'data/content/wc_location_names.txt';lines=p.read_text(encoding='utf-8-sig').splitlines()
    p.write_text('\n'.join(line for line in lines if'|'not in line or line.split('|',1)[0].strip()not in removed)+'\n',encoding='utf-8')
    p=ROOT/'data/location_environment_audit.json';environment=json.loads(p.read_text(encoding='utf-8'))
    for m,v in reports.items():
        for n in v['aliases']:environment.get('scenarios',{}).get(m,{}).pop(n,None)
    dump(p,environment)
    p=ROOT/'data/content/wc_map_registry.json';registry=json.loads(p.read_text(encoding='utf-8'))
    for v in registry['maps']:
        if v['id']in reports:
            report=reports[v['id']];v.update(province_count=report['total'],land_province_count=report['land'])
            if v['id']=='world_1400':v['name']=f"World1400 - Edited baseline ({report['land']}land provinces)"
    dump(p,registry);dump(ROOT/'validation_current/naturalization_v182.json',reports)


def consolidate(d,ss,regions):
 before=copy.deepcopy(d.rows);oldshapes=ss.copy();groups={n:{n}for n in ss};aliases={};steps=[];counts={};adj=physical_links(ss,d.rows)
 protected={c.get('capital_provinces',{}).get(d.map_id)for c in d.countries['countries']}
 # Preserve European location records too, including references across its edge.
 protected.update(q for r in d.rows.values()if r[1]=='Europe'for q in filter(None,r[5].split(';')))
 profiles=copy.deepcopy(d.catalogs['historical_demographics_1400.json']['maps'][d.map_id]);rc=d.catalogs['regions.json']['maps'][d.map_id];region_of={n:k for k,v in rc['regions'].items()for n in v['provinces']}
 def key(n):
  r=d.rows[n];return (r[4],json.dumps(json.loads(r[10]),sort_keys=True),bool(json.loads(r[12]).get('impassable')),region_of.get(n))
 def area(n):
  x,y=lonlat(d.map_id,ss[n].centroid);return ss[n].area*max(.05,math.cos(math.radians(y)))
 for region in sorted(set(regions.values())):
  names={n for n,r in d.rows.items()if land(r)and regions.get(n)==region};initial=len(names)
  if not initial:continue
  target=math.ceil(initial*.2);heap=[];revision={n:0 for n in names}
  def offer(a,b):
   if a not in names or b not in names or a==b or a in protected or b in protected or key(a)!=key(b):return
   r=d.rows[a]
   if json.loads(r[12]).get('impassable')or json.loads(r[12]).get('uninhabited')!=json.loads(d.rows[b][12]).get('uninhabited'):return
   if ss[a].boundary.intersection(ss[b].boundary).length<.001:return
   # Densest first:smallest combined geographic area,then longer shared edge.
   heapq.heappush(heap,(area(a)+area(b),-ss[a].boundary.intersection(ss[b].boundary).length,a,b,revision[a],revision[b]))
  for a in sorted(names):
   for b in sorted(adj[a]&names):
    if a<b:offer(a,b)
  done=0
  while done<target and heap:
   score,_,a,b,ra,rb=heapq.heappop(heap)
   if a not in names or b not in names or revision[a]!=ra or revision[b]!=rb:continue
   sa,sb=ss[a],ss[b];merged=U([sa,sb])
   if not merged.is_valid or len(parts(merged))>max(len(parts(sa)),len(parts(sb))):continue
   # Retain larger province ID/details;small source details remain in provenance.
   keep,lose=(a,b)if sa.area>=sb.area else(b,a);groups[keep]|=groups.pop(lose);ss[keep]=merged;ss.pop(lose)
   aliases[lose]=keep
   for old,dest in list(aliases.items()):
    if dest==lose:aliases[old]=keep
   links=(adj[a]|adj[b])-{a,b}
   for q in links:adj[q].difference_update((a,b));adj[q].add(keep)
   adj[keep]=links;adj.pop(lose);d.rows.pop(lose);names.remove(lose);revision[keep]+=1;done+=1
   steps.append(dict(region=region,keep=keep,removed=lose,priority_geographic_area=score,source_ids=sorted(groups[keep])))
   for q in sorted(adj[keep]&names):offer(keep,q)
  counts[region]=dict(before=initial,removed=done,after=initial-done,reduction_percent=100*done/initial,target_removed=target)
  if done!=target:raise ValueError(('Insufficient safe regional merges',region,counts[region]))
 # Reconcile references once,not a repeated whole-map editor merge per pair.
 for n,row in d.rows.items():
  members=groups[n]
  links=set()
  for p in members:links.update(aliases.get(q,q)for q in filter(None,before[p][5].split(';')))
  links.discard(n);row[5]=';'.join(sorted(links))
  if len(members)>1:
   d.geometry['polygons'][n]=encode_compact(ss[n]);point=Point(*map(float,row[2:4]))
   if not ss[n].covers(point):point=ss[n].representative_point();row[2:4]=[str(point.x),str(point.y)]
   weights={p:oldshapes[p].area for p in members};total=sum(weights.values());profile=copy.deepcopy(profiles[n])
   for cat in ('cultures','religions'):
    values={}
    for p,w in weights.items():
     for k,value in profiles[p][cat].items():values[k]=values.get(k,0)+value*w/total
    profile[cat]=values
   for p in members:profiles.pop(p,None)
   profiles[n]=profile
 for n in aliases:d.geometry['polygons'].pop(n)
 for n,members in groups.items():
  if len(members)<2:continue
  for idx in (9,11):
   titles={}
   for p in sorted(members-{n}):titles.update(json.loads(before[p][idx]))
   titles.update(json.loads(before[n][idx]));d.rows[n][idx]=json.dumps(titles)

 for region in rc['regions'].values():region['provinces']=sorted({aliases.get(n,n)for n in region['provinces']})
 for k,values in rc.get('initial_known_water',{}).items():rc['initial_known_water'][k]=sorted({aliases.get(n,n)for n in values})
 d.catalogs['historical_demographics_1400.json']['maps'][d.map_id]=profiles
 for c in d.countries['countries']:
  if c.get('capital_province')in aliases:c['capital_province']=aliases[c['capital_province']]
  if c.get('capital_provinces',{}).get(d.map_id)in aliases:c['capital_provinces'][d.map_id]=aliases[c['capital_provinces'][d.map_id]]
 d.geometry={k:v for k,v in d.geometry.items()if k in('width','height','polygons','render_outline_precision','method','water_raster_cache','land_raster_cache')}
 links={n:set(filter(None,r[5].split(';')))for n,r in d.rows.items()};allowed={n for n,r in d.rows.items()if r[1]!='Ocean'and not json.loads(r[12]).get('impassable')};assert len(components(links,allowed))==1
 d.validate()
 return dict(counts=counts,aliases=aliases,steps=steps,groups={n:sorted(v)for n,v in groups.items()if len(v)>1},land=sum(land(r)for r in d.rows.values()),total=len(d.rows),exploration_components=1)

if __name__=='__main__':install()if'--install'in sys.argv else stage()
