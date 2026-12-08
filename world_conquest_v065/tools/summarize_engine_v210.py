"""Summarize serial unprofiled comparisons; reject any daily-state divergence."""
import json
import statistics
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'validation_current'
def read(name):return json.loads((OUT/name).read_text())
def timing(r):
    values=[d['ms'] for d in r['days']]
    return dict(days=len(values),mean_ms=statistics.mean(values),median_ms=statistics.median(values),
        p95_day_ms=sorted(values)[max(0,__import__('math').ceil(.95*len(values))-1)],worst_day_ms=max(values),
        mean_work_ms=statistics.mean(d['work_ms'] for d in r['cooperative_checks']),
        worst_slice_ms=max(d['max_slice_ms'] for d in r['cooperative_checks']))
def compare(scenario,old,new):
    a=read(f'turn_compare_v210_{scenario}_{old}.json');b=read(f'turn_compare_v210_{scenario}_{new}.json')
    assert not a['errors'] and not b['errors'] and a['initial']==b['initial']
    assert len(a['days'])==len(b['days'])
    assert all(x['sha256']==y['sha256'] for x,y in zip(a['days'],b['days'])),scenario
    before,after=timing(a),timing(b)
    return dict(map=scenario,baseline_report=old,current_report=new,seed=a['seed'],
        all_daily_states_equal=True,days=len(a['days']),before=before,after=after,
        mean_reduction_percent=100*(1-after['mean_ms']/before['mean_ms']),
        longest_callback_reduction_percent=100*(1-after['worst_slice_ms']/before['worst_slice_ms']),
        synthetic_war_pairs=a.get('war_pairs',[]))
def main():
    world=compare('world_1400','baseline_async_repeat','current_async_release')
    japan=compare('japan_1400','baseline_war_async_controlled','current_war_async_controlled')
    extra=timing(read('turn_compare_v210_world_1400_baseline_async_controlled.json'))
    report=dict(release='v210',baseline='v209',world=world,japan_war=japan,
        initial_world_baseline=extra,equivalent_days=world['days']+japan['days'],
        scope='Serial native Tk scheduled calculations; startup, paint, state capture and preset waits excluded. World35days includes month boundary; Japan14days has four synthetic fronts. Two baseline World runs demonstrate run variability, not a confidence interval. No universal50% or graphical-speed claim.',
        graphics_benchmarked=False,preset_pacing_unchanged=True)
    (OUT/'engine_speed_v210.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report),flush=True)
if __name__=='__main__':main()
