"""Focused promoted graphics contracts: map preservation, natural water, LOD and budgets."""
import sys,json,hashlib,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import numpy as np
from PIL import Image
from renderer_next.source import load_map,definitions
from renderer_next.visual_profile import border_lod,profile
from tools.build_natural_art_v230 import project,source_features
class Tests(unittest.TestCase):
 def test_campaigns_and_map_files_preserved(self):
  self.assertEqual(set(definitions()),{'world_1400','north_america','japan_1400'})
  baseline=json.loads((ROOT/'BASELINE_V231.json').read_text())['sha256']
  for name,digest in baseline.items():
   if name.startswith('maps/'):self.assertEqual(hashlib.sha256((ROOT/name).read_bytes()).hexdigest(),digest,name)
 def test_renderer_modules_preserved(self):
  baseline=json.loads((ROOT/'BASELINE_V232.json').read_text())['preserved_renderer_sha256']
  self.assertTrue(baseline)
  for name,digest in baseline.items():self.assertEqual(hashlib.sha256((ROOT/name).read_bytes()).hexdigest(),digest,name)
 def test_natural_sources_exclude_human_features(self):
  kinds=set()
  for kind,name,shape in source_features():
   kinds.add(kind);self.assertNotIn('canal',name.lower());self.assertNotIn('reservoir',name.lower())
  self.assertEqual(kinds,{'River','Lake','Alkaline Lake'})
 def test_independent_lake_landmarks(self):
  # Independent affine geographic expectations, not derived from source dataset vertices.
  for mid,lon,lat in [('world_1400',33.,-1.),('north_america',-88.5,47.7),('japan_1400',136.08,35.25)]:
   x,y=project(mid,lon,lat);im=Image.open(ROOT/f'validation_current/{mid}_natural_water_mask_v230.png').copy()
   patch=np.array(im.crop((round(x*2)-4,round(y*2)-4,round(x*2)+5,round(y*2)+5)))
   self.assertEqual(int(patch.max()),255,mid)
  self.assertEqual(project('world_1400',0,0),(1500.,737.))
 def test_lod_coasts_pairs_and_budgets(self):
  for mid in definitions():
   g,_,_=load_map(mid);a=np.frombuffer(g.border_rows,dtype='<f4').reshape(-1,6);b=border_lod(g)
   self.assertIsNotNone(b);self.assertLess(len(b),len(a));self.assertEqual(sorted(map(tuple,a[a[:,5]<0])),sorted(map(tuple,b[b[:,5]<0])))
   self.assertEqual(set(map(tuple,a[:,4:])),set(map(tuple,b[:,4:])))
   release='v230' if mid=='japan_1400' else 'v231'
   report=json.loads((ROOT/f'validation_current/border_lod_{mid}_{release}.json').read_text());self.assertLessEqual(report['maximum_map_error'],.08001)
  self.assertEqual(profile('Office')['texture_mib'],32)
 def test_tiles_and_source_consistency(self):
  for mid,entry in definitions().items():
   path=ROOT/entry['background_file'];im=Image.open(path).copy();folder=path.parent/'tiles'/path.stem;manifest=json.loads((folder/'manifest.json').read_text())
   self.assertEqual(manifest['source_sha256'],hashlib.sha256(path.read_bytes()).hexdigest())
   self.assertEqual(set(manifest['levels']),{'0.5','1.0','1.5','2.0'})
   tile=Image.open(folder/'2.0/1_1.png').copy();self.assertEqual(tile.tobytes(),im.crop((512,512,1024,1024)).tobytes())
if __name__=='__main__':unittest.main()
