"""Rebuild optional maintained-map atlas accents; preserve all original assets."""
import sys,json,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from core.map_data import read_map_records,read_location_environments
from core.atlas_relief import build_relief
for scenario in ('world_1401_1350','japan_1400'):
    folder=ROOT/'maps'/scenario;map_path=folder/'wc_world_map.txt';geo_path=folder/'province_polygons.json'
    width,height,rows=read_map_records(map_path)
    geometry=json.loads(geo_path.read_text())['polygons'];territories={r[0]:(r[2],r[3],r[1]) for r in rows}
    image=build_relief(geometry,territories,read_location_environments(map_path),(width,height))
    target=ROOT/'assets/atlas_relief'/scenario;target.mkdir(parents=True,exist_ok=True)
    image.save(target/'relief.png')
    record=dict(version=1,description='Illustrative terrain hachures, not measured elevation',logical_size=[width,height],map_sha256=hashlib.sha256(map_path.read_bytes()).hexdigest(),geometry_sha256=hashlib.sha256(geo_path.read_bytes()).hexdigest(),image_sha256=hashlib.sha256((target/'relief.png').read_bytes()).hexdigest())
    (target/'manifest.json').write_text(json.dumps(record,indent=2));print(scenario,image.size,flush=True)
