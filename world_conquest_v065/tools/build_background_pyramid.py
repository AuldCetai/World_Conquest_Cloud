"""Rebuild derived tiles for maintained maps; preserve every master background."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core.background_pyramid import build_pyramid
from core.map_data import read_map_records


def main():
    root=Path(__file__).resolve().parents[1]
    for scenario in ('world_1401_1350','japan_1400'):
        width,height,_=read_map_records(root/'maps'/scenario/'wc_world_map.txt')
        source=root/'assets/backgrounds'/f'{scenario}_background.png'
        print(scenario,flush=True)
        build_pyramid(source,source.parent/'tiles'/source.stem,(width,height))
        print('Complete',flush=True)


if __name__=='__main__':main()
