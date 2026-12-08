"""Largest World owner transfer: only old/new observed-owner paths rebuild."""
import sys,json,time
from pathlib import Path
from collections import Counter
from dataclasses import replace
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from renderer_next.source import load_map
from renderer_next.country_labels import CountryLayoutCache
from core.map_data import read_map_records
g,s,_=load_map('world_1400');eligible={p.id for p in g.provinces if p.land and p.label_eligible}
counts=Counter(a.owner for p,a in s.appearances.items() if p in eligible and a.owner!='Neutral');old=max(counts,key=counts.get)
_,_,rows=read_map_records(ROOT/'maps/world_1400/wc_world_map.txt')
choices=[(r[0],q) for r in rows if r[0] in eligible and s.appearances[r[0]].owner==old for q in r[5] if q in eligible and s.appearances[q].owner not in (old,'Neutral')]
p,q=choices[0];new=s.appearances[q].owner
s=replace(s,options={'country_labels':True},visibility={p:2 if a.owner in (old,new) else 0 for p,a in s.appearances.items()})
c=CountryLayoutCache(g);c.sync(s)
def wait():
 start=time.perf_counter()
 while c.future or c.pending:
  c.poll();time.sleep(.002);assert time.perf_counter()-start<60
 assert not c.error,c.error
wait();before=c.builds;start=time.perf_counter();changed=replace(s,revision=1,appearances={**s.appearances,p:replace(s.appearances[p],owner=new,controller=new)})
c.sync(changed);assert old not in c.labels and new not in c.labels;wait();ms=(time.perf_counter()-start)*1000;assert c.builds-before==2
r=dict(passed=True,map='world_1400',old_owner=old,old_owner_provinces=counts[old],new_owner=new,new_owner_provinces=counts[new],province=p,changed_owners_only=True,worker_jobs=2,wall_ms=ms,worker_ms=list(c.timings)[-2:],stale_labels_removed_immediately=True)
(ROOT/'validation_current/large_label_transfer_v200.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r));c.close()
