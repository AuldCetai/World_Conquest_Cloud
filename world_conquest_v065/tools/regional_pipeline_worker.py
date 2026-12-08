"""One short-lived stage process: shared geometry code, isolated job paths."""
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def execute(job_path, step):
    from tools.regional_pipeline import load_job, STEPS
    if step not in STEPS: raise ValueError('Unknown stage')
    job = load_job(job_path); work = Path(job_path).resolve().parent
    from tools import regional_rebuild_v231 as author
    author.WORKSPACE = work; author.RELEASE = job['release']; author.REGION_SPECS = job['regions']
    # Modules capture the stage_for function, whose configured workspace remains
    # shared for this process only. No environment variables or live assets move.
    from tools import finalize_rebuild_v231 as final
    from tools import validate_regional_rebuild_v231 as validator
    from tools import regional_barriers_v231 as barriers
    evidence = work / 'evidence' / step; evidence.mkdir(parents=True, exist_ok=True)
    m = job['map']
    if step == 'author': author.rebuild(m)
    elif step == 'edges': final.refine_edges(m)
    elif step == 'repair': final.repair(m)
    elif step in ('precision', 'precision_final'): final.reconcile_precision(m)
    elif step == 'relief': final.refine_relief_fronts(m)
    elif step in ('lineage', 'lineage_final'): final.lineage(m)
    elif step == 'barriers':
        if job.get('add_barriers', True): barriers.screen(m, apply=True)
        else: print('New barrier screen disabled by job; existing barriers retained')
    elif step == 'bake': final.bake(m)
    elif step in ('geometry', 'validate'):
        validator.validate(m, geometry_only=step == 'geometry', output=evidence,
                           expected_ratios={s['name']:s.get('count_ratio', 1.) for s in job['regions']})
    elif step == 'gpu':
        sys.path.insert(0, str(ROOT / 'tests'))
        from tests.native_regional_rebuild import main
        main(m, output=evidence)
    # Every successful stage has a report; author must not exit early as inventory.
    report = json.loads((work / 'candidate/report.json').read_text(encoding='utf-8'))
    assert report['release'] == job['release'] and report['map'] == m


if __name__ == '__main__': execute(Path(sys.argv[1]), sys.argv[2])
