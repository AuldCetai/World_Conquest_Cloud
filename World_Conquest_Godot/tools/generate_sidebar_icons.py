"""Regenerate replaceable, detailed sidebar SVG assets. No runtime generation."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]/'assets/ui'
DEFS='''<defs>
<linearGradient id="sky" x2="0" y2="1"><stop stop-color="#92b9c9"/><stop offset="1" stop-color="#edf0da"/></linearGradient>
<linearGradient id="land" x2=".4" y2="1"><stop stop-color="#a6b766"/><stop offset="1" stop-color="#3f6b4d"/></linearGradient>
<linearGradient id="rock" x2=".8" y2="1"><stop stop-color="#d5d7cf"/><stop offset="1" stop-color="#596779"/></linearGradient>
<linearGradient id="gold" x2=".4" y2="1"><stop stop-color="#fff0ad"/><stop offset=".5" stop-color="#d9ad50"/><stop offset="1" stop-color="#9a692e"/></linearGradient>
<linearGradient id="water" x2=".2" y2="1"><stop stop-color="#78b8cf"/><stop offset="1" stop-color="#245674"/></linearGradient>
<linearGradient id="paper" x2=".7" y2="1"><stop stop-color="#f8edcf"/><stop offset="1" stop-color="#a99c83"/></linearGradient>
</defs>'''
def path(d,fill,stroke='#394c47',w=1.1):
 return f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{w}"/>'
def tree(x,y,s=1,pine=False):
 crown=(path('M0-22L-9-9H-5L-12 2H12L5-9H9Z','#42745c') if pine else '<path d="M-9-4C-19-9-11-17-6-16C-7-27 9-27 9-17C20-17 20-5 11-2C9 6-7 6-9-4Z" fill="#5b8c56" stroke="#344e3b"/>')
 return f'<g transform="translate({x} {y}) scale({s})">'+path('M-2 0H2V11H-2Z','#986a40')+crown+'</g>'
SUN='<circle cx="46" cy="19" r="8" fill="#f5d378" stroke="#d5a35b" stroke-width="1.3"/>'
CLOUD='<path d="M15 30C4 28 6 18 14 18C17 6 34 8 36 18C48 17 51 30 39 31Z" fill="#f2f1e4" stroke="#6e8b99" stroke-width="1.5"/>'
BASE='<rect x="5" y="5" width="54" height="54" rx="8" fill="url(#sky)"/>'+SUN
HILLS=path('M4 42Q17 22 32 36Q43 24 61 38V61H4Z','url(#land)')
WATER=path('M4 35Q19 30 33 37T61 35V61H4Z','url(#water)')+'<path d="M9 42q7-4 14 0m8 6q9-4 20 0M8 53q8-4 16 0" fill="none" stroke="#bcdfdf" stroke-width="1.5"/>'
MOUNTAINS=path('M4 55L23 14L34 32L43 22L61 55Z','url(#rock)')+path('M16 29L23 14L30 28L24 25L21 30Z','#f5f2e6')+path('M23 18L25 40L38 55H55L36 36L29 32Z','#6e7c86','none')
terrain={
 'plains':BASE+HILLS+path('M4 48Q24 39 60 47V61H4Z','#b0bc70')+path('M11 52l2-8 3 8m9-2 1-8 3 8m12 4 2-8 3 8','none','#52774b',1.8),
 'hills':BASE+HILLS+path('M4 55Q17 35 33 48Q45 35 61 52V61H4Z','#7f9957')+tree(49,43,.5),
 'mountains':BASE+MOUNTAINS,
 'highlands':BASE+MOUNTAINS+path('M3 53L13 34H34L46 48L61 45V62H3Z','#91876c')+path('M14 37L24 41L36 40M17 46L31 49','none','#c8c0a3'),
 'desert':BASE+path('M4 46Q21 27 38 41Q49 29 61 39V61H4Z','#e7c18a')+path('M4 54Q26 36 46 50L61 49V61H4Z','#bd8b55')+path('M9 55Q30 45 47 53','none','#f8dfaf',1.8),
 'marshland':BASE+WATER+path('M4 53Q20 44 31 51L40 61H4Z','#7c9c68')+path('M16 52V30m-4 14V35m9 12V32m26 17V34m5 17V30','none','#687641',2)+path('M14 30H18V38H14ZM19 32H23V40H19ZM50 30H54V37H50Z','#ad8452'),
 'savanna':BASE+path('M4 37Q24 31 61 39V61H4Z','#c7b76b')+tree(33,39,.8)+path('M22 24Q31 14 45 23Q44 29 25 29Z','#6e8854')+path('M9 51l2-8 3 8m35 3 2-8 3 8','none','#898448',1.8),
 'ocean':BASE+WATER+path('M5 48Q15 35 25 43T45 44T61 42','none','#d8eeee',2),
}
vegetation={
 'forest':BASE+HILLS+tree(19,43,.9,True)+tree(42,43,1,True)+tree(31,52,.9,True),
 'jungle':BASE+HILLS+tree(16,44,1)+tree(43,39,1)+tree(32,51,1.1)+path('M18 29Q22 45 16 51M43 24Q38 46 48 53','none','#a9be75',1.6),
 'grassland':terrain['plains']+path('M17 56Q9 37 17 31Q22 44 22 56M35 55Q31 35 39 28Q42 40 40 55','#8fa95b'),
 'sparse':BASE+HILLS+tree(37,44,.7)+path('M9 54l2-6 3 6m33 1 2-7 3 7','none','#8e945d',2),
 'shrubland':BASE+HILLS+tree(16,50,.46)+tree(42,49,.55)+tree(30,53,.4),
 'tundra':BASE+path('M4 40Q26 30 61 42V61H4Z','#b2b7a3')+path('M6 48Q18 39 28 46L36 44L25 51ZM38 53L45 47L57 49L52 55Z','#e5e9dd')+tree(47,39,.45,True),
 'wetland':terrain['marshland'],
 'none':BASE+path('M4 44L16 34L31 43L46 36L61 48V61H4Z','#b7a58c')+path('M17 52L22 44L32 46L36 54ZM42 50L46 43L52 48Z','url(#rock)'),
 'farmlands':BASE+path('M4 34H61V61H4Z','#afae5e')+path('M4 47L61 35V43L4 57Z','#d4c77b')+path('M5 35L59 57M18 34L61 50M5 43L43 60','none','#617a47',2)+path('M38 31V21H50V31Z','#c69864')+path('M35 22L44 14L54 22Z','#886449'),
}
weather={}
for name in ['mild','cool-rain','warm-rain','frost','snow','heavy-snow','heat','extreme-heat']:
 art=BASE
 if 'rain' in name:
  art+=CLOUD
  for x,y in [(15,38),(25,40),(35,38),(45,42)]:art+=path(f'M{x} {y}l-3 8','none','#4388b1',2.4)
  if name=='warm-rain':art+=path('M49 32V48','none','#cf9b4e',3)
 elif 'snow' in name or name=='frost':
  art+=CLOUD if name!='frost' else path('M7 43L20 34L32 41L57 36V60H7Z','#e5ece5')
  for x,y in [(17,43),(35,46),(47,39)]:art+=f'<path d="M{x-4} {y}h8m-4-4v8m-3-7 6 6m0-6-6 6" stroke="#e9ffff" stroke-width="1.7"/>'
  if name=='heavy-snow':art+=path('M4 56Q16 45 32 54Q44 44 61 55V61H4Z','#fafbf0')
 else:
  art+=path('M4 49Q29 36 61 49V61H4Z','#b7a264' if 'heat' in name else '#87a065')
  if 'heat' in name:
   art+='<circle cx="29" cy="27" r="14" fill="#edac47" stroke="#ffd77e" stroke-width="3"/>'
   art+=path('M13 44q-5 4 0 9t0 8m18-17q-5 4 0 9t0 8m17-17q-5 4 0 9t0 8','none','#f3d09a',2)
   if name=='extreme-heat':art+=path('M10 58L24 51L28 58L40 52L51 59','none','#735947',1.8)
  else:art+=CLOUD
 weather[name]=art
climate={}
for name in ['continental','highland','hot-desert','marine','polar','temperate','tropical']:
 art={'continental':terrain['plains']+tree(16,42,.6,True),'highland':terrain['mountains'], 'hot-desert':terrain['desert'],'marine':terrain['ocean'],'polar':vegetation['tundra'],'temperate':vegetation['forest'],'tropical':vegetation['jungle']}[name]
 art+='<circle cx="46" cy="46" r="12" fill="#b5d6cc" stroke="#b59b67" stroke-width="2"/><ellipse cx="46" cy="46" rx="5" ry="11" fill="none" stroke="#658e8d"/><path d="M35 46H57M37 40H55M37 52H55" stroke="#658e8d" fill="none"/>'
 climate[name]=art
stats={
 'power':path('M12 19L23 30L32 10L41 30L53 19L48 49H16Z','url(#gold)')+path('M16 49H48V55H16Z','#c6d3db')+'<circle cx="32" cy="38" r="5" fill="#ad4f42"/><circle cx="12" cy="17" r="3" fill="#f1d88d"/><circle cx="32" cy="8" r="3" fill="#f1d88d"/><circle cx="53" cy="17" r="3" fill="#f1d88d"/>',
 'loyalty':path('M11 10L32 5L53 10V32Q52 48 32 59Q12 48 11 32Z','url(#rock)')+path('M32 46L17 30C10 17 27 14 32 24C39 12 55 21 47 31Z','#a7484a')+path('M16 13L32 9L48 13','none','#eef3e3',2),
 'embellishment':path('M11 49L41 9L49 16L20 54L8 58Z','url(#gold)')+path('M42 8L49 3L60 13L52 21Z','url(#rock)')+path('M23 31L31 24L39 31L32 39Z','#bc5d70')+path('M5 18Q15 7 28 16L24 21L29 24Q13 30 5 18Z','#9dc3cc')+'<circle cx="15" cy="18" r="4" fill="#d5af53"/>',
 'wealth':path('M19 11L31 16L44 10L40 23H23Z','#b6834d')+path('M23 23Q-1 48 14 56H49Q65 44 40 23Z','url(#gold)')+path('M22 23H42','none','#73532e',3)+'<circle cx="32" cy="41" r="10" fill="#f8e6a1" stroke="#aa7c35"/><path d="M29 36H35V46H29Z" fill="#a17a3e"/>',
}
roads={}
for n,name in enumerate(['dirt','stone','post','highway']):
 art=path('M5 58L25 5H39L59 58Z',['#b79764','#8b979b','#8b979b','#919fa9'][n])
 art+=path('M5 58L25 5M39 5L59 58','none','#dfca8f',3)
 if n:art+=path('M16 30H48M12 42H52M8 53H56M22 15H42M30 7L28 30L34 42L30 58','none','#4e5962',1.6)
 if n>=2:art+=path('M6 36V8H20L26 14L20 20H7','url(#gold)')+path('M52 59V28H60V34H52','none','#6d492b',3)
 if n==3:art+=path('M16 10L21 16L32 6L43 16L48 10L45 24H19Z','url(#gold)')
 roads[name]=art
def write(folder,name,art):
 f=ROOT/folder/(name+'.svg');f.parent.mkdir(parents=True,exist_ok=True)
 frame='<rect x="1.5" y="1.5" width="61" height="61" rx="9" fill="url(#paper)" stroke="#69573f" stroke-width="2"/><rect x="3.5" y="3.5" width="57" height="57" rx="7" fill="none" stroke="#f8e9be"/>'
 svg='<svg xmlns="http://www.w3.org/2000/svg" width="192" height="192" viewBox="0 0 64 64"><title>'+name.replace('-',' ').title()+'</title>'+DEFS+frame+'<g stroke-linecap="round" stroke-linejoin="round">'+art+'</g></svg>\n'
 f.write_text(svg,encoding='utf-8')
def main():
 for kind,catalog in [('terrain',terrain),('vegetation',vegetation),('weather',weather),('climate',climate)]:
  for name,art in catalog.items():write('location_icons/'+kind,name,art)
 for name,art in stats.items():write('estate_stats',name,art)
 for name,art in roads.items():write('roads',name,art)
 print('Generated',sum(map(len,[terrain,vegetation,weather,climate,stats,roads])),'sidebar SVG assets')
if __name__=='__main__':
 main()
 from finish_png_assets import finish
 finish()
