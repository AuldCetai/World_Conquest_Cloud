"""Offline subpixel-aligned Arctic background crop; retain original master."""
from pathlib import Path
import sys,json,hashlib
r=Path(__file__).resolve().parents[1];sys.path.insert(0,str(r));s=r/'validation_current/regions_v194_candidate'
from PIL import Image
from core.background_pyramid import build_pyramid
Image.MAX_IMAGE_PIXELS=160000000
source=r/'assets/backgrounds/world_1400_testing_background.png';target=s/'assets/backgrounds/world_1400_testing_background_v194.png';target.parent.mkdir(parents=True,exist_ok=True)
with Image.open(source)as master:
 box=(0,73*master.height/1314,master.width,master.height);size=(master.width,round(1241*master.width/3000));crop=master.resize(size,Image.Resampling.LANCZOS,box=box);crop.save(target,compress_level=6);crop.close()
manifest=build_pyramid(target,target.parent/'tiles'/target.stem,(3000,1241));manifest.update(source_background_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),northern_crop=dict(canonical_y=73,source_box=box,source_logical_size=[3000,1314],output_logical_size=[3000,1241],resampling='LANCZOS, subpixel-aligned crop; no change to original master'))
(target.parent/'tiles'/target.stem/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
p=s/'data/regional_georeference.json';q=json.loads(p.read_text(encoding='utf-8'));q['background_sha256']['world_1400']=manifest['source_sha256'];p.write_text(json.dumps(q,indent=2),encoding='utf-8');print('Background complete',size)
