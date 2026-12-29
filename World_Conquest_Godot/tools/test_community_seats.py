"""Validate opening community seats, neutral settlements and the country picker."""
from collections import Counter, defaultdict
from pathlib import Path
import hashlib
import json
import unittest

from community_seats import seat_limits


ROOT = Path(__file__).resolve().parents[1]


class CommunitySeats(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = (ROOT / 'data/scenarios/japan_1400/campaign_frontier.json').read_bytes()
        world = json.loads(source)
        cls.preview = json.loads((ROOT / 'Assets/campaign_previews/japan_1400/index.json').read_bytes())
        cls.digest = hashlib.sha256(source).hexdigest()
        cls.ps = world['provinces']
        cls.co = world['countries']
        cls.limits = seat_limits(cls.co)
        cls.owned = defaultdict(set)
        for k,p in cls.ps.items():
            if not p['water'] and p.get('habitable') and not p.get('impassable'):
                cls.owned[p['owner']].add(k)

    def test_seats(self):
        for tag,limit in self.limits.items():
            seat = self.co[tag]['capital']
            home = self.owned[tag]
            self.assertIn(seat,home,tag)
            self.assertLessEqual(len(home),limit,tag)
            seen = {seat}
            for _ in range(limit-1):
                for k in list(seen):
                    p = self.ps[k]
                    seen.update(n for n in p.get('travel_neighbors',p['neighbors'])
                                if n in home and n not in p.get('ferry_neighbors',{}))
            self.assertSetEqual(seen,home,tag)
            for k in home:
                self.assertEqual(self.ps[k].get('community_home'),tag,k)
                self.assertIn(tag,self.ps[k]['cores'],k)
                self.assertEqual(self.ps[k]['controller'],tag,k)
        print('Community start sizes',dict(Counter(len(self.owned[t]) for t in self.limits)))

    def test_frontiers(self):
        neutral = self.owned['Neutral']
        self.assertEqual(len(neutral),3462)
        isolated = {t for t in self.limits if not any(n in neutral
                    for k in self.owned[t] for n in self.ps[k]['neighbors'])}
        self.assertEqual(isolated,{'SYAP','SCHM','SKIR','SSAM'})
        sites = set()
        for k in neutral:
            p = self.ps[k]
            self.assertEqual(p['controller'],'Neutral',k)
            for key in ('cores','claims','buildings','seed_workforce_buildings'):
                self.assertFalse(p.get(key),k)
            if p['rural'] + p['urban'] == 0:
                sites.add(p['name'])
            else:
                for kind in ('cultures','religions'):
                    self.assertAlmostEqual(sum(p['demographics'][kind].values()),100.,places=2,msg=k)
        self.assertEqual(len(sites),7)
        home = self.owned['SEOR']
        stock = sum(max(0,self.ps[k]['rural']-100) for k in home)
        self.assertTrue(any(n in neutral and stock >= max(100,2*(self.ps[n]['rural']+self.ps[n]['urban']))
                            for k in home for n in self.ps[k]['neighbors']))

    def test_picker(self):
        self.assertEqual(self.preview['map_sha256'],self.digest)
        points = self.preview['country_points']
        self.assertNotIn('Neutral',points)
        for row in self.preview['locations']:
            if row:
                self.assertEqual(row['owner'],self.ps[row['province']]['owner'],row['province'])
        for t in self.limits:
            self.assertIn(t,points,t)


if __name__ == '__main__':
    unittest.main()
