"""Offline organic regional rebuild; historical fronts and water stay fixed."""
import copy,json,sys,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.us_states_v186 import author,projected,geometry,Point,U,dump,MapDocument
from shapely.geometry import shape
import shapefile
STAGE=ROOT/'validation_current/regions_v187_candidate'
SOURCE=ROOT/'data/scenarios/references/natural_earth_countries_v187.zip'

def selection(d):
 countries={sr.record.as_dict()['ADMIN']:projected(d.map_id,shape(sr.shape.__geo_interface__)) for sr in shapefile.Reader(str(SOURCE)).iterShapeRecords()}
 # Exclude international inland borders from Brazil's coastline reference.
 brazil=countries['Brazil'];near=brazil.buffer(1);foreign=U([g for k,g in countries.items()if k!='Brazil'and g.intersects(near)])
 coast=brazil.boundary.difference(foreign.buffer(.15))
 domains={'China':countries['China'],'India':countries['India'],'Coastal Brazil':brazil.intersection(coast.buffer(20.))}
 selected={};shapes={}
 for n,r in d.rows.items():
  if r[1]in('Sea Zone','Ocean')or any(json.loads(r[12]).get(k)for k in('impassable','uninhabited')):continue
  p=Point(*map(int,r[2:4]))
  for region,domain in domains.items():
   if domain.covers(p):selected[n]=region;shapes[n]=geometry(d.geometry['polygons'][n]);break
 zones={k:U([shapes[n]for n,v in selected.items()if v==k])for k in domains}
 return selected,zones

def stage():
 assert not STAGE.exists(),'Candidate exists; do not overwrite reviewable work'
 d=MapDocument(ROOT/'maps/world_1400/wc_world_map.txt');selected,zones=selection(d)
 print('Regional selection',{k:list(selected.values()).count(k)for k in zones},flush=True)
 report=author(d,(set(selected),zones),prefix='Organic187',density=.8)
 report.pop('coastal_extension',None);report.pop('district_of_columbia',None)
 report.update(source_url='https://www.naturalearthdata.com/downloads/10m-cultural-vectors/10m-admin-0-countries/',source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),regional_selection=selected,scope='Whole source provinces selected by modern China/India centres and approximately250km Brazil coastal belt; historical owner/controller fronts fixed; modern borders guide scope only')
 export_candidate(d,report,STAGE,'v187')

def export_candidate(d,report,stage,release):
 out=stage/'maps/world_1400';dump(out/'province_polygons.json',d.geometry);(out/'wc_world_map.txt').write_text(d.text(),encoding='utf-8')
 for name,data in d.catalogs.items():dump(stage/'data/scenarios'/name,data)
 dump(stage/'data/countries/wc_country_tags_1400.json',d.countries)
 metadata=json.loads((ROOT/'data/content/wc_connection_types.json').read_text(encoding='utf-8'));remapped={}
 for key,value in metadata.items():
  target=report['mapped_edges'].get(key,key)
  if remapped.get(target)!='sea':remapped[target]=value
 remapped.update(report.get('restored_island_links',{}))
 dump(stage/'data/content/wc_connection_types.json',remapped)
 from tools import build_render_outlines
 prior=build_render_outlines.ROOT;build_render_outlines.ROOT=stage
 try:report['borders']=build_render_outlines.build('world_1400')
 finally:build_render_outlines.ROOT=prior
 dump(stage/'report.json',dict(release=release,maps=[report]))
 print('Complete',report['before'],report['after'],report['area_error'],flush=True)

if __name__=='__main__':stage()
