"""Researched Russian princely seat cores; no ownership or geometry edits."""
import sys,json,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from core.map_editor_document import MapDocument
from tools.geographic_borders_v166 import project
from tools.us_states_v186 import geometry
from shapely.geometry import Point
from PIL import Image,ImageDraw
R='https://www.rostmuseum.ru/upload/iblock/be5/be5419e71dd90a6cd644b99210b466d8.pdf'
G='https://a-nevsky.ru/library/ot-zemel-k-velikim-knyazheniyam-primisli-russkih-knyazey10.html'
ENTRIES=[('YARO','Yaroslavl',39.89,57.63,'https://whc.unesco.org/en/list/1170/',1463),('ROST','Rostov',39.42,57.19,R,1474),('SUZD','Suzdal–Nizhny Novgorod',44.,56.33,'https://www.nnov.ec/en/Nizhny_Novgorod_Principality',1392),('BELO','Belozero',37.79,60.03,G,1389),('UGLI','Uglich',38.32,57.53,G,1389),('GALI','Galich',42.35,58.38,G,1389)]
def main():
 d=MapDocument(ROOT/'maps/world_1400/wc_world_map.txt');catalog=d.countries;known={c['tag'] for c in catalog['countries']};flags=json.loads((ROOT/'data/content/wc_flag_assets.json').read_text(encoding='utf-8'));shapes={p:geometry(d.geometry['polygons'][p]) for p,r in d.rows.items() if r[1] not in ('Sea Zone','Ocean') and not json.loads(r[12]).get('impassable')};audit=[]
 for i,(tag,name,lon,lat,url,year) in enumerate(ENTRIES):
  assert tag not in known,tag
  point=Point(project('world_1400',lon,lat));p=min(shapes,key=lambda p:shapes[p].distance(point));distance=shapes[p].distance(point);assert distance<4,(tag,distance)
  r=d.rows[p];cores=json.loads(r[9]);cores[tag]=dict(since_day=1,expires_day=None);r[9]=json.dumps(cores,separators=(',',':'))
  color='#%02x%02x%02x'%(90+i*17,115+i*11,160-i*13)
  catalog['countries'].append(dict(tag=tag,name='Principality of '+name+(' (Kostroma)' if tag=='GALI' else ''),short_name=name,primary_culture='Russian',starting_ruler='Historical princely core tag',capital_name='Nizhny Novgorod' if tag=='SUZD' else name,capital_province=p,capital_provinces={'world_1400':None},continent='Europe',color=color,scenario_only=['world_1400'],nomadic=False,placeholder_banner=True,historical_sources=[url],historical_context='Core-only seat approximation; no starting ownership assigned. Historical dependencies and exact borders are not simulated by this core.',historical_reference_year=year))
  im=Image.new('RGB',(384,256),color);dr=ImageDraw.Draw(im);dr.rectangle((18,18,365,237),outline='#e8dfbf',width=10);dr.text((192,128),tag,anchor='mm',fill='#e8dfbf',font_size=37);f=ROOT/f'assets/flags/countries/{tag}.png';im.save(f);flags['countries'][tag]=dict(file=f.name,sha256=hashlib.sha256(f.read_bytes()).hexdigest(),notes='Gameplay placeholder, not authenticated historical heraldry.')
  audit.append(dict(tag=tag,name=name,province=p,previous_owner=r[4],longitude=lon,latitude=lat,distance=distance,source=url,core_only=True,reference_year=year));known.add(tag)
 d.validate();d.path.write_text(d.text(),encoding='utf-8');(ROOT/'data/countries/wc_country_tags_1400.json').write_text(json.dumps(catalog,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8');(ROOT/'data/content/wc_flag_assets.json').write_text(json.dumps(flags,indent=2)+'\n',encoding='utf-8');(ROOT/'validation_current/russian_cores_v226.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print(audit)
if __name__=='__main__':main()
