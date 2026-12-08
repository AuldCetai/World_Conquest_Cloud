"""Isolated same-state score/exhaustion benchmark; no graphical or day-speed claim."""
import json
import random
import statistics
import sys
import time
import zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from core.war_campaign import WarCampaign


def main():
    with zipfile.ZipFile(ROOT.parent/'World_Conquest_v208.zip') as archive:
        source=archive.read('World_Conquest_v208/core/war_campaign.py').decode()
    namespace={};exec(compile(source,'<v208 war reference>','exec'),namespace)
    Reference=namespace['WarCampaign'];rng=random.Random(209)
    owners={f'P{i}':i%64 for i in range(4000)}
    controlled={p:(owner if rng.random()<.8 else rng.randrange(64)) for p,owner in owners.items()}
    economy={p:{'development':{'Infrastructure':rng.randrange(11),'Commerce':rng.randrange(11)}} for p in owners}
    capitals={i:f'P{i}' for i in range(64)}
    relations={f'{i}:{j}':('war' if j==i+1 else 'neutral') for i in range(64) for j in range(i+1,64)}
    implementations=[Reference(),WarCampaign()];samples=[[],[]]
    def comparable(system):
        payload=system.to_payload();payload.pop('declarations',None);payload['schema_version']=1;return payload
    for day in range(1,10):
        for index in ((0,1) if day%2 else (1,0)):
            started=time.perf_counter()
            implementations[index].update(day,relations,owners,controlled,economy,capitals,{3:20,5:50})
            samples[index].append((time.perf_counter()-started)*1000)
        assert comparable(implementations[0])==comparable(implementations[1]),day
    # Peace, repeated-day idempotence and live controller edits use the same oracle.
    for day in range(10,15):
        if day==10:relations={k:'neutral' for k in relations}
        controlled['P0']=8
        for system in implementations:system.update(day,relations,owners,controlled,economy,capitals,{3:20})
        assert comparable(implementations[0])==comparable(implementations[1])
        before=implementations[1].to_payload();implementations[1].update(day,relations,owners,controlled,economy,capitals,{3:20})
        assert implementations[1].to_payload()==before
    before,after=map(statistics.median,samples)
    report=dict(release='v209',baseline='v208',scope='Isolated synthetic 4000 locations /64 nations /63 bilateral wars; nine alternating-order samples. Not full day/frame timings.',
        baseline_ms=samples[0],current_ms=samples[1],median_before_ms=before,median_after_ms=after,
        median_reduction_percent=100*(1-after/before),equivalent_daily_payloads=14,peace_and_repeat_day_checked=True)
    (ROOT/'validation_current/war_score_speed_v209.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))


if __name__=='__main__':main()
