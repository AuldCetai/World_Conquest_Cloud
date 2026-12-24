"""Regenerate editable SVG environment badges in the existing parchment style."""
from pathlib import Path
import json
from html import escape
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'Assets/ui/location_icons'
def token(value):return value.lower().replace(' ','-')
mountain='<path d="M4 23 14 7 24 23Z" fill="#8b8b83"/><path d="m9 15 5-8 5 8-5-3Z" fill="#f2eee0"/>'
hill='<path d="M3 23Q12 4 22 23M13 23Q22 10 29 23" fill="#919875"/>'
water='<path d="M4 18q4-3 8 0t8 0t8 0M4 23q4-3 8 0t8 0t8 0" fill="none" stroke="#527c8c" stroke-width="2"/>'
grass='<path d="m6 24 1-7 3 6 2-12 3 12 3-8 2 9 3-12 2 12" stroke="#617f46" stroke-width="2" fill="none"/>'
tree='<path d="M12 25V14" stroke="#7b5d3e" stroke-width="3"/><path d="m4 18 8-13 8 13Z" fill="#57774e"/><path d="M23 25V16" stroke="#7b5d3e" stroke-width="2"/><path d="m18 19 5-10 5 10Z" fill="#7f975b"/>'
sun='<circle cx="16" cy="13" r="5" fill="#c79b42"/><path d="M16 3V6M16 20V23M6 13H3M26 13H29M7 4l3 3M22 19l3 3M25 4l-3 3M10 19l-3 3" stroke="#a77f37" stroke-width="1.7"/>'
snow='<path d="M16 5V27M6 10l20 12M6 22 26 10M12 7l4 4 4-4M12 25l4-4 4 4" fill="none" stroke="#5d8195" stroke-width="2"/>'
cloud='<path d="M6 19C0 16 6 9 11 12C13 4 24 7 23 13C30 10 31 21 24 21H8Z" fill="#929eaa"/>'
rain=cloud+'<path d="m10 23-2 4m9-4-2 4m9-4-2 4" stroke="#4f8198" stroke-width="2"/>'
dunes='<path d="M3 20Q11 11 19 20Q24 14 29 20V26H3Z" fill="#c6a264"/><path d="M3 24Q15 16 29 24" stroke="#997f4f" fill="none"/>'
field='<path d="M4 24V10L27 8V24Z" fill="#bca65f"/><path d="m6 11 19 11M5 16l13 8m-1-14 9 6" stroke="#e9d99d" stroke-width="2"/>'
raw={'terrain':{'Plains':grass,'Hills':hill,'Highlands':hill+mountain,'Mountains':mountain,'Desert':dunes,'Marshland':water+grass,'Savanna':grass+'<circle cx="24" cy="8" r="4" fill="#c9a14e"/>','Ocean':water},'vegetation':{'Grassland':grass,'Forest':tree,'Jungle':tree+'<path d="M6 7Q28 1 27 25" fill="none" stroke="#365d42" stroke-width="3"/>','Farmlands':field,'Shrubland':hill+grass,'Sparse':dunes+grass,'Tundra':snow+hill,'Wetland':water+grass,'None':'<path d="M4 23H28" stroke="#99876b" stroke-width="2"/>'},'weather':{'Heavy snow':cloud+snow,'Snow':snow,'Frost':snow+'<path d="M4 27H28" stroke="#7da3ae"/>','Cool rain':rain,'Mild':sun+cloud,'Warm rain':sun+rain,'Heat':sun,'Extreme heat':sun+'<path d="M4 26q4-5 8 0t8 0t8 0" stroke="#b25539" fill="none" stroke-width="2"/>'},'climate':{'Polar':snow,'Continental':tree+snow,'Temperate':grass+sun,'Tropical':tree+rain,'Hot desert':sun+dunes,'Highland':mountain,'Marine':water+cloud}}
for kind,items in raw.items():
 folder=BASE/kind;folder.mkdir(parents=True,exist_ok=True)
 for name,glyph in items.items():
  (folder/(token(name)+'.svg')).write_text('<svg xmlns="http://www.w3.org/2000/svg" width="96" height="96" viewBox="0 0 32 32"><title>'+escape(name)+'</title><defs><linearGradient id="paper" x2="0.7" y2="1"><stop stop-color="#fbf4df"/><stop offset="1" stop-color="#b5a58b"/></linearGradient><radialGradient id="light"><stop stop-color="#ffffff" stop-opacity=".36"/><stop offset="1" stop-color="#ffffff" stop-opacity="0"/></radialGradient></defs><rect x="1" y="1" width="30" height="30" rx="5" fill="url(#paper)" stroke="#655b4a" stroke-width="1.2"/><rect x="2.3" y="2.3" width="27.4" height="27.4" rx="4" fill="none" stroke="#fff7e2" stroke-width=".6"/><path d="M4 26Q16 22 28 26" stroke="#786c54" stroke-opacity=".25" fill="none"/>'+'<g stroke-linejoin="round" stroke-linecap="round">'+glyph+'</g><circle cx="10" cy="8" r="16" fill="url(#light)"/></svg>\n',encoding='utf-8')
print('Generated',sum(map(len,raw.values())),'separate SVG badges')

from finish_png_assets import finish
finish()
