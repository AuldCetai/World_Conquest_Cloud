"""Compare native release benchmarks and canonical saved simulation state."""
import hashlib,json
from pathlib import Path


def main():
    folder=Path(__file__).resolve().parents[1]/'validation_current'
    summary=dict(release='v112',scope='Same native harness, seed11200 and PYTHONHASHSEED=0. One run per campaign/release; first warm sample excluded. Not a general FPS guarantee.',canonical_exclusions=['game','battle_log','turn_history','map_mode','map_presentation','setup.map_file'],maps={})
    for scenario in ('world_1401_1350','japan_1400'):
        reports={v:json.loads((folder/f'render_benchmark_{v}_{scenario}.json').read_text()) for v in ('v111','v112')}
        for v,report in reports.items():
            assert not report['errors'],(v,report)
            for stage in ('model_before_turn','model_after_turn'):
                payload=json.loads((folder/f'{v}_{scenario}_{stage}.json').read_text(encoding='utf-8'))
                for key in ('game','battle_log','turn_history','map_mode','map_presentation'):payload.pop(key,None)
                payload.get('setup',{}).pop('map_file',None)
                report[stage]=hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(',',':')).encode()).hexdigest()
        for stage in ('model_before_turn','model_after_turn'):
            assert reports['v111'][stage]==reports['v112'][stage],(scenario,stage,'simulation mismatch')
        a,b=reports['v111'],reports['v112']
        summary['maps'][scenario]=dict(simulation_matches_before_and_after_turn=True,baseline=a,current=b,
            warm_full_percent_faster=(a['warm_full_median_ms']-b['warm_full_median_ms'])/a['warm_full_median_ms']*100,
            turn_percent_faster=(a['turn_ms']-b['turn_ms'])/a['turn_ms']*100,
            peak_working_set_percent_lower=(a['memory_final']['peak_working_set_mb']-b['memory_final']['peak_working_set_mb'])/a['memory_final']['peak_working_set_mb']*100)
    (folder/'render_comparison_v112.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps({s:{k:v for k,v in data.items() if k not in ('baseline','current')} for s,data in summary['maps'].items()},indent=2))


if __name__=='__main__':main()
