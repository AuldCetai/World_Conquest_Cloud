"""Package the complete product, excluding Legacy and offline candidate work.

Reuse identical compressed entries from a prior release; verify every packaged
file against its current SHA-256 after writing. No live assets are modified.
"""
import argparse,copy,hashlib,json,struct,zipfile,zlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def included(path):
    relative=path.relative_to(ROOT)
    return (path.is_file() and not any(p.lower() in {'legacy','__pycache__','.git','.pytest_cache','regional_jobs'} or '_candidate' in p.lower() for p in relative.parts)
            and path.suffix.lower() not in {'.pyc','.log'})

def package(release,previous):
    target=ROOT.parent/f'World_Conquest_{release}.zip'
    prefix=f'World_Conquest_{release}/'
    expected={};reused=0
    with zipfile.ZipFile(previous) as old,zipfile.ZipFile(target,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as out:
        lookup={i.filename.partition('/')[2]:i for i in old.infolist() if not i.is_dir()}
        for path in sorted(p for p in ROOT.rglob('*') if included(p)):
            relative=path.relative_to(ROOT).as_posix();data=path.read_bytes();name=prefix+relative
            expected[name]=hashlib.sha256(data).hexdigest();info=lookup.get(relative)
            if info is None or info.file_size!=len(data) or info.CRC!=zlib.crc32(data):
                out.writestr(name,data);continue
            # Copy the already-compressed payload; rewrite its local header for
            # the new prefix and omit the optional data descriptor.
            old.fp.seek(info.header_offset);header=old.fp.read(30)
            name_len,extra_len=struct.unpack_from('<HH',header,26)
            old.fp.seek(name_len+extra_len,1);compressed=old.fp.read(info.compress_size)
            entry=copy.copy(info);entry.filename=name;entry.orig_filename=name
            entry.flag_bits&=~8;entry.header_offset=out.fp.tell()
            out.fp.write(entry.FileHeader());out.fp.write(compressed)
            out.filelist.append(entry);out.NameToInfo[name]=entry
            out._didModify=True;out.start_dir=out.fp.tell();reused+=1
    with zipfile.ZipFile(target) as result:
        assert result.testzip() is None
        assert set(result.namelist())==set(expected)
        for name,digest in expected.items():assert hashlib.sha256(result.read(name)).hexdigest()==digest,name
    digest=hashlib.sha256(target.read_bytes()).hexdigest()
    target.with_suffix('.zip.sha256').write_text(f'{digest}  {target.name}\n',encoding='utf-8')
    report=dict(release=release,archive=target.name,files=len(expected),reused_compressed_entries=reused,bytes=target.stat().st_size,sha256=digest,all_files_verified=True,legacy_and_candidates_excluded=True)
    (ROOT/f'validation_current/package_{release}.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('release');parser.add_argument('--previous',type=Path,required=True);args=parser.parse_args()
    package(args.release,args.previous)
