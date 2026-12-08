"""Charted island connections reveal water only; military FoW remains independent."""
import json,unittest
from pathlib import Path
from core.intelligence import RegionCatalog,Intelligence
from core.map_data import read_map_records

ROOT=Path(__file__).resolve().parents[1]

class SeaChartTests(unittest.TestCase):
    def fixture(self):
        rows=read_map_records(ROOT/'maps/world_1401_1350/wc_world_map.txt')[2]
        t={p:(x,y,c) for p,c,x,y,o,n in rows};n={r[0]:r[5] for r in rows}
        config=json.loads((ROOT/'data/scenarios/regions.json').read_text())['maps']['world_1401_1350']
        return t,n,config,RegionCatalog(config,t)
    def test_west_europe_charts_iceland_and_a_connected_sea_path_without_oceans(self):
        t,neighbors,config,catalog=self.fixture()
        home=next(p for p in config['regions']['West Europe']['provinces'] if t[p][2] not in ('Sea Zone','Ocean'))
        known=catalog.starting_provinces(home)
        iceland={p for p,(x,y,c) in t.items() if c not in ('Sea Zone','Ocean') and -26<x/3000*360-180<-12 and 62<90-y/1620*180<68}
        self.assertTrue(iceland);self.assertTrue(iceland<=known)
        chart={p for p in known if t[p][2]=='Sea Zone'}
        self.assertFalse({p for p in known if t[p][2]=='Ocean'})
        start={n for p in iceland for n in neighbors[p] if n in chart};seen=set(start);todo=list(start)
        while todo:
            for n in set(neighbors[todo.pop()])&chart-seen:seen.add(n);todo.append(n)
        self.assertGreater(len(seen),len(start))
        self.assertTrue(any(n in known-iceland and t[n][2] not in ('Sea Zone','Ocean') for p in seen for n in neighbors[p]))
        central={p for p in config['regions']['Central Africa']['provinces'] if t[p][2] not in ('Sea Zone','Ocean')}
        self.assertFalse(central&known)
    def test_charted_distant_water_does_not_grant_military_sight(self):
        t,neighbors,config,catalog=self.fixture();home=next(p for p in config['regions']['West Europe']['provinces'] if t[p][2] not in ('Sea Zone','Ocean'))
        state=Intelligence();controllers={p:0 if p==home else 1 for p in t}
        state.update(0,t,neighbors,controllers,{},[],lambda a,b:False,{},catalog,home,True)
        chart=set(config['initial_known_water']['West Europe'])
        self.assertTrue(chart<=state.known);self.assertTrue(chart-state.visible)
    def test_invalid_charts_cannot_reveal_unknown_land_or_oceans(self):
        t={'A':(0,0,'Europe'),'O':(1,0,'Ocean')}
        for province in ('A','O','Missing'):
            config=dict(regions={'home':dict(name='Home',color='#123456',provinces=['A','O'])},initial_known_water={'home':[province]})
            with self.assertRaises(ValueError):RegionCatalog(config,t)

if __name__=='__main__':unittest.main()
