"""Serial v207/v208 outcome comparison and isolated ledger rebuild timings."""
import json
import random
import statistics
import subprocess
import sys
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.regional_markets import MarketSystem
from core.goods_market import PRICES


def main():
    reports = []
    for baseline in (True, False):
        args = [sys.executable, str(ROOT / 'tools/benchmark_realtime_v208.py'), '--map', 'world_1400',
                '--days', '7', '--seed', '147', '--async', '--label', 'controlled']
        if baseline: args += ['--baseline']
        label = ('baseline' if baseline else 'current') + '_async_controlled'
        run = subprocess.run(args, cwd=ROOT, timeout=300, text=True,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        (ROOT / f'validation_current/realtime_v208_{label}.txt').write_text(run.stdout, encoding='utf-8')
        if run.returncode: raise RuntimeError(run.stdout)
        reports.append(json.loads((ROOT / f'validation_current/turn_compare_v208_world_1400_{label}.json').read_text()))
        print(label, 'completed', flush=True)
    before, after = reports
    assert before['initial'] == after['initial']
    assert all(a['sha256'] == b['sha256'] for a, b in zip(before['days'], after['days']))
    def timing(r):
        return dict(mean_ms=statistics.mean(d['ms'] for d in r['days']),
            median_ms=statistics.median(d['ms'] for d in r['days']),
            mean_work_ms=statistics.mean(d['work_ms'] for d in r['cooperative_checks']),
            worst_slice_ms=max(d['max_slice_ms'] for d in r['cooperative_checks']))
    old, new = timing(before), timing(after)
    with zipfile.ZipFile(ROOT.parent / 'World_Conquest_v207.zip') as archive:
        source = archive.read('World_Conquest_v207/core/regional_markets.py').decode('utf-8')
    namespace = {'__name__': 'market_reference'}
    exec(compile(source, '<v207 market reference>', 'exec'), namespace)
    Reference = namespace['MarketSystem']
    def fixture(seed, cls):
        rng = random.Random(seed)
        t = {str(i): (i, 0, 'Land') for i in range(400)}
        n = {str(i): [str(j) for j in (i-1, i+1) if 0 <= j < 400] for i in range(400)}
        owners = {p: rng.randrange(24) for p in t}
        economy = {p: dict(buildings=['Market'] if int(p)%11==0 else [],
                            development={'Infrastructure':int(p)%4}) for p in t}
        accounts = {str(o): {g: rng.randrange(200) if rng.random()<.25 else 0 for g in PRICES} for o in range(24)}
        args = [t, n, owners, dict(owners), economy, {}, accounts]
        system = cls(); system.rebuild(*args)
        for i, market in enumerate(system.markets.values()):
            market['month'] = 42; market['used'] = i%9
        return system, args
    for seed in range(10):
        a, args = fixture(seed, Reference); b, args2 = fixture(seed, MarketSystem)
        for step in range(3):
            for arguments in (args, args2):
                arguments[2][str(step)] = 2
                arguments[3][str(step+3)] = 1
            a.rebuild(*args); b.rebuild(*args2)
            assert a.to_payload() == b.to_payload() and a.assignment == b.assignment
    # Alternate order across repeated isolated batches. No tests run concurrently.
    systems = [fixture(147, Reference), fixture(147, MarketSystem)]
    samples = [[], []]
    for repeat in range(9):
        for index in ((0,1) if repeat%2==0 else (1,0)):
            system, args = systems[index]
            start = time.perf_counter()
            for _ in range(5): system.rebuild(*args)
            samples[index].append((time.perf_counter()-start)*1000/5)
    assert systems[0][0].to_payload() == systems[1][0].to_payload()
    isolated = dict(fixture='400 synthetic land locations /24 owners, sparse stocks; not a game-day measurement',
        batches=9, rebuilds_per_batch=5, before_ms=samples[0], after_ms=samples[1],
        before_median_ms=statistics.median(samples[0]), after_median_ms=statistics.median(samples[1]),
        randomized_repartition_comparisons=30, all_payloads_equal=True)
    isolated['median_reduction_percent'] = 100*(1-isolated['after_median_ms']/isolated['before_median_ms'])
    report = dict(release='v208', baseline='v207', days=7, map='world_1400', seed=147,
        all_daily_state_hashes_equal=True, before=old, after=new,
        mean_time_reduction_percent=100*(1-new['mean_ms']/old['mean_ms']), isolated_rebuild=isolated,
        scope='One serial unprofiled 7-day pair; map/sidebar paint, startup and preset waits excluded. No graphics or universal speed claim; no concurrent CPU-heavy checks.')
    (ROOT / 'validation_current/engine_speed_v208.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report), flush=True)


if __name__ == '__main__': main()
