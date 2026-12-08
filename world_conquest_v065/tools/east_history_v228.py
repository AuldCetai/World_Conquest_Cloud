"""Conservative1400 core review and high-ground screen for the staged east rebuild."""
import csv,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from core.map_editor_document import MapDocument
from tools.east_v228 import STAGE,MAP
from tools.geographic_borders_v166 import project
from tools.us_states_v186 import geometry,U,parts
from shapely.geometry import Point
from shapely.strtree import STRtree

def screen():
 report=json.loads((STAGE/'report.json').read_text());d=MapDocument(STAGE/f'maps/{MAP}/wc_world_map.txt');geoms={p:geometry(d.geometry['polygons'][p]) for p in report['selected_ids']};names=list(geoms);tree=STRtree(list(geoms.values()));samples={p:[] for p in names}
 with (ROOT/'data/scenarios/references/elevation_0_5_degree.csv').open() as f:
  reader=csv.reader(f);next(reader);next(reader)
  for lat,lon,h in reader:
   lat,lon,h=map(float,(lat,lon,h));lon=lon if lon<=180 else lon-360
   if not (45<lon<180 and 30<lat<85):continue
   pt=Point(project(MAP,lon,lat))
   for i in tree.query(pt,predicate='intersects'):samples[names[i]].append(h)
 result=[]
 ref=json.loads((ROOT/'data/regional_georeference.json').read_text())[MAP]
 for p,values in samples.items():
  if values and max(values)>2800:
   r=d.rows[p];lon=(float(r[2])*ref['x_scale']+ref['x_offset'])*360/3000-180;lat=90-(float(r[3])*ref['y_scale']+ref['y_offset'])*180/1620
   result.append(dict(province=p,owner=r[4],region=report['states'][p],lon=lon,lat=lat,area=geoms[p].area,maximum=max(values),above2500=sum(h>2500 for h in values)/len(values),samples=len(values)))
 (STAGE/'mountain_screen.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))

def barriers():
 report=json.loads((STAGE/'report.json').read_text());d=MapDocument(STAGE/f'maps/{MAP}/wc_world_map.txt')
 for name in d.catalogs:d.catalogs[name]=json.loads((STAGE/'data/scenarios'/name).read_text())
 screens={v['province']:v for v in json.loads((STAGE/'mountain_screen.json').read_text())};caps={c.get('capital_provinces',{}).get(MAP) for c in d.countries['countries']};hubs={h['province'] for h in d.catalogs['historical_markets.json']['maps'][MAP]};added=[]
 for p,range_name in [('WLD-001376','Dzungarian Alatau high massif'),('WLD-001377','Khangai high massif')]:
  sample=screens[p];assert sample['above2500']>=.5 and sample['maximum']>=3000
  assert p not in caps|hubs
  allowed={q for q,r in d.rows.items() if q!=p and r[1] not in ('Sea Zone','Ocean') and not json.loads(r[12]).get('impassable')}
  neighbors=set(d.rows[p][5].split(';'))&allowed;assert neighbors
  seen={min(neighbors)};todo=list(seen)
  while todo:
   for q in set(d.rows[todo.pop()][5].split(';'))&allowed-seen:seen.add(q);todo.append(q)
  assert neighbors<=seen,('Barrier severs existing travel network',p,neighbors-seen)
  r=d.rows[p];previous=r[4];r[4]='Neutral';r[6]='none';r[9]='{}';r[11]='{}';r[7]='Mountains';r[10]=json.dumps(dict(tag='Neutral',since_day=1),separators=(',',':'));props=json.loads(r[12]);props.update(impassable=True,uninhabited=True,mountain_range=range_name,source='v228 coarse0.5degree high-ground screen; not surveyed crest; alternate routes retained');r[12]=json.dumps(props,separators=(',',':'))
  r[5]=''
  for q,v in d.rows.items():v[5]=';'.join(n for n in filter(None,v[5].split(';')) if n!=p)
  d.catalogs['historical_markets.json'].setdefault('assignments',{}).setdefault(MAP,{})[p]=None
  added.append(dict(province=p,name=range_name,previous_owner=previous,elevation_screen=sample,alternate_land_routes_preserved=True))
 metadata=json.loads((STAGE/'data/content/wc_connection_types.json').read_text());metadata={k:v for k,v in metadata.items() if not {n for a in added for n in [a['province']]}&set(k.split('|'))};(STAGE/'data/content/wc_connection_types.json').write_text(json.dumps(metadata,separators=(',',':'))+'\n')
 d.validate();d.path.write_text(d.text(),encoding='utf-8')
 for name,v in d.catalogs.items():(STAGE/'data/scenarios'/name).write_text(json.dumps(v,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
 report['new_impassable']=added
 for region,budget in report['budgets'].items():budget['normal_after']=budget['after']-sum(report['states'][a['province']]==region for a in added)
 (STAGE/'report.json').write_text(json.dumps(report,indent=2));print('Added barriers',added)

def cores():
 from PIL import Image,ImageDraw
 report=json.loads((STAGE/'report.json').read_text());d=MapDocument(STAGE/f'maps/{MAP}/wc_world_map.txt');catalog=json.loads((ROOT/'data/countries/wc_country_tags_1400.json').read_text());flags=json.loads((ROOT/'data/content/wc_flag_assets.json').read_text());tag='GORY';assert not any(c['tag']==tag for c in catalog['countries'])
 ref=json.loads((ROOT/'data/regional_georeference.json').read_text())[MAP];ids=[]
 for p,r in d.rows.items():
  lat=90-(float(r[3])*ref['y_scale']+ref['y_offset'])*180/1620
  if r[4]=='KORE' and lat<40.5 and p in report['selected_regions']['Korea']:
   titles=json.loads(r[9]);titles[tag]=dict(since_day=1,expires_day=None);r[9]=json.dumps(titles,separators=(',',':'));ids.append(p)
 assert ids
 catalog['countries'].append(dict(tag=tag,name='Kingdom of Goryeo',short_name='Goryeo',primary_culture='Korean',starting_ruler='Historical revival tag',capital_name='Gaegyeong',capital_province=min(ids,key=lambda p:geometry(d.geometry['polygons'][p]).distance(Point(project(MAP,126.554,37.97)))),capital_provinces={MAP:None},continent='Asia',color='#8c627a',scenario_only=[MAP],nomadic=False,placeholder_banner=True,historical_reference_year=1392,historical_context='Core-only predecessor state ended1392. Coarse Korean heartland footprint, excluding Joseon northern frontier expansion. No starting ownership claim.',historical_sources=['https://www.metmuseum.org/fr/toah/ht/07/eak','https://contents.history.go.kr/resources/common/pdf/A%20History%20of%20Korea_The%20Understanding%20Korea%20Series.pdf']))
 im=Image.new('RGB',(384,256),'#8c627a');dr=ImageDraw.Draw(im);dr.rectangle((18,18,365,237),outline='#e8dfbf',width=10);dr.text((192,128),tag,anchor='mm',fill='#e8dfbf',font_size=37);folder=STAGE/'assets/flags/countries';folder.mkdir(parents=True,exist_ok=True);im.save(folder/'GORY.png');flags['countries'][tag]=dict(file='GORY.png',sha256=hashlib.sha256((folder/'GORY.png').read_bytes()).hexdigest(),notes='Gameplay placeholder, not authenticated historical heraldry.')
 for name,value in [('data/countries/wc_country_tags_1400.json',catalog),('data/content/wc_flag_assets.json',flags)]:
  path=STAGE/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
 d.countries=catalog;d.validate();d.path.write_text(d.text(),encoding='utf-8');report['added_historical_cores']={tag:ids};report['historical_review']='Retain existing Golden Horde/Moghulistan/Northern Yuan/Oirat/Joseon approximations; no anachronistic Kazakh Khanate or unsupported Siberian states. Goryeo1392 dormant heartland cores.';(STAGE/'report.json').write_text(json.dumps(report,indent=2));print('Added dormant Goryeo cores',ids)
if __name__=='__main__':screen() if '--screen' in sys.argv else barriers() if '--barriers' in sys.argv else cores()
