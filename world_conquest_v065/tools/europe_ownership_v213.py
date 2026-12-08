"""Explicit neutral-only Europe authoring; no geometry or province-ID edits.

Albania/Croatia are labelled regional abstractions because the existing coastal
polygons span several contemporary jurisdictions. No unified1400 Albania implied.
"""
import json,sys,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.neutral_ownership_v205 import main as author
SOURCES={
 'albania':'https://iris.unive.it/retrieve/e4239ddc-8e23-7180-e053-3705fe0a3322/Acta_Histriae_2017_25_2_219-456.pdf',
 'kruje':'https://kruja.gov.al/wp-content/uploads/2017/01/Relacioni-i-Planit-t%C3%AB-Zhvillimit-Territorial-Aneksi-Bashkia-Kruj%C3%AB.pdf',
 'croatia':'https://www.enciklopedija.hr/clanak/senj',
 'frankapan':'https://hbl.lzmk.hr/clanak/frankapan-nikola-iv',
 'rijeka':'https://hrcak.srce.hr/file/261798',
 'aquileia':'https://istra.lzmk.hr/clanak/akvilejski-patrijarhat',
 'cammin':'https://www.koszalin.pl/pl/page/historia-koszalina-do-1945-roku',
 'livonia':'https://www.narvamuuseum.ee/en/muuseum/meie-ajalugu/',
 'ohrid':'https://islamansiklopedisi.org.tr/ohri',
 'moldavia':'https://moldova650.asm.md/node/25',
}
GROUPS=[
 ('ALBA','albania',['WLD-002672'],'Albanian lordships regional gameplay aggregate. This single existing coastal polygon contains Kruje, Durres, Shkoder, Lezhe and Berat, divided among local lords, Venetian ports and Ottoman authority around1400. Replace uncolonized status without inventing a unified kingdom or backdating the1444 League of Lezhe. Exact internal jurisdictions cannot be represented without a separate geometry redesign.'),
 ('CROA','croatia',['WLD-000652'],'Croatian coastal lordships represented by the Krk/Senj-Vinodol sphere of the counts of Krk, later called Frankapan. Regional aggregate under the Hungarian-Croatian crown, not a new independent historical kingdom. Existing polygon also includes Walsee Rijeka (1399-1465) and mixed Dalmatian jurisdictions; those enclaves remain an explicit coarse-map limitation. No existing Hungarian or Bosnian owners replaced.'),
 ('AQUI','aquileia',['WLD-002609'],'Patriarchal Friuli at Cividale before Venetian conquest in1419-1420. Cividale is an owned seat proxy because actual Udine/Aquileia falls in an existing Venice-owned polygon; no Venice province is overwritten.'),
 ('CAMM','cammin',['WLD-003301'],'Koszalin/Coslin in the territorial dominium of the bishops of Kamien/Cammin, not uncolonized Pomerania. Koszalin is a local owned seat proxy, not the cathedral city of Kamien. Rural overlap with Pomeranian ducal jurisdictions is abstracted.'),
 ('LIVO','livonia',['WLD-000784'],'Narva frontier administration of the Livonian branch of the Teutonic Order after the1346-1347 transfer from Denmark. Existing province can straddle the Narva frontier; no claim of precise medieval border alignment, and no existing Teutonic ownership transferred.'),
 ('OTTO','ohrid',['WLD-002359'],'Ohrid/Struga-Macedonian district following Ottoman annexation in1395 after Marko died at Rovine. Assign existing neutral Macedonian province, not a later autonomous Albanian state.'),
 ('MOLD','moldavia',['WLD-000669'],'Lower Moldavian/Galati district, approximating the principality reaching the sea by Roman I1392. Modern county boundaries and the later Ottoman conquests are not backdated.'),
]
NEW_TAGS=[
 ('ALBA','Albanian lordships','Albania','Albanian','Kruje (regional seat proxy)','WLD-002672',19.7928,41.509,'#a84239','albania',GROUPS[0][3]),
 ('CROA','Croatian coastal lordships','Croatia','Croatian','Krk','WLD-000652',14.575,45.025,'#d7d1c4','croatia',GROUPS[1][3]),
 ('AQUI','Patriarchate of Aquileia','Aquileia','Italian','Cividale (owned seat proxy)','WLD-002609',13.43,46.09,'#4b72ae','aquileia',GROUPS[2][3]),
 ('CAMM','Prince-Bishopric of Cammin','Cammin','German','Koszalin (owned seat proxy)','WLD-003301',16.172,54.194,'#bb635e','cammin',GROUPS[3][3]),
 ('LIVO','Livonian Order','Livonia','German','Narva (local seat proxy)','WLD-000784',28.19,59.377,'#a9b1bd','livonia',GROUPS[4][3]),
]

def banners():
    """Clean high-resolution identification banners, explicitly not authenticated1400 flags."""
    from PIL import Image,ImageDraw
    catalog_path=ROOT/'data/content/wc_flag_assets.json';catalog=json.loads(catalog_path.read_text(encoding='utf-8'))
    for tag,*_ in NEW_TAGS:
        im=Image.new('RGB',(768,512),'#f3eee2');d=ImageDraw.Draw(im)
        if tag=='CROA':
            for y in range(5):
                for x in range(5):d.rectangle((224+x*64,96+y*64,224+(x+1)*64,96+(y+1)*64),fill='#b92e35' if (x+y)%2==0 else '#f6f0e6')
        elif tag in ('ALBA','AQUI'):
            im.paste('#ae2c32' if tag=='ALBA' else '#305b99',(0,0,768,512));d=ImageDraw.Draw(im);color='#15181c' if tag=='ALBA' else '#edca67'
            d.ellipse((348,164,420,350),fill=color)
            for side in (-1,1):
                pts=[(384,280),(384+side*190,105),(384+side*170,255),(384+side*110,305),(384+side*46,280)]
                d.polygon(pts,fill=color)
                d.ellipse((384+side*20-30,113,384+side*20+30,174),fill=color)
                d.polygon([(384+side*38,124),(384+side*90,146),(384+side*38,153)],fill=color)
                d.polygon([(384,315),(384+side*78,405),(384+side*12,375)],fill=color)
        elif tag=='LIVO':
            d.rectangle((323,0,445,512),fill='#171b20');d.rectangle((0,195,768,317),fill='#171b20')
        else:
            im.paste('#9e343a',(0,0,768,512));d=ImageDraw.Draw(im)
            d.rectangle((360,136,408,424),fill='#e4c77e');d.arc((300,60,468,224),180,465,fill='#e4c77e',width=38)
        path=ROOT/f'assets/flags/countries/{tag}.png';im.resize((384,256),Image.Resampling.LANCZOS).save(path)
        catalog['countries'][tag]=dict(file=path.name,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),notes='Stylized identification banner; not authenticated1400 heraldry. ALBA/CROA use conventional later national motifs for recognition; no claim they were flags of a unified1400 state.')
    catalog_path.write_text(json.dumps(catalog,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def main():
    author(release='v213',groups=GROUPS,sources=SOURCES,new_tags=NEW_TAGS,
        scope='Neutral-only European starting ownership; five new regional/territorial tags and two existing owners. Geometry and existing ownership unchanged.',
        tag_details={tag:dict(continent='Europe',starting_ruler='Nikola IV of Krk' if tag=='CROA' else 'Antonio I Caetani' if tag=='AQUI' else 'Unknown') for tag,*_ in NEW_TAGS},
        deferred=['No blanket settlement of northern Russia/Sami lands or steppe tributary zones.',
            'Southern Sardinia includes Aragonese Cagliari; Arborea court province already has an owner. Defer instead of putting the Aragonese city under Arborea.',
            'Pec/Rozaje, Podolia and Dniester frontier cells need finer evidence; no nearest-tag expansion.',
            'Albanian and Croatian coastal jurisdictions require later geometry work for exact partitions. Regional tags are explicitly aggregates, not reconstructed sovereign states.',
            'No new initial subject contracts: shared crowns, overlapping feudal and Ottoman suzerainties are described, not equated to the existing fiscal-vassal mechanic.'])
    if '--apply' in sys.argv:banners()
if __name__=='__main__':main()
