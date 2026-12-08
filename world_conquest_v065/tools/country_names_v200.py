"""One-time authored short names; runtime never strips formal titles."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
# Explicit overrides for polity names whose short form differs beyond a title.
OVERRIDES=dict(AUST='Austria',SAXO='Saxony',TEUT='Teutonic Order',BYZA='Byzantium',SERB='Serbia',MOSC='Muscovy',NOVG='Novgorod',CRIM='Crimean Tatars',MARI='Marinids',TUNI='Hafsids',EGYP='Mamluks',SONG='Songhai',ETHI='Ethiopia',MUTP='Great Zimbabwe',SWAH='Kilwa',TIMU='Timurids',DELH='Delhi',BENG='Bengal',VIJA='Vijayanagara',BAHM='Bahmanis',AYUT='Ayutthaya',KHMR='Khmer',MING='Ming',KORE='Joseon',JAPA='Ashikaga',RYUK='Ryukyu',AZTE='Tenochtitlan',MAYA='Mayapan',TARA='Purépecha',MISS='Mississippians',HAUD='Haudenosaunee',INCA='Inca',CHIM='Chimú',MUIS='Muisca',SWIZ='Switzerland',EFRI='East Frisia',JASH='Ashikaga',JKAM='Kamakura',JAIN='Ainu',OTTO='Ottomans',RAGU='Ragusa',TRIP='Tripoli',SHIR='Shirvan',JALA='Jalayirids',ARTA='Arta',THEB='Thebes',NAXO='Naxos',RHOD='Hospitallers',GATL='Lesbos',CAND='Candar',DULK='Dulkadir',RAMA='Ramazan',GUJR='Gujarat',MLWA='Malwa',DAVI='Dai Viet',RASY='Rasulids',OMAN='Oman',OIRA='Oirats',GANG='Odisha',JOLF='Jolof',KICH='Kiche',MNDV='Moundville',ACOM='Acoma',HOPI='Hopi',ZUNI='Zuni',SPIR='Spiro',ETOW='Etowah',CHAC='Chachapoya',TAIN='Taino',BURH='Kadi Burhan al-Din',MUZF='Muzaffarids',TARN='Tarnovo',VIDI='Vidin')
# Author-time transformation only; written values are explicit moddable fields.
PREFIXES=('Free Imperial City of ','Grand Duchy of ','Prince-Bishopric of ','Archbishopric of ','Electorate of ','Electoral ','Landgraviate of ','Margraviate of ','Principalities of ','Principality of ','Kingdom of ','Crown of ','Duchies of ','Duchy of ','Republic of ','Lordship of ','County of ','City of ','Commune of ','Empire of ','Despotate of ','Emirate of ','Sharifate of ','Sultanate of ')
SUFFIXES=(' shogunate',' clan',' Sultanate',' Kingdom',' Empire',' confederacy',' Confederation')
def main():
 for name in ('wc_country_tags_1400.json','wc_japan_clans_1400.json'):
  p=ROOT/'data/countries'/name;data=json.loads(p.read_text(encoding='utf-8'))
  for c in data['countries']:
   text=c['name']
   for prefix in PREFIXES:
    if text.startswith(prefix):text=text[len(prefix):];break
   for suffix in SUFFIXES:
    if text.endswith(suffix):text=text[:-len(suffix)];break
   c['short_name']=OVERRIDES.get(c['tag'],text)
  p.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
if __name__=='__main__':main()
