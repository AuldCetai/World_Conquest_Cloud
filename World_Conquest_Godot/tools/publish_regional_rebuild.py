"""Publish a reviewed staged map only if its original snapshot still matches live."""
import argparse
import json
from pathlib import Path
import shutil
from regional_rebuild import ROOT, sha, save
from scenery_cache_manifest import check


def publish(staged, before, root, report):
    staged,before,root=(Path(p).resolve() for p in (staged,before,root))
    if staged==root or before==root:raise ValueError('Snapshot and staged root must be separate')
    issues=check(staged)
    if issues:raise ValueError(issues)
    files=[]
    for source in sorted(staged.rglob('*')):
        if not source.is_file():continue
        relative=source.relative_to(staged)
        if relative.parts[0] not in ('data','map','Assets'):raise ValueError(f'Unexpected publication path: {relative}')
        old=before/relative;target=root/relative
        if old.exists() and sha(source)==sha(old):continue
        if old.exists():
            if not target.is_file() or sha(target)!=sha(old):raise ValueError(f'Live map changed since snapshot: {relative}')
        elif target.exists():raise ValueError(f'Unexpected live file: {relative}')
        files.append({'path':relative.as_posix(),'before':sha(old) if old.exists() else None,'after':sha(source)})
    save(report,{'state':'validated','files':files})
    completed=[]
    try:
        for row in files:
            relative=Path(row['path']);target=root/relative;target.parent.mkdir(parents=True,exist_ok=True)
            temp=target.with_name(target.name+'.regional.tmp');shutil.copy2(staged/relative,temp);temp.replace(target);completed.append(row)
        issues=check(root)
        if issues:raise ValueError(issues)
    except Exception:
        for row in reversed(completed):
            relative=Path(row['path']);target=root/relative
            if row['before']:shutil.copy2(before/relative,target)
            else:target.unlink()
        raise
    save(report,{'state':'published','files':files})
    return files


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staged',type=Path,required=True);parser.add_argument('--before',type=Path,required=True)
    parser.add_argument('--root',type=Path,default=ROOT);parser.add_argument('--report',type=Path,required=True)
    args=parser.parse_args();rows=publish(args.staged,args.before,args.root,args.report)
    print(json.dumps({'published_files':len(rows),'report':str(args.report)}))
