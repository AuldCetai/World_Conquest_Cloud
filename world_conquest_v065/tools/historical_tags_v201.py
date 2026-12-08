"""Explicit researched seat assignments, not a runtime ownership heuristic.
Existing coarse provinces represent local jurisdictions approximately. Older
cores are revival hooks, not a claim that these states survived until 1400.
"""
import sys,json,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from core.map_editor_document import MapDocument
from shapely.geometry import Point,Polygon
from shapely import union_all

IRAN='https://beckassets.blob.core.windows.net/product/readingsample/209547/9780521200943_excerpt_001.pdf'
CRUSADE='https://crusadesatlas.org/en'
ACTIVE=[
('KHND','Sultanate of Khandesh','Khandesh','Marathi','Thalner',74.95,21.07,'https://www.iranicaonline.org/articles/faruqi-dynasty/'),
('SAMA','Samma dynasty of Sindh','Sindh','Sindhi','Samui',67.92,24.75,'https://nihcr.edu.pk/Downloads/Dr_Sajid/Books_Sajid/IAHA-24%20Conference%20Papers%2C%20Vol.2-Complete.pdf'),
('AHOM','Ahom kingdom','Ahom','Tai Ahom','Charaideo',95.04,26.94,'https://ignca.gov.in/Asi_data/23307.pdf'),
('TRPU','Kingdom of Tripura','Tripura','Tripuri','Tripura',91.5,23.54,'https://namami.gov.in/sites/default/files/book_pdf/History-of-Tripura_0.pdf'),
('NPLM','Malla kingdom of Nepal','Nepal','Newar','Kathmandu',85.32,27.71,'https://pahar.in/pahar/Books%20and%20Articles/Nepal/1982%20Nepal%20Mandala--Cultural%20Study%20of%20Kathmandu%20Valley%20vol%201%20Text%20by%20Slusser%20s.pdf'),
('JAFF','Kingdom of Jaffna','Jaffna','Tamil','Jaffna',80.03,9.66,'https://www.metmuseum.org/toah/ht/07/sss.html'),
('GAMP','Kingdom of Gampola','Gampola','Sinhala','Gampola',80.57,7.16,'https://www.cambridge.org/core/journals/itinerario/article/circles-of-kings-and-right-of-the-port-maritime-violence-and-the-galactic-polity-in-14th-century-sri-lanka/855D4B5B8B8CA576B68262E6F51C00E3'),
('CALI','Zamorin of Calicut','Calicut','Malayali','Calicut',75.78,11.25,'https://ecostat.kerala.gov.in/storage/publications/1113.pdf'),
('COCH','Perumbadappu kingdom','Cochin','Malayali','Mahodayapuram',76.2,10.22,'https://ernakulam.nic.in/en/history/'),
('VENA','Kingdom of Venad','Venad','Malayali','Kollam',76.59,8.89,'https://censusindia.gov.in/nada/index.php/catalog/29304/download/32485/29196_1981_KOZ.pdf'),
('MRWR','Rathore kingdom of Marwar','Marwar','Rajasthani','Mandore',73.03,26.35,'https://www.egyankosh.ac.in/bitstream/123456789/68907/3/Unit-3.pdf'),
('DUNG','Kingdom of Dungarpur','Dungarpur','Rajasthani','Dungarpur',73.72,23.84,'https://hte.rajasthan.gov.in/GovernmentVeerbalaKalibaiGirlsCollegeDungarpur/16703'),
('BUND','Hada kingdom of Bundi','Bundi','Rajasthani','Bundi',75.64,25.44,'https://www.pib.gov.in/Pressreleaseshare.aspx?PRID=1667599&lang=2&reg=48'),
('SUKH','Kingdom of Sukhothai','Sukhothai','Thai','Phitsanulok',100.26,16.82,'https://cdn.angkordatabase.asia/libs/docs/BK_01_038ArtinThailand1991.pdf'),
('MMAO','Mong Mao polity','Mong Mao','Tai','Mong Mao',97.86,24.01,'https://en.wikipedia.org/wiki/Si_Hangfa'),
('CHLI','Cheli native chieftainship','Cheli','Tai Lue','Jinghong',100.8,22.,'https://kansai-u.repo.nii.ac.jp/record/2185/files/4-3_MASUDA.pdf'),
('AQQY','Aq Qoyunlu confederation','Aq Qoyunlu','Turkmen','Palu',39.92,38.69,'https://www.iranicaonline.org/articles/aq-qoyunlu-confederation/'),
('ARTM','Artuqids of Mardin','Mardin','Turkmen','Mardin',40.74,37.31,'https://www.cambridge.org/core/journals/bulletin-of-the-school-of-oriental-and-african-studies/article/handsome-prince-means-righteous-rule-the-aqquyunlu-occupation-of-mardin-by-hamza-b-qara-uthman-in-8351432-according-to-two-epigraphic-sources/6637564E78C8E39BDA6F91385A3D0C57'),
('ALOD','Kingdom of Alodia','Alodia','Nubian','Soba',32.68,15.52,'https://sudan.un.org/sites/default/files/2019-10/180520_WH%20sites%20Final%20en_0.pdf'),
('BRNE','Brunei polity','Brunei','Bruneian Malay','Kota Batu',114.99,4.88,'https://fass.ubd.edu.bn/staff/docs/BAH/revival.pdf')]
CORES=[
('SARB','Sarbadars','Persian','Sabzevar',57.68,36.21,1381,IRAN),
('KART','Kartid dynasty','Persian','Herat',62.2,34.35,1389,IRAN),
('CHOB','Chobanid dynasty','Mongol','Tabriz',46.29,38.08,1357,'https://www.iranicaonline.org/articles/chobanids-chupanids-pers/'),
('INJU','Inju dynasty','Persian','Shiraz',52.58,29.61,1357,'https://www.iranicaonline.org/articles/inju-dynasty/'),
('SHAB','Shabankara','Persian','Darab',54.55,28.75,1355,IRAN),
('ILKH','Ilkhanate','Mongol','Maragha',46.24,37.39,1335,IRAN),
('RUMS','Sultanate of Rum','Turkish','Konya',32.49,37.87,1308,'https://www.iranicaonline.org/articles/saljuqs/saljuqs-iii/'),
('DANI','Danishmendid principality','Turkish','Malatya',38.31,38.35,1178,'https://erenow.org/postclassical/crusades/256.php'),
('ERET','Eretnid principality','Turkish','Kayseri',35.48,38.72,1381,'https://psi424.cankaya.edu.tr/uploads/files/Agoston%20and%20Masters%2C%20Enc%20of%20Ott%20Empire.PDF'),
('CILI','Armenian kingdom of Cilicia','Armenian','Sis',35.82,37.44,1375,'https://historymuseum.am/en/map_content_type/the-armenian-kingdom-of-cilicia-1080-1375/'),
('LATE','Latin Empire','Frankish','Constantinople',28.98,41.01,1261,CRUSADE),
('THES','Kingdom of Thessalonica','Frankish','Thessalonica',22.94,40.64,1224,'https://www.cambridge.org/core/books/the-cambridge-history-of-the-byzantine-empire-c5001492/'),
('MALL','Kingdom of Mallorca','Catalan','Palma',2.65,39.57,1343,'https://www.academia.edu/112727542/The_Balearic_Islands_and_the_Crown_of_Aragon_1230_1400'),
('JERU','Kingdom of Jerusalem','Frankish','Jerusalem',35.23,31.78,1244,CRUSADE),
('TRPC','County of Tripoli','Frankish','Tripoli',35.84,34.44,1289,CRUSADE),
('ANTI','Principality of Antioch','Frankish','Antioch',36.16,36.2,1268,CRUSADE),
('PRIL','Kingdom of Prilep','South Slavic','Prilep',21.55,41.34,1395,'https://www.academia.edu/13173585/Feridun_M_Emecen_Defter_i_K%C3%B6hne_Pirlepe_K%C4%B1r%C3%A7ova_Kesiminin_En_Eski_Timar_Defteri'),
('VELB','Principality of Velbazhd','South Slavic','Velbazhd',22.69,42.28,1395,'https://www.noiazomai.net/xartes-makedonia.pdf'),
('DOBR','Despotate of Dobruja','Bulgarian','Kaliakra',28.34,43.43,1391,'https://www.academia.edu/42301277/_Demographic_and_Ethno_Religious_Change_in_15th_and_16th_Century_Ottoman_Dobrudja_NE_Balkans_and_the_Related_Impact_of_Migrations_'),
('ALMO','Almohad caliphate','Berber','Marrakesh',-7.98,31.63,1269,'https://www.metmuseum.org/fr/essays/the-art-of-the-almoravid-and-almohad-periods-ca-1062-1269')]

def main():
 from PIL import Image,ImageDraw
 d=MapDocument(ROOT/'maps/world_1400/wc_world_map.txt')
 shapes={p:union_all([Polygon(r) for r in rings]) for p,rings in d.geometry['polygons'].items() if d.rows[p][1] not in ('Sea Zone','Ocean')}
 # Same documented source projection as map authoring, without GIS imports.
 from tools.geographic_borders_v166 import project
 path=ROOT/'data/countries/wc_country_tags_1400.json';catalog=json.loads(path.read_text(encoding='utf-8'));known={c['tag'] for c in catalog['countries']}
 flags_path=ROOT/'data/content/wc_flag_assets.json';flags=json.loads(flags_path.read_text());audit=[];active_seats=set()
 for i,item in enumerate([*ACTIVE,*CORES]):
  active=i<len(ACTIVE)
  if active:tag,name,short,culture,seat,lon,lat,source=item;year=None
  else:tag,name,culture,seat,lon,lat,year,source=item;short=name
  assert tag not in known,tag
  point=Point(project('world_1400',lon,lat));p=min(shapes,key=lambda p:shapes[p].distance(point));distance=shapes[p].distance(point)
  assert distance<1.1,(tag,'No nearby land',distance,p)
  row=d.full_row(p);assert not any(json.loads(row[12]).get(k) for k in ('impassable','uninhabited')),(tag,p)
  if active:
   assert p not in active_seats,(tag,'Duplicate active seat',p)
   active_seats.add(p);previous=row[4];row[4]=tag;row[10]=json.dumps(dict(tag=tag,since_day=1))
  else:previous=row[4]
  cores=json.loads(row[9]);cores[tag]=dict(since_day=1,expires_day=None);row[9]=json.dumps(cores);d.rows[p]=row
  color='#%02x%02x%02x'%((i*47+75)%160+50,(i*71+31)%160+50,(i*29+91)%160+50)
  context='Approximate existing seat province; not an exact historical frontier. '+('Contemporary regional polity; local dependencies can differ from modern sovereign-state categories.' if active else 'Historical revival core; this polity is absent at game start. Seat last held approximately '+str(year)+'.')
  c=dict(tag=tag,name=name,short_name=short,primary_culture=culture,starting_ruler='Unknown',capital_name=seat,capital_province=p,capital_provinces={'world_1400':p if active else None},continent='Africa' if tag in ('ALOD','ALMO') else 'Europe' if tag in ('LATE','THES','MALL','PRIL','VELB','DOBR') else 'Asia',color=color,scenario_only=['world_1400'],nomadic=tag=='AQQY',historical_context=context,historical_sources=[source])
  if year:c['historical_last_owned_year']=year
  catalog['countries'].append(c);known.add(tag)
  image=Image.new('RGB',(384,256),color);draw=ImageDraw.Draw(image);draw.rectangle((18,18,365,237),outline='#e8dfbf',width=10);draw.regular_polygon((192,128,75),4,rotation=45,fill='#e8dfbf');draw.text((192,128),tag,anchor='mm',fill='#24292f',font_size=37)
  flag=ROOT/f'assets/flags/countries/{tag}.png';image.save(flag);flags['countries'][tag]=dict(file=flag.name,sha256=hashlib.sha256(flag.read_bytes()).hexdigest(),notes='Gameplay placeholder banner; not authenticated historical heraldry.')
  audit.append(dict(tag=tag,active=active,province=p,previous_owner=previous,owner=row[4],seat=seat,longitude=lon,latitude=lat,seat_distance_map_pixels=distance,last_owned_year=year,source=source,limits=context))
 d.countries=catalog;d.validate();d.path.write_text(d.text(),encoding='utf-8');path.write_text(json.dumps(catalog,indent=2,ensure_ascii=False)+'\n',encoding='utf-8');flags_path.write_text(json.dumps(flags,indent=2)+'\n')
 report=dict(release='v201',active_tags=20,core_only_tags=20,scope='World1400 existing seat provinces only. Not a worldwide historical certification.',core_policy='Older medieval revival candidates supplement existing recent-history cores. since_day is gameplay day1, not a historical date.',entries=audit)
 ref_path=ROOT/'data/countries/capital_reference_1400.json';ref=json.loads(ref_path.read_text(encoding='utf-8'))
 for entry in audit:
  ref['countries'][entry['tag']]=dict(latitude=entry['latitude'],longitude=entry['longitude'],modern_place=entry['seat'],historical_sources=[entry['source']],coordinate_source='Approximate historical seat; v201 existing province containment check.',review_status='Starting polity; approximate coarse province.' if entry['active'] else 'Historical revival seat only; no starting capital marker.',historical_last_owned_year=entry['last_owned_year'])
 ref_path.write_text(json.dumps(ref,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
 for entry in audit:
  caveats={'TRPU': 'Foundation chronology depends on royal chronicles versus numismatic evidence; approximate c1400 representation.', 'GAMP': 'Late14th-century Gampola court alongside competing Sri Lankan centres; approximate jurisdiction.', 'COCH': 'Uses Mahodayapuram, before the documented capital move to Kochi in1405.', 'SUKH': 'Sukhothai dynasty at Phitsanulok, later incorporated into Ayutthaya in1438.', 'MMAO': 'Tai polity under Ming pressure and shifting investiture.', 'CHLI': 'Local Ming-recognized native chieftainship; tribute and indirect rule are not direct provincial administration.', 'AQQY': 'Palu/Ergani winter-pasture district of the14th-century confederation. Coarse province also includes Amid, which only became its capital after1402; not an exact town-by-town frontier.', 'ILKH': 'Uses end of unified Ilkhanate1335, not later nominal pretenders.', 'MALL': 'Palma/island lost1343; dynastic kingdom continued to1349.', 'JERU': 'Jerusalem city lost1244; kingdom continued elsewhere until1291.', 'DOBR': 'Ottoman conquest chronology disputed; c1390-1391 convention for this revival core, not exact cadastral date.'}
  if entry['tag'] in caveats:entry['historical_caveat']=caveats[entry['tag']]
 report['dependency_limits']='Historical tribute/dependency is documented, not converted to new subject mechanics in this data pass. Starting jurisdictions are approximate.'
 (ROOT/'data/scenarios/historical_tags_v201.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
