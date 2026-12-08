"""Read-only source audit and repeatable market benchmarks; no GUI or live saves.
Run: python tools/diagnose_engine.py --baseline-zip ../World_Conquest_v107.zip
"""
import argparse,ast,collections,json,statistics,sys,timeit,types,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from core import regional_markets

def source_audit():
 source=(ROOT/'world_conquest_v065_game.py').read_text(encoding='utf-8');tree=ast.parse(source)
 loads={n.id for n in ast.walk(tree) if isinstance(n,ast.Name) and isinstance(n.ctx,ast.Load)}
 literals={n.value for n in ast.walk(tree) if isinstance(n,ast.Constant) and isinstance(n.value,str)}
 unused=[]
 for node in tree.body:
  if isinstance(node,(ast.Import,ast.ImportFrom)):
   for alias in node.names:
    name=alias.asname or alias.name.split('.')[0]
    if name not in loads and name not in literals:unused.append(dict(name=name,line=node.lineno))
 counts=collections.Counter(n.name for n in tree.body if isinstance(n,(ast.FunctionDef,ast.ClassDef)))
 return dict(main_lines=len(source.splitlines()),unused_imports=unused,duplicate_top_level_definitions=[k for k,n in counts.items() if n>1],note='Static advisory audit; callback/reflection reachability still requires review.')

def sample(module):
 system=module.MarketSystem();territories={};neighbors={};owners={};economy={}
 for region in range(200):
  for offset in range(4):
   name=f'P{region:03}-{offset}';territories[name]=(0,0,'Europe');owners[name]=region%40+1
   neighbors[name]=[f'P{region:03}-{i}' for i in range(4) if i!=offset];economy[name]=dict(buildings=[],development={'Infrastructure':1})
 accounts={str(i):dict(food=100,wood=50,iron=40) for i in range(1,41)};capitals={}
 system.rebuild(territories,neighbors,owners,owners,economy,capitals,accounts);system.project(accounts)
 return system,territories,neighbors,owners,economy,accounts,capitals

def measure(module):
 system,territories,neighbors,owners,economy,accounts,capitals=sample(module)
 def timing(fn,number):return statistics.median(timeit.repeat(fn,number=number,repeat=5))*1000/number
 weights={str(i):i%9 for i in range(1000)}
 return dict(allocation_ms=timing(lambda:module.allocation(10000,weights),20),projection_ms=timing(lambda:system.project(accounts),20),rebuild_ms=timing(lambda:system.rebuild(territories,neighbors,owners,owners,economy,capitals,accounts),3),regions=len(system.markets),provinces=len(territories))

def compare_payloads(baseline):
 old=sample(baseline);new=sample(regional_markets)
 if old[0].to_payload()!=new[0].to_payload():raise AssertionError('Initial inventories differ')
 for item in (old,new):
  system,territories,neighbors,owners,economy,accounts,capitals=item
  owners['P000-0']=2
  system.rebuild(territories,neighbors,owners,owners,economy,capitals,accounts)
  system.produce(1,{'P040-0':{'food':.3}},{'food':.3},accounts)
 if old[0].to_payload()!=new[0].to_payload() or old[5]!=new[5]:raise AssertionError('Capture/production inventories differ')
 return True

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--baseline-zip',type=Path);parser.add_argument('--output',type=Path,default=ROOT/'validation_current/engine_diagnostic.json');args=parser.parse_args()
 report=dict(release='v108',source=source_audit(),current=measure(regional_markets),scope='Synthetic800-province/200-market microbenchmarks, five repetitions; not campaign frame rates.')
 if args.baseline_zip:
  with zipfile.ZipFile(args.baseline_zip) as archive:
   name=next(n for n in archive.namelist() if n.endswith('/core/regional_markets.py'));code=archive.read(name).decode('utf-8-sig')
  baseline=types.ModuleType('baseline_regional_markets');exec(compile(code,name,'exec'),baseline.__dict__)
  report['baseline']=measure(baseline);report['baseline_archive']=args.baseline_zip.name;report['payloads_equal']=compare_payloads(baseline)
  report['speedup']={k:report['baseline'][k]/report['current'][k] for k in ('allocation_ms','projection_ms','rebuild_ms')}
 args.output.parent.mkdir(exist_ok=True,parents=True);args.output.write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
