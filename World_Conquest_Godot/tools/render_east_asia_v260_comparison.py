"""Offline data comparison figures using actual retained province polygons."""
from pathlib import Path
from PIL import Image,ImageDraw
import json,sys,hashlib
from prepare_campaign_previews import add_regions,world_rect
ROOT=Path(__file__).resolve().parents[1]
before=Path(sys.argv[1]);out=Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True)
def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
base=load(ROOT/'data/scenarios/japan_1400/polygons.json')['polygons']
def color(key):return tuple(60+x%150 for x in hashlib.sha256(key.encode()).digest()[:3])
for suffix,path in [('before',before/'campaign_ming.json'),('after',ROOT/'data/scenarios/japan_1400/campaign_ming.json')]:
 w=load(path);geometry=dict(base);add_regions(w,geometry);left,top,width,height=world_rect(w);scale=min(1600/width,1050/height)
 for mode in ['areas','cultures']:
  image=Image.new('RGB',(1600,1120),'#142a36');pen=ImageDraw.Draw(image);keys=set()
  for k,p in w['provinces'].items():
   if p.get('region_pack') not in ['ming','korea'] or p.get('water'):continue
   shares=p.get('demographics',{}).get('cultures',{});key=p.get('area','') if mode=='areas' else max(shares,key=shares.get) if shares else 'Unspecified'
   keys.add(key);ink=color(key)
   for ring in geometry.get(k,[]):pen.polygon([((x-left)*scale,35+(y-top)*scale) for x,y in ring],fill=ink,outline='#253e43')
  pen.text((12,10),f'East Asia: {mode.title()} / {suffix.upper()} - actual province polygons, offline data view',fill='white')
  if mode=='cultures':
   for i,key in enumerate(sorted(keys)):
    x=12+(i%7)*225;y=1060+(i//7)*18;pen.rectangle((x,y,x+12,y+12),fill=color(key));pen.text((x+18,y),key,fill='white')
  else:pen.text((12,1070),f'{len(keys)} Areas; province IDs and geometry unchanged.',fill='white')
  image.save(out/(mode+'_'+suffix+'.png'))
print('Saved four offline comparison figures',out)
