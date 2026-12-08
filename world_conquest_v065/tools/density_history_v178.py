"""Offline, baseline-guarded regional consolidation and dated historical review.

The game never imports this tool. Candidate output is separate until --install.
"""
import copy,heapq,json,math,sys,hashlib,colorsys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from core.map_editor_document import MapDocument
from tools.existing_province_frontiers import P,U,Point,project,projected,shape
from tools.australia_testing import parts
from tools.compact_water_v160 import encode_compact
from tools.sea_connectors_v168 import components
from shapely.strtree import STRtree
from shapely.ops import transform

STAGE=ROOT/'validation_current/density_v178_candidate'
def dump(p,v):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
def lonlat(m,p):
 x,y=p.x,p.y
 if m in('north_america','world_1400'):
  c=json.loads((ROOT/'data/regional_georeference.json').read_text(encoding='utf-8')).get(m,dict(x_scale=1,y_scale=1,x_offset=0,y_offset=0));x=x*c['x_scale']+c['x_offset'];y=y*c['y_scale']+c['y_offset']
 return x*360/3000-180,90-y*180/1620
def land(row):return row[1] not in ('Sea Zone','Ocean')
def set_owner(row,tag):
 row[4]=tag;row[9]=json.dumps({tag:dict(since_day=1,expires_day=None)})if tag!='Neutral'else'{}';row[10]=json.dumps(dict(tag=tag,since_day=1));row[11]='{}'
def point_location(d,ss,x,y,eligible=None):
 p=Point(*project(d.map_id,x,y));names=[n for n,r in d.rows.items()if land(r)and not json.loads(r[12]).get('impassable')and not json.loads(r[12]).get('uninhabited')and (eligible is None or n in eligible)]
 n=min(names,key=lambda n:ss[n].distance(p));return n,ss[n].distance(p)
def regional_masks():
 import shapefile
 reader=shapefile.Reader(str(ROOT.parent/'research_v105/countries.zip'));groups={k:[]for k in ('China','Scandinavia','North America','South America')}
 for sr in reader.iterShapeRecords():
  a=sr.record.as_dict();g=shape(sr.shape.__geo_interface__)
  for k in groups:
   if (k=='China'and a['ADMIN']=='China')or(k=='Scandinavia'and a['ADMIN']in('Norway','Sweden','Denmark'))or a.get('CONTINENT')==k:groups[k].append(g)
 return {k:U(v).buffer(.15)for k,v in groups.items()}
def classify(m,ss,masks):
 result={}
 for n,s in ss.items():
  x,y=lonlat(m,s.representative_point());p=Point(x,y)
  if 10<x<42 and -36<y<-17:result[n]='Southern Africa'
  else:
   for k,g in masks.items():
    if g.covers(p):result[n]=k;break
   if n not in result and (-170<x<-30 or m=='north_america'):result[n]='South America'if y<8 else'North America'
 return result
def physical_links(ss,rows):
 names=[n for n,r in rows.items()if land(r)and not json.loads(r[12]).get('impassable')];tree=STRtree([ss[n]for n in names]);links={n:set()for n in rows}
 for a in names:
  for i in tree.query(ss[a]):
   b=names[int(i)]
   if a<b and ss[a].boundary.intersection(ss[b].boundary).length>.001:links[a].add(b);links[b].add(a)
 return links
def audit_owners(d,ss,ref):
 """Check every owned land ID against documented coarse regional envelopes.

 Envelope acceptance is a plausibility screen, not proof of every frontier.
 """
 zones=json.loads((ROOT/'data/scenarios/ordered_world_review_1400.json').read_text(encoding='utf-8'))['zones'];bytag={}
 for z in zones:
  if z['tag']!='Neutral':bytag.setdefault(z['tag'],[]).append(shape(z['geometry']))
 # Earlier reviewed European and smaller-state guides fill gaps only;later
 # reviewed cores above supersede earlier broad envelopes for the same tag.
 inherited={}
 for name in ('historical_frontiers','europe_frontiers','afro_asian_frontiers','aegean_india_frontiers','nordic_eastern_frontiers'):
  data=json.loads((ROOT/f'data/scenarios/{name}_1400.json').read_text(encoding='utf-8'))
  for z in data['zones']:
   if z.get('tag')not in bytag and z.get('tag')not in(None,'Neutral'):inherited.setdefault(z['tag'],[]).append(shape(z['geometry']))
 bytag.update(inherited)
 envelopes={t:U(gs).buffer(1.0)for t,gs in bytag.items()}
 # Coarse exclusion bounds for inherited states not covered by the later guides.
 bounds={'ENGR':[-11,43,3,57],'SCOT':[-9,54,0,62.8],'CAST':[-10,35.5,4.5,44.8],'ARAG':[-3,35,16.5,44.5],
 'PORT':[-10,36,-5.5,43],'MARI':[-14,27,-.5,36.7],'TLEM':[-4,29,6,38],'TUNI':[5,29,14,38.5],
 'NAPL':[12.5,35.4,19,43.2],'BYZA':[21.5,35.5,30,42],'WALL':[21,43,30,46.5],
 'MOSC':[32,50,48,63],'GOLD':[28,38,68,58],'CHAG':[70,34,91,49],
 'JAPA':[128,30,147,45.8],'RYUK':[122,23,132,30]}
 from shapely.geometry import box
 for t,b in bounds.items():envelopes[t]=box(*b)
 envelopes['TIMU']=U([envelopes['TIMU'],box(56,28,75.5,43.5)])
 protected={c.get('capital_provinces',{}).get(d.map_id)for c in d.countries['countries']}
 capital_sites={c.get('capital_provinces',{}).get(d.map_id):Point(*c['capital_coordinates'][::-1])for c in d.countries['countries']if c.get('capital_coordinates')}
 changes=[];scan=[]
 for n,r in d.rows.items():
  if not land(r):continue
  x,y=lonlat(d.map_id,ss[n].representative_point());tag=r[4];status='Neutral/no sovereign assigned'if tag=='Neutral'else'Existing local/core polity;no exclusion triggered'
  if tag=='CRIM':set_owner(r,'GOLD');changes.append(dict(province=n,before=tag,after='GOLD',reason='No independent Crimean khanate in1400;Golden Horde regional control'));tag='GOLD'
  if tag=='MAML':set_owner(r,'EGYP');changes.append(dict(province=n,before=tag,after='EGYP',reason='Mamluk Syria and Egypt same sultanate'));tag='EGYP'
  if tag=='JAPA':
   # JASH already represents the shogunate on the redesigned Japanese land.
   # The duplicate legacy tag left unrelated northern holdings behind.
   owner='JAIN'if 139<x<147 and 41.5<y<45.8 else'Neutral'
   set_owner(r,owner);changes.append(dict(province=n,before=tag,after=owner,reason='Legacy duplicate shogunate holdings;Hokkaido Ainu core,unattributed mainland Neutral'));tag=owner
  if tag in envelopes:
   if not envelopes[tag].covers(Point(x,y)):
    if n in protected:
     site=capital_sites.get(n)
     status='Known capital in coarse province;centroid outside envelope'if site is not None and ss[n].covers(Point(*project(d.map_id,site.x,site.y)))else'Review required: legacy capital outside documented envelope'
    else:
     set_owner(r,'Neutral');changes.append(dict(province=n,before=tag,after='Neutral',reason='Outside documented regional envelope;unattributed control'));status='Unsupported remote holding cleared'
   else:status='Within documented coarse envelope;exact frontier remains approximate'
  scan.append(dict(province=n,owner=r[4],longitude=round(x,4),latitude=round(y,4),screen=status))
 for v in ref.get('local_corrections',[])if d.map_id=='world_1400'else():
  for n in v['provinces']:
   before=d.rows[n][4]
   if before!=v['tag']:set_owner(d.rows[n],v['tag']);changes.append(dict(province=n,before=before,after=v['tag'],reason=v['notes']))
 # Restore documented Egyptian/Levantine cities and a physical land corridor.
 if d.map_id=='world_1400':
  cities=[(31.235,30.044),(29.918,31.2),(34.46,31.5),(35.22,31.77),(36.29,33.51),(35.50,33.89),(35.85,34.44),(36.2,36.2),(37.16,36.2)]
  anchors=[point_location(d,ss,*xy)[0]for xy in cities];links=physical_links(ss,d.rows)
  allowed={n for n,r in d.rows.items()if land(r)and not json.loads(r[12]).get('impassable')and 28<lonlat(d.map_id,ss[n].representative_point())[0]<39 and 28<lonlat(d.map_id,ss[n].representative_point())[1]<37.3 and (n not in protected or r[4]=='EGYP')}
  reached={anchors[0]}
  for target in anchors[1:]:
   queue=[(0,n)for n in reached];heapq.heapify(queue);best={n:0 for n in reached};prev={};found=False
   while queue:
    cost,a=heapq.heappop(queue)
    if cost!=best[a]:continue
    if a==target:found=True;break
    for b in sorted(links[a]&allowed):
     c=cost+(.01 if d.rows[b][4]=='EGYP'else 1+ss[b].area/1000)
     if c<best.get(b,float('inf')):best[b]=c;prev[b]=a;heapq.heappush(queue,(c,b))
   if not found:raise ValueError(('Mamluk corridor has no physical route',target))
   path={target};a=target
   while a not in reached:a=prev[a];path.add(a)
   reached|=path
  for n in sorted(reached):
   if d.rows[n][4]!='EGYP':
    before=d.rows[n][4];set_owner(d.rows[n],'EGYP');changes.append(dict(province=n,before=before,after='EGYP',reason='Documented Egypt/Levant city and continuous Sinai-coastal corridor'))
  for row in scan:row['owner']=d.rows[row['province']][4]
 else:anchors=[]
 return dict(scan=scan,changes=changes,mamluk_anchors=anchors)
def add_native(d,ss,ref):
 changes=[];used=set();caps={c.get('capital_provinces',{}).get(d.map_id)for c in d.countries['countries']};known={c['tag']:c for c in d.countries['countries']}
 for v in ref['native']:
  if d.map_id=='north_america'and v['latitude']<0:continue
  n,dist=point_location(d,ss,v['longitude'],v['latitude']);tag=v['tag']
  if dist>12:raise ValueError(('Native site not represented by habitable source land',tag,dist))
  if n in used or n in caps:
   changes.append(dict(tag=tag,province=n,status='Shared coarse province;core only, no invented subdivision',distance=dist));cores=json.loads(d.rows[n][9]);cores[tag]=dict(since_day=1,expires_day=None);d.rows[n][9]=json.dumps(cores);continue
  if d.rows[n][4]!='Neutral':raise ValueError(('Native site overlaps supported owner',tag,n,d.rows[n][4]))
  set_owner(d.rows[n],tag);used.add(n);caps.add(n);c=known[tag];c['capital_provinces'][d.map_id]=n
  if d.map_id=='world_1400':c['capital_province']=n
  changes.append(dict(tag=tag,province=n,status='Local owner at documented settlement area',distance=dist))
 return changes
def add_cores(d,ss,ref):
 changes=[];known={c['tag']:c for c in d.countries['countries']}
 if d.map_id!='world_1400':return changes
 for v in ref['former_owners']+ref.get('existing_former_owners',[]):
  assert 1390<=v['last_control_year']<=1400
  n,dist=point_location(d,ss,v['longitude'],v['latitude']);assert dist<2,(v['tag'],dist)
  # A bounded city/district core, not every province once influenced by a dynasty.
  radius=v['radius_degrees']*3000/360;pt=Point(*project(d.map_id,v['longitude'],v['latitude']))
  selected={n}|{p for p,r in d.rows.items()if land(r)and not json.loads(r[12]).get('impassable')and pt.distance(ss[p].representative_point())<radius and r[4]==d.rows[n][4]}
  if v in ref['former_owners']:known[v['tag']]['capital_province']=n
  for p in sorted(selected):
   titles=json.loads(d.rows[p][9]);titles[v['tag']]=dict(since_day=1,expires_day=None);d.rows[p][9]=json.dumps(titles)
   changes.append(dict(province=p,tag=v['tag'],last_control_year=v['last_control_year'],source=v['source']))
 # Existing Byzantine tag: Philadelphia fell in1390, not older Thessalonica1387.
 n,dist=point_location(d,ss,28.52,38.35)
 titles=json.loads(d.rows[n][9]);titles['BYZA']=dict(since_day=1,expires_day=None);d.rows[n][9]=json.dumps(titles);changes.append(dict(province=n,tag='BYZA',last_control_year=1390,source='https://islamansiklopedisi.org.tr/aydinogullari'))
 # Pisa was sold to Milan in1399;do not backdate Florentine conquest1406.
 n,_=point_location(d,ss,10.40,43.72)
 if d.rows[n][4]not in('MILN',):
  cores=json.loads(d.rows[n][9]);cores.pop('FLOR',None);set_owner(d.rows[n],'MILN');cores['MILN']=dict(since_day=1,expires_day=None);d.rows[n][9]=json.dumps(cores)
 return changes
def consolidate(d,ss,regions):
 before=copy.deepcopy(d.rows);oldshapes=ss.copy();groups={n:{n}for n in ss};aliases={};steps=[];counts={};adj=physical_links(ss,d.rows)
 protected={c.get('capital_provinces',{}).get(d.map_id)for c in d.countries['countries']}
 profiles=copy.deepcopy(d.catalogs['historical_demographics_1400.json']['maps'][d.map_id]);rc=d.catalogs['regions.json']['maps'][d.map_id];region_of={n:k for k,v in rc['regions'].items()for n in v['provinces']}
 def key(n):
  r=d.rows[n];return (r[4],json.dumps(json.loads(r[10]),sort_keys=True),bool(json.loads(r[12]).get('impassable')),region_of.get(n),json.dumps(json.loads(r[9]),sort_keys=True),json.dumps(json.loads(r[11]),sort_keys=True),r[6])
 def area(n):
  x,y=lonlat(d.map_id,ss[n].centroid);return ss[n].area*max(.05,math.cos(math.radians(y)))
 for region in ('Southern Africa','China','Scandinavia','South America','North America'):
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
def retained_fill_cache(g,old,report):
 """Dissolve already guarded source fills;never expand every new vertex again."""
 source=old['land_raster_cache']['polygons'];fills={}
 for n in g['polygons']:
  if n not in source:continue
  members=report['groups'].get(n)
  if not members:fills[n]=source[n]
  elif report.get('retain_source_fill_parts'):fills[n]=[v for p in members for v in source[p]]
  else:fills[n]=encode_compact(U([P(v).buffer(0)for p in members for v in source[p]]))
 land_shapes={n:g['polygons'][n]for n in fills};digest=hashlib.sha256(json.dumps(land_shapes,sort_keys=True,separators=(',',':')).encode()).hexdigest()
 g['land_raster_cache']=dict(schema=1,radius=old['land_raster_cache']['radius'],source_sha256=digest,polygons=fills)
 return dict(provinces=len(fills),merged_fills=len(report['groups']),unchanged_fills_retained=True,method='Original guarded fill parts retained;no new padding'if report.get('retain_source_fill_parts')else'Exact union of existing guarded fills;no new padding')
def make_candidates():
 baseline=json.loads((ROOT/'BASELINE_V177.json').read_text(encoding='utf-8'));ref=json.loads((ROOT/'data/scenarios/density_history_1400.json').read_text(encoding='utf-8'));countries=json.loads((ROOT/'data/countries/wc_country_tags_1400.json').read_text(encoding='utf-8'));known={c['tag']for c in countries['countries']}
 for i,v in enumerate(ref['native']+ref['former_owners']):
  assert v['tag']not in known;rgb=colorsys.hsv_to_rgb((i*.61803398875+.13)%1,.45,.75)
  countries['countries'].append(dict(tag=v['tag'],name=v['name'],capital_name=v['seat'],capital_province='Inactive historical tag',capital_provinces={m:None for m in('world_1400','north_america','japan_1400')},capital_coordinates=[v['latitude'],v['longitude']],primary_culture=v['culture'],starting_ruler='Local leadership (representative)'if v in ref['native']else'Former dynasty;dormant historical core tag',continent='South America'if v['latitude']<0 else'North America'if v['longitude']<0 else'Europe'if v['longitude']<30 else'Asia',color='#%02x%02x%02x'%tuple(int(x*255)for x in rgb),historical_sources=[v['source']],historical_context=v.get('scope','Dormant former owner;last control '+str(v['last_control_year'])if 'last_control_year'in v else''),placeholder_banner=True))
 reports={};catalogs=None;masks=regional_masks()
 for c in countries['countries']:
  if c['tag']=='JAPA':c['capital_provinces']['world_1400']=None
 for m in('world_1400','north_america'):
  for f in('wc_world_map.txt','province_polygons.json'):
   rel=f'maps/{m}/{f}';assert hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()==baseline['sha256'][rel],rel
  d=MapDocument(ROOT/f'maps/{m}/wc_world_map.txt');d.countries=copy.deepcopy(countries)
  if catalogs:d.catalogs=copy.deepcopy(catalogs)
  ss={n:U([P(v).buffer(0)for v in rs])for n,rs in d.geometry['polygons'].items()};regions=classify(m,ss,masks)
  capital_repairs=[]
  if m=='world_1400':
   for tag,old_owner in [('AUST','BOHE'),('NAVA','CAST')]:
    country=next(c for c in d.countries['countries']if c['tag']==tag);old=country['capital_provinces'][m];x,y=country['capital_coordinates'][::-1];n,dist=point_location(d,ss,x,y);assert dist<1.5
    if old!=n:
     assert not any(c.get('capital_provinces',{}).get(m)==n for c in d.countries['countries']if c['tag']!=tag)
     set_owner(d.rows[old],old_owner);set_owner(d.rows[n],tag);country['capital_provinces'][m]=n;country['capital_province']=n;capital_repairs.append(dict(tag=tag,before=old,after=n,old_province_owner=old_owner,distance=dist))
  audit=audit_owners(d,ss,ref);native=add_native(d,ss,ref);cores=add_cores(d,ss,ref)
  for row in audit['scan']:row['owner']=d.rows[row['province']][4]
  report=consolidate(d,ss,regions);report.update(ownership_audit=audit,native=native,historical_cores=cores,capital_repairs=capital_repairs,region_of=regions,retain_source_fill_parts=m=='north_america')
  # Audit and provenance refer to source IDs as well as surviving aliases.
  out=STAGE/f'maps/{m}';out.mkdir(parents=True,exist_ok=True);(out/'wc_world_map.txt').write_text(d.text(),encoding='utf-8');dump(out/'province_polygons.json',d.geometry);countries=d.countries;catalogs=d.catalogs;reports[m]=report;print(m,report['counts'],flush=True)
 dump(STAGE/'countries.json',countries);dump(STAGE/'catalogs.json',catalogs);dump(STAGE/'report.json',reports)
def install():
 target=ROOT/'validation_current/density_history_v178.json';assert not target.exists(),'Already installed'
 reports=json.loads((STAGE/'report.json').read_text(encoding='utf-8'));countries=json.loads((STAGE/'countries.json').read_text(encoding='utf-8'));catalogs=json.loads((STAGE/'catalogs.json').read_text(encoding='utf-8'))
 baseline=json.loads((ROOT/'BASELINE_V177.json').read_text(encoding='utf-8'))
 for rel in ['data/countries/wc_country_tags_1400.json','data/scenarios/regions.json','data/scenarios/historical_demographics_1400.json',*[f'maps/{m}/{f}'for m in reports for f in('wc_world_map.txt','province_polygons.json')]]:
  assert hashlib.sha256((ROOT/rel).read_bytes()).hexdigest()==baseline['sha256'][rel],('Source changed since candidate',rel)
 from tools import build_render_outlines
 for m,report in reports.items():
  old=MapDocument(ROOT/f'maps/{m}/wc_world_map.txt');out=STAGE/f'maps/{m}';g=json.loads((out/'province_polygons.json').read_text(encoding='utf-8'));rows={r[0]:r for l in(out/'wc_world_map.txt').read_text(encoding='utf-8').splitlines()if'|'in l for r in[[s.strip()for s in l.split('|')]]}
  assert g['water_raster_cache']==old.geometry['water_raster_cache']
  report['land_raster_guard']=retained_fill_cache(g,old.geometry,report);dump(out/'province_polygons.json',g)
  prior=build_render_outlines.ROOT;build_render_outlines.ROOT=STAGE
  try:report['borders']=build_render_outlines.build(m)
  finally:build_render_outlines.ROOT=prior
  print(m,'baked',flush=True)
 # Nothing live is replaced until both bakes succeed.
 for m in reports:
  out=STAGE/f'maps/{m}'
  for f in('wc_world_map.txt','province_polygons.json'):
   content=(out/f).read_bytes()
   if f=='wc_world_map.txt':content=content.replace(b'v177 editor export',b'v178 editor export')
   (ROOT/f'maps/{m}/{f}').write_bytes(content)
 dump(ROOT/'data/countries/wc_country_tags_1400.json',countries)
 for name,data in catalogs.items():dump(ROOT/'data/scenarios'/name,data)
 # Keep classification and name metadata consistent across all maintained maps.
 types=json.loads((ROOT/'data/content/wc_connection_types.json').read_text(encoding='utf-8'));updated={}
 docs={m:MapDocument(ROOT/f'maps/{m}/wc_world_map.txt')for m in(*reports,'japan_1400')};live=set().union(*(set(d.rows)for d in docs.values()));pairs=set().union(*({'|'.join(sorted((n,q)))for n,r in d.rows.items()for q in filter(None,r[5].split(';'))}for d in docs.values()))
 for key,value in types.items():
  a,b=key.split('|')
  if key in pairs:updated[key]=value
  for m,report in reports.items():
   aa,bb=report['aliases'].get(a,a),report['aliases'].get(b,b);k='|'.join(sorted((aa,bb)))
   if aa!=bb and k in pairs:updated[k]='sea'if value=='sea'or updated.get(k)=='sea'else'land'
 dump(ROOT/'data/content/wc_connection_types.json',updated)
 p=ROOT/'data/content/wc_location_names.txt';lines=p.read_text(encoding='utf-8-sig').splitlines();removed=set().union(*(set(c['aliases'])for c in reports.values()))-live;p.write_text('\n'.join(l for l in lines if'|'not in l or l.split('|',1)[0].strip()not in removed)+'\n',encoding='utf-8')
 p=ROOT/'data/location_environment_audit.json';env=json.loads(p.read_text(encoding='utf-8'))
 for m,c in reports.items():
  for n in c['aliases']:env.get('scenarios',{}).get(m,{}).pop(n,None)
 dump(p,env)
 p=ROOT/'data/content/wc_map_registry.json';reg=json.loads(p.read_text(encoding='utf-8'))
 for v in reg['maps']:
  if v['id']in reports:v.update(province_count=reports[v['id']]['total'],land_province_count=reports[v['id']]['land'],description='v178regional20percentlandconsolidation,historicalownershipscreenand1390-1400cores')
  if v['id']=='world_1400':v['name']=f"World1400 - Edited baseline ({reports['world_1400']['land']}land provinces)"
 dump(p,reg)
 from PIL import Image,ImageDraw
 ref=json.loads((ROOT/'data/scenarios/density_history_1400.json').read_text(encoding='utf-8'));flags=json.loads((ROOT/'data/content/wc_flag_assets.json').read_text(encoding='utf-8'));known={c['tag']:c for c in countries['countries']}
 for v in ref['native']+ref['former_owners']:
  tag=v['tag'];p=ROOT/f'assets/flags/countries/{tag}.png';assert not p.exists();im=Image.new('RGB',(384,256),known[tag]['color']);draw=ImageDraw.Draw(im);draw.rectangle((18,18,365,237),outline='#e8dfbf',width=10);draw.regular_polygon((192,128,75),4,rotation=45,fill='#e8dfbf');draw.text((192,128),tag,anchor='mm',fill='#24292f',font_size=37);im.save(p);flags['countries'][tag]=dict(file=p.name,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),notes='Gameplay placeholder;not authenticated historical heraldry.')
 dump(ROOT/'data/content/wc_flag_assets.json',flags);dump(target,reports);print('v178 installed',flush=True)
if __name__=='__main__':install()if'--install'in sys.argv else make_candidates()
