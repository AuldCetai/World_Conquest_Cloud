"""Finalize offline icon/flag generators as PNG-only runtime assets."""
from pathlib import Path
import json
import subprocess

ROOT=Path(__file__).resolve().parents[1]


def finish():
    engine=ROOT/'engine/Godot.exe'
    subprocess.run([str(engine),'--headless','--path',str(ROOT),'--script',
                    'res://tools/rasterize_assets.gd'],check=True,cwd=ROOT)
    for path in (ROOT/'Assets').rglob('*.svg'):
        if not path.with_suffix('.png').is_file():raise RuntimeError(f'Missing PNG: {path}')
        path.unlink()
        sidecar=Path(str(path)+'.import')
        if sidecar.exists():sidecar.unlink()
    for path in (ROOT/'Assets/flags/vector').glob('index.json'):
        data=json.loads(path.read_bytes())
        for row in data.get('flags',{}).values():
            if 'vector' in row:row['vector']=row['vector'].replace('.svg','.png')
        path.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':finish()
