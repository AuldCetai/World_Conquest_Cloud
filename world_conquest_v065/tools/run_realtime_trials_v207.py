"""Serial, unprofiled paired native-Tk simulation trials; no concurrent benchmarks."""
import json
import statistics
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    pairs = []
    for scenario, days, seed, war in [('world_1400', 35, 147, False), ('japan_1400', 14, 146, True)]:
        reports = []
        for baseline in (True, False):
            args = [sys.executable, str(ROOT / 'tools/benchmark_realtime_v207.py'),
                    '--map', scenario, '--days', str(days), '--seed', str(seed), '--async', '--label', 'controlled']
            if baseline: args += ['--baseline']
            if war: args += ['--war']
            label = ('baseline' if baseline else 'current') + ('_war' if war else '') + '_async_controlled'
            result = subprocess.run(args, cwd=ROOT, timeout=400, text=True,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            (ROOT / f'validation_current/realtime_v207_{scenario}_{label}.txt').write_text(result.stdout, encoding='utf-8')
            if result.returncode: raise RuntimeError(result.stdout)
            report = json.loads((ROOT / f'validation_current/turn_compare_v207_{scenario}_{label}.json').read_text())
            assert not report['errors'] and len(report['days']) == days
            reports.append(report)
            print(scenario, label, 'completed', flush=True)
        before, after = reports
        assert before['initial'] == after['initial'], ('Initial state differs', scenario)
        assert all(a['sha256'] == b['sha256'] for a, b in zip(before['days'], after['days'])), ('Daily state differs', scenario)
        if war: assert before['war_pairs'] == after['war_pairs'] and before['war_pairs']
        def metrics(report):
            values = [r['ms'] for r in report['days']]
            return dict(mean_ms=statistics.mean(values), median_ms=statistics.median(values), max_ms=max(values),
                        mean_work_ms=statistics.mean(r['work_ms'] for r in report['cooperative_checks']),
                        worst_slice_ms=max(r['max_slice_ms'] for r in report['cooperative_checks']),
                        mean_slices=statistics.mean(r['slices'] for r in report['cooperative_checks']))
        old, new = metrics(before), metrics(after)
        pairs.append(dict(map=scenario, days=days, seed=seed, initially_wartime=war,
                          all_daily_state_hashes_equal=True, before=old, after=new,
                          wall_reduction_percent=100*(1-new['mean_ms']/old['mean_ms']),
                          work_reduction_percent=100*(1-new['mean_work_ms']/old['mean_work_ms']),
                          throughput_increase_percent=100*(old['mean_ms']/new['mean_ms']-1)))
    summary = dict(release='v207', baseline='v206', pairs=pairs, profiling_enabled=False,
                   serial_trials=True, graphics_benchmarked=False, manual_gameplay=False,
                   scope='Actual native-Tk scheduled daily simulation, deterministic seed and full canonical save-state hash each day. Map/sidebar paint suppressed; history/logs retained. Start/setup/fingerprinting and intentional clock waiting excluded. One controlled pair per scenario, not a universal speed guarantee. Exploratory trials excluded from these percentages.')
    (ROOT / 'validation_current/realtime_speed_v207.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary), flush=True)


if __name__ == '__main__': main()
