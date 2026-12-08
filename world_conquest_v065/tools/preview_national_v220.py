"""Regional close-ups from the preserved v219 archive and installed v220."""
import json,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.validate_national_v220 import previews
def main():
    m='world_1400'
    with zipfile.ZipFile(ROOT.parent/'World_Conquest_v219.zip') as archive:
        before=json.loads(archive.read(f'World_Conquest_v219/maps/{m}/province_polygons.json'))
    after=json.loads((ROOT/f'maps/{m}/province_polygons.json').read_text(encoding='utf-8'))
    rows={r[0]:r for line in (ROOT/f'maps/{m}/wc_world_map.txt').read_text(encoding='utf-8-sig').splitlines() if '|' in line and not line.startswith((';','#')) for r in [[v.strip() for v in line.split('|')]]}
    report=json.loads((ROOT/f'validation_current/national_v220_{m}.json').read_text())
    for label,lo,hi,south,north in (('europe',-10,45,35,65),('russia',30,180,50,75),('mongolia',85,120,38,53),('world_japan',129,146,30,46)):
        edits=[]
        for edit in report['national_fronts']['cartographic_fits']:
            x=sum(float(rows[p][2]) for p in edit['provinces'])/2;y=sum(float(rows[p][3]) for p in edit['provinces'])/2
            lon=x*360/3000-180;lat=90-(y+73)*180/1620
            if lo<=lon<=hi and south<=lat<=north:edits.append(edit)
        assert edits,label
        local=dict(report,national_fronts=dict(report['national_fronts'],cartographic_fits=edits))
        previews(m,local,before,after,rows,scope=label,limit=1);print(label,len(edits),flush=True)
if __name__=='__main__':main()
