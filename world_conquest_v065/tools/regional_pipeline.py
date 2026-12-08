"""Resumable offline regional rebuilds. No runtime imports or live-map writes."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
STEPS = ('author', 'edges', 'repair', 'precision', 'relief', 'precision_final',
         'lineage', 'barriers', 'lineage_final', 'geometry', 'bake', 'validate', 'gpu')
READ_ONLY = {'geometry', 'validate', 'gpu'}


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''): h.update(block)
    return h.hexdigest()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')
    os.replace(temporary, path)


def load_job(path):
    job = json.loads(Path(path).read_text(encoding='utf-8-sig'))
    if job.get('schema') != 1: raise ValueError('Expected job schema 1')
    for key in ('id', 'release'):
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}', job.get(key, '')):
            raise ValueError(f'Invalid {key}')
    if not re.fullmatch(r'v\d+(?:\.\d+)*', job['release']): raise ValueError('Invalid release')
    if job.get('map') not in ('world_1400', 'north_america'):
        raise ValueError('This backend supports World and North America; Japan needs its own adapter')
    specs = job.get('regions')
    if not isinstance(specs, list) or not specs: raise ValueError('No regions')
    names = set()
    for spec in specs:
        name = spec.get('name', '')
        if not re.fullmatch(r'[A-Za-z][A-Za-z0-9 _-]{0,63}', name) or name in names:
            raise ValueError('Region names must be distinct safe display names')
        names.add(name)
        if not isinstance(spec.get('country'), str) or not spec['country'].strip():
            raise ValueError('Each region needs a Natural Earth ADMIN country name')
        ratio = spec.get('count_ratio', 1.)
        if isinstance(ratio, bool) or not isinstance(ratio, (int, float)) or not .1 <= ratio <= 2:
            raise ValueError('count_ratio must be between 0.1 and 2')
        if 'bounds' in spec:
            b = spec['bounds']
            if not isinstance(b, list) or len(b) != 4 or any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in b):
                raise ValueError('bounds = [west, south, east, north]')
            if not (-180 <= b[0] < b[2] <= 180 and -90 <= b[1] < b[3] <= 90):
                raise ValueError('Invalid geographic bounds')
    if not isinstance(job.get('add_barriers', True), bool): raise ValueError('add_barriers must be boolean')
    return job


def source_files(root):
    """All coordinated campaign data, including references and other map IDs."""
    return sorted(p for directory in ('maps', 'data') for p in (root / directory).rglob('*')
                  if p.is_file() and p.suffix.lower() in {'.json', '.txt', '.csv', '.zip', '.shp', '.dbf', '.shx', '.prj'})


def hashes(paths, base):
    return {p.relative_to(base).as_posix(): digest(p) for p in paths}


def working_hashes(work):
    return hashes(sorted(p for d in ('candidate', 'evidence') for p in (work / d).rglob('*') if p.is_file()), work)


def code_hashes(root):
    # Conservative dependency guard: shared historical helpers remain active.
    return hashes(sorted(p for d in ('tools', 'core', 'renderer_next', 'tests')
                         for p in (root / d).rglob('*.py')), root)


def workspace(root, job):
    return root / 'validation_current' / 'regional_jobs' / job['id']


def initialize(root, job):
    work = workspace(root, job)
    if (root / f'BASELINE_V{job["release"][1:]}.json').exists():
        raise ValueError('Release already exists; choose a future release and fresh job ID')
    if work.exists() and any(work.iterdir()): raise ValueError('Job directory already exists; choose a fresh ID')
    # Creation is explicit; plan/status never initializes or authors geometry.
    work.mkdir(parents=True, exist_ok=True)
    state = dict(schema=1, job=job, source=hashes(source_files(root), root),
                 code=code_hashes(root), completed=[], active=None, working={})
    write_json(work / 'job.json', job)
    write_json(work / 'state.json', state)
    return state


def check_resume(root, job, work, state):
    if state['job'] != job: raise ValueError('Job changed; use a new job ID')
    if state['completed'] != list(STEPS[:len(state['completed'])]):
        raise ValueError('Invalid checkpoint stage order')
    if state['source'] != hashes(source_files(root), root):
        raise ValueError('Source campaign/reference data changed; use a new job ID')
    if state.get('active'):
        raise ValueError('Stage failed/interrupted. Preserve its log; use a fresh job, not an in-place retry')
    if state['working'] != working_hashes(work):
        raise ValueError('Checkpoint files changed outside the pipeline; use a new job ID')
    if state['code'] != code_hashes(root):
        raise ValueError('Backend code changed; use a new job ID rather than reuse unverified geometry')


@contextmanager
def job_lock(work):
    lock = work / 'run.lock'
    try: handle = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError: raise ValueError('Job is running or was interrupted; inspect its state/logs')
    try:
        os.close(handle)
        yield
    finally: lock.unlink()


def run(root, job, through='validate', execute=None):
    work = workspace(root, job)
    if not (work / 'state.json').exists(): raise ValueError('Run init first')
    with job_lock(work): return _run(root, job, through, execute)


def _run(root, job, through='validate', execute=None):
    """Resume completed stages; never silently rerun a failed geometry mutator."""
    work = workspace(root, job)
    if not (work / 'state.json').exists(): raise ValueError('Run init first')
    state = json.loads((work / 'state.json').read_text(encoding='utf-8'))
    check_resume(root, job, work, state)
    if through not in STEPS: raise ValueError('Unknown stage')
    execute = execute or subprocess.run
    for step in STEPS[:STEPS.index(through) + 1]:
        if step in state['completed']: continue
        state['active'] = step
        write_json(work / 'state.json', state)
        log = work / 'logs' / f'{step}.txt'; log.parent.mkdir(exist_ok=True)
        started = time.perf_counter()
        command = [sys.executable, '-u', str(root / 'tools/regional_pipeline_worker.py'), str(work / 'job.json'), step]
        print(f'{job["id"]}: {step} (log: {log})', flush=True)
        with log.open('wb') as stream:
            result = execute(command, cwd=root, stdout=stream, stderr=subprocess.STDOUT, check=False)
        if result.returncode:
            raise RuntimeError(f'{step} failed ({result.returncode}); see {log}')
        if hashes(source_files(root), root) != state['source']:
            raise RuntimeError('Source data changed during the stage; candidate is not accepted')
        verify_stage(job, work, step)
        state['completed'].append(step)
        state.setdefault('timings_seconds', {})[step] = time.perf_counter() - started
        state['working'] = working_hashes(work)
        state['active'] = None
        write_json(work / 'state.json', state)
    return state


def verify_stage(job, work, step):
    candidate = work / 'candidate' / 'maps' / job['map'] / 'province_polygons.json'
    if step not in READ_ONLY: return
    suffix = '_geometry' if step == 'geometry' else ''
    name = f'pixels_{job["release"]}_{job["map"]}.json' if step == 'gpu' else f'validation_{job["release"]}_{job["map"]}{suffix}.json'
    evidence = json.loads((work / 'evidence' / step / name).read_text(encoding='utf-8'))
    report = json.loads((work / 'candidate/report.json').read_text(encoding='utf-8'))
    if not evidence.get('passed') or evidence.get('candidate_sha256') != digest(candidate) or evidence.get('source_sha256') != report['source_sha256']:
        raise ValueError('Missing, failed or stale hash-bound evidence')


def retry_check(root, job):
    """Only a failed read-only stage may be reset; keep its artifacts as evidence."""
    work = workspace(root, job)
    with job_lock(work): _retry_check(root, job, work)


def _retry_check(root, job, work):
    state = json.loads((work / 'state.json').read_text(encoding='utf-8'))
    step = state.get('active')
    if step not in READ_ONLY: raise ValueError('Only failed read-only checks can be retried')
    prefix = f'evidence/{step}/'
    actual = working_hashes(work)
    previous = state['working']
    if {p:h for p,h in actual.items() if not p.startswith(prefix)} != {p:h for p,h in previous.items() if not p.startswith(prefix)}:
        raise ValueError('Candidate or successful evidence changed; cannot retry')
    probe = dict(state, active=None, working=actual)
    check_resume(root, job, work, probe)
    failed = work / 'evidence' / step
    if failed.exists():
        destination = work / 'failed_checks' / f'{step}-{time.time_ns()}'
        destination.parent.mkdir(exist_ok=True)
        failed.rename(destination)
    state['active'] = None; state['working'] = working_hashes(work)
    write_json(work / 'state.json', state)


def inventory(root, job):
    from tools import regional_rebuild_v231 as backend
    from core.map_editor_document import MapDocument
    previous = backend.REGION_SPECS
    try:
        backend.REGION_SPECS = job['regions']
        document = MapDocument(root / f'maps/{job["map"]}/wc_world_map.txt')
        _, before, targets = backend.select_regions(document, backend.reference_countries(job['map']))
        return {name: dict(before=count, target=targets[name]) for name, count in before.items()}
    finally: backend.REGION_SPECS = previous


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('plan', 'init', 'run', 'status', 'retry-check', 'ready'))
    parser.add_argument('job', type=Path)
    parser.add_argument('--through', choices=STEPS, default='validate')
    args = parser.parse_args(); job = load_job(args.job); work = workspace(ROOT, job)
    if args.action == 'plan': print(json.dumps(dict(job=job, inventory=inventory(ROOT, job), steps=STEPS, workspace=str(work)), indent=2))
    elif args.action == 'init': initialize(ROOT, job); print(f'Initialized {work}')
    elif args.action == 'run': run(ROOT, job, args.through)
    elif args.action == 'retry-check': retry_check(ROOT, job); print('Read-only check reset; run resumes at that check')
    else:
        state = json.loads((work / 'state.json').read_text(encoding='utf-8'))
        if args.action == 'status':
            print(json.dumps(dict(completed=state['completed'], active=state.get('active'), timings_seconds=state.get('timings_seconds', {})), indent=2)); return
        check_resume(ROOT, job, work, state)
        if args.action == 'ready':
            if state['completed'] != list(STEPS): raise ValueError('Complete GPU validation first')
            verify_stage(job, work, 'validate'); verify_stage(job, work, 'gpu')
            print('Ready for release integration: review previews/performance, coordinate save format, then promote. No live data written.')
        else: print(json.dumps(dict(completed=state['completed'], timings_seconds=state.get('timings_seconds', {})), indent=2))


if __name__ == '__main__':
    sys.path.insert(0, str(ROOT))
    main()
