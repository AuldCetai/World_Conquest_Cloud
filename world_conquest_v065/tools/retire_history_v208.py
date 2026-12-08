"""Plan reversible history moves; preserve referenced Python helpers and runtime data."""
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent
DESTINATION = ROOT / 'Legacy/retired_through_v190'
VERSION = re.compile(r'(?:^|[_-])v(\d{2,3})(?=[_.-]|$)', re.I)


def old(name):
    versions = [int(v) for v in VERSION.findall(name)]
    return bool(versions) and max(versions) <= 190


def main():
    candidates = {p for p in ROOT.iterdir() if p.is_file() and p.suffix in ('.txt', '.json') and old(p.name)}
    for folder in ('tools', 'tests', 'validation_current'):
        candidates.update(p for p in (ROOT / folder).iterdir() if p.is_file() and old(p.name))
    # These unversioned utilities are frozen v144-v147 diagnostics, including
    # a baseline archive and default scenario that have both been retired.
    candidates.update(ROOT / name for name in (
        'tools/verify_renderer_next.py', 'tools/verify_turn_runtime.py',
        'tools/compare_turns.py', 'tools/benchmark_scale_turns.py', 'tools/benchmark_scale_camera.py')
        if (ROOT / name).exists())
    # A versioned helper can still be current code. Preserve its transitive callers'
    # imports before moving old authoring scripts/tests. Never classify runtime by age.
    python = {p: p.read_text(encoding='utf-8-sig', errors='replace')
              for folder in ('core', 'renderer_next', 'tools', 'tests', 'prototypes')
              for p in (ROOT / folder).rglob('*.py') if '__pycache__' not in p.parts and p.resolve()!=Path(__file__).resolve()}
    python.update({p: p.read_text(encoding='utf-8-sig', errors='replace') for p in ROOT.glob('*.py')})
    # Tokenize each source once: repeated regex scans of generated authoring code
    # cost more than planning the moves themselves.
    references = {}
    for p, source in python.items():
        for token in set(re.findall(r'\b[A-Za-z_][A-Za-z_0-9]*\b', source)):
            references.setdefault(token, set()).add(p)
    for p in ROOT.glob('*.bat'):
        for token in set(re.findall(r'\b[A-Za-z_][A-Za-z_0-9]*\b', p.read_text(errors='replace'))):
            references.setdefault(token, set()).add(p)
    retained = {}; pending = {p for p in candidates if p.suffix == '.py'}
    while True:
        keep = {}
        for target in pending:
            callers = sorted(p.relative_to(ROOT).as_posix() for p in references.get(target.stem, ())
                             if p not in candidates)
            if callers: keep[target] = callers
        if not keep: break
        for p, callers in keep.items():
            candidates.remove(p); pending.remove(p); retained[p.relative_to(ROOT).as_posix()] = callers
    moves = []
    def add(source, target):
        source = source.resolve(); target = target.resolve()
        assert source.is_relative_to(WORKSPACE) and not source.is_relative_to(ROOT / 'Legacy')
        assert target.is_relative_to(DESTINATION.resolve()) and not target.exists(), target
        if source.is_file():
            size = source.stat().st_size
            record = dict(source=str(source), target=str(target), kind='file', bytes=size,
                sha256=hashlib.sha256(source.read_bytes()).hexdigest() if size < 16*1024*1024 else None)
        else: record = dict(source=str(source), target=str(target), kind='directory')
        moves.append(record)
    for p in sorted(candidates): add(p, DESTINATION / p.relative_to(ROOT))
    for p in (ROOT / 'validation_current').iterdir():
        if p.is_dir() and old(p.name) and p.name != '__pycache__':
            add(p, DESTINATION / 'validation_current' / p.name)
    for p in WORKSPACE.iterdir():
        if p.is_file() and (old(p.name) and p.name.startswith(('World_Conquest_', 'Japan_redesign_', 'package_', 'implement_', 'v'))
                           or re.match(r'(?:add_|integrate_)?audit[_-]?(\d{2,3})(?:\D|$)', p.name, re.I)
                           and int(re.search(r'\d+', p.name)[0]) <= 190):
            add(p, DESTINATION / 'workspace_history' / p.name)
        elif p.is_dir() and p.name == 'World_Conquest_v160_control':
            add(p, DESTINATION / 'workspace_history' / p.name)
    manifest = ROOT / 'validation_current/retirement_plan_v208.json'
    if manifest.exists():
        previous = json.loads(manifest.read_text())['moves']
        moves = [m for m in previous if Path(m['target']).exists() and not Path(m['source']).exists()] + moves
    report = dict(release='v208', cutoff=190, destination=str(DESTINATION), moves=moves,
        retained_required_helpers=retained, runtime_data_assets_and_live_main_excluded=True,
        directories_and_files=len(moves), files=sum(m['kind']=='file' for m in moves))
    manifest.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='moves'}, indent=2))


if __name__ == '__main__': main()
