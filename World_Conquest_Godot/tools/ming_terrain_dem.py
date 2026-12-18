"""Prepare the Ming relief survey from Terrarium z8 tiles. Offline once obtained."""
import argparse
from pathlib import Path
import numpy as np
from PIL import Image

REGION = Path(__file__).resolve().parents[1] / "data/regions/ming"
X, Y = range(195,219), range(92,117)

def load_tile(f):
    rgb = np.asarray(Image.open(f).convert('RGB'),np.int32)
    assert rgb.shape == (256,256,3)
    h = rgb[...,0]*256 + rgb[...,1] + (rgb[...,2] + 128)//256 - 32768
    return np.clip(h,0,8000).astype('<u2')

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sources',type=Path,nargs='+',help='Source directories containing 8-X-Y.png')
    parser.add_argument('--region',type=Path,default=REGION)
    args = parser.parse_args()
    args.region.mkdir(parents=True,exist_ok=True)
    tiles = {}
    for y in Y:
        for x in X:
            name = f"8-{x}-{y}.png"
            path = next((p/name for p in args.sources if (p/name).is_file()),None)
            if path is None:
                raise FileNotFoundError(name)
            tiles[f"{x}-{y}"] = load_tile(path)
    print("tiles",len(tiles),"max altitude",max(h.max() for h in tiles.values()))
    temp = args.region/"heights_pending.npz"
    np.savez_compressed(temp,**tiles)
    temp.replace(args.region/"heights.npz")

if __name__ == "__main__":
    main()
