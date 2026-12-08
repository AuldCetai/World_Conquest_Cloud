import hashlib,json,sys,zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.release_packaging import include_release_file
root=Path('.').resolve()
ui=json.loads((root/'validation_current/native_areas_markets_v203_world_1400.json').read_text());assert not ui['errors'] and ui['embedded_startup_checked']
p=root/'MOVING_OVERLAYS_V203.txt';p.write_text(p.read_text(encoding='utf-8')+'\nActual embedded World game startup and live snapshots across Political, Connections, Ownership, Markets, Areas, Regions, Trade goods, Religious and Terrain modes passed without callback errors. Automated native check; not manual play.\n',encoding='utf-8')
b=json.loads((root/'BASELINE_V202.json').read_text());b.update(release='v203',archive='World_Conquest_v203.zip',moving_overlay_report='MOVING_OVERLAYS_V203.txt')
for n in b['sha256']:
 if (root/n).is_file():b['sha256'][n]=hashlib.sha256((root/n).read_bytes()).hexdigest()
b['authoring_sha256']={n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in b['authoring_sha256'] if (root/n).is_file()}
(root/'BASELINE_V203.json').write_text(json.dumps(b,indent=2)+'\n')
files=sorted(p for p in root.rglob('*') if include_release_file(p,root));target=root.parent/'World_Conquest_v203.zip'
with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=7) as z:
 for p in files:z.write(p,'World_Conquest_v203/'+p.relative_to(root).as_posix())
with zipfile.ZipFile(target) as z:
 assert z.testzip() is None
 for p in files:assert hashlib.sha256(z.read('World_Conquest_v203/'+p.relative_to(root).as_posix())).digest()==hashlib.sha256(p.read_bytes()).digest()
h=hashlib.sha256(target.read_bytes()).hexdigest();target.with_suffix('.zip.sha256').write_text(h+'  '+target.name+'\n')
r=dict(release='v203',files=len(files),bytes=target.stat().st_size,sha256=h,crc_verified=True,all_file_hashes_verified=True,legacy_excluded=True)
(root/'validation_current/package_v203.json').write_text(json.dumps(r,indent=2));print(r)
