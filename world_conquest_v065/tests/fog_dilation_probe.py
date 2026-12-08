"""Controlled whole-map CPU-only alpha dilation comparison, synthetic sight."""
import hashlib,json,sys,time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core.fog_chunks import FogChunks
from core.fog_alpha import dilate3
from PIL import ImageFilter

ROOT=Path(__file__).resolve().parents[1]

def main():
    report=dict(release='v139',scope='CPU only; real geometry, all-unknown synthetic sight, whole-map cold3.75x. Baseline first, filtered second. No Tk or gameplay timing.',maps={},errors=[],core_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT/'core').glob('*.py')})
    try:
        for scenario in ('world_1401_1350','japan_1400'):
            geometry=json.loads((ROOT/f'maps/{scenario}/province_polygons.json').read_text())['polygons']
            reference={};rows={}
            for enabled in (False,True):
                layer=FogChunks()
                def dilation(alpha):
                    return dilate3(alpha) if enabled else alpha.filter(ImageFilter.MaxFilter(3))
                started=time.perf_counter();layer.prepare_geometry(geometry)
                with patch('core.fog_alpha.dilate3',dilation):
                    for key,provinces in layer._index(3.75).items():
                        deps=tuple((p,'unknown') for p in provinces)
                        sig=(id(geometry),3.75,key,deps)
                        image=layer._bitmap(sig,deps,3.75,key)
                        digest=hashlib.sha256(image.tobytes()).hexdigest()
                        if enabled:assert reference[key]==digest,(scenario,key,'different RGBA pixels')
                        else:reference[key]=digest
                        layer._trim()
                rows['filtered' if enabled else 'baseline']=dict(ms=(time.perf_counter()-started)*1000,bitmap_ms=layer.bitmap_ms,chunks=len(reference),bitmap_bytes=layer.bitmap_bytes,pixels_equal=True if enabled else None)
                print(scenario,enabled,rows['filtered' if enabled else 'baseline'],flush=True)
            report['maps'][scenario]=rows
    except Exception:
        import traceback
        report['errors'].append(traceback.format_exc())
    (ROOT/'validation_current/fog_dilation_probe_v139.json').write_text(json.dumps(report,indent=2))
    if report['errors']:print(report['errors']);raise SystemExit(1)
if __name__=='__main__':main()
