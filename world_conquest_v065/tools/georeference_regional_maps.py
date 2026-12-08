"""Optional research utility: register regional raster crops against world raster.
Requires numpy and Pillow in the research environment, never in game runtime.
"""
import argparse,hashlib,json,sys
from pathlib import Path
parser=argparse.ArgumentParser();parser.add_argument('--vendor',type=Path);args=parser.parse_args()
if args.vendor:sys.path.insert(0,str(args.vendor))
import numpy as np
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
world=np.asarray(Image.open(ROOT/'assets/backgrounds/world_1400_background.png').convert('RGB'));world=(world[:,:,0]>30).astype('uint8');results={}
for scenario,initial in [('europe_1400',[.2055,1398.8,.195,189.83]),('north_america',[.44145,55.63,.36648,121.2])]:
 im=np.asarray(Image.open(ROOT/f'assets/backgrounds/{scenario}_background.png').convert('RGB'));xx,yy=np.meshgrid(np.arange(15,3000,20),np.arange(15,1620,20));expected=(im[yy,xx,0]>30).astype('uint8').ravel();xx=xx.ravel();yy=yy.ravel()
 def loss(p):
  xi=np.clip(np.rint(p[0]*xx+p[1]).astype(int),0,2999);yi=np.clip(np.rint(p[2]*yy+p[3]).astype(int),0,1619)
  return float(np.mean(world[yi,xi]!=expected))
 p=list(initial)
 for width in (35,16,8,3,1,.3):
  for repeat in range(3):
   for axis in range(4):
    step=width/(3000 if axis==0 else 1620 if axis==2 else 1);candidates=[]
    for delta in np.linspace(-step,step,21):
     q=p.copy();q[axis]+=delta;candidates.append((loss(q),q))
    p=min(candidates,key=lambda x:x[0])[1]
 results[scenario]=dict(zip(('x_scale','x_offset','y_scale','y_offset'),map(float,p)));results[scenario]['sample_disagreement']=loss(p)
results['method']='Land/sea-mask registration of regional backgrounds against the georeferenced world background; affine crop transform. Pixel-resampling coastlines introduce residual error.'
results['background_sha256']={s:hashlib.sha256((ROOT/f'assets/backgrounds/{s}_background.png').read_bytes()).hexdigest() for s in ('world_1400','europe_1400','north_america')}
(ROOT/'data/regional_georeference.json').write_text(json.dumps(results,indent=2)+'\n')
print(json.dumps(results,indent=2))
