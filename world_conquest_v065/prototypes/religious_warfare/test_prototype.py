import unittest
from model import Game


class Rules(unittest.TestCase):
    def game(self):
        g = Game()
        g.ai = lambda: None
        return g

    def test_travel_and_cancel(self):
        g = self.game()
        g.order(0, "move", 1)
        g.tick(); g.tick()
        self.assertEqual(g.envoys[0].centre, 0)
        g.order(0, "withdraw")
        for _ in range(3): g.tick()
        self.assertEqual((g.envoys[0].centre, g.envoys[0].action), (0, "idle"))

    def test_cost_busy_and_affordability(self):
        g = self.game()
        g.order(0, "invest")
        self.assertEqual(g.money[0], 55)
        with self.assertRaises(ValueError): g.order(0, "preach")
        g.money[1] = 0
        with self.assertRaises(ValueError): g.order(2, "invest")

    def test_share_conservation_and_defence(self):
        a, b = self.game(), self.game()
        for g in (a,b):
            g.envoys[2].centre = 0
            g.order(0, "preach")
        b.order(2, "defend")
        for _ in range(5): a.tick(); b.tick()
        self.assertGreater(a.centres[0].share, b.centres[0].share)
        self.assertGreater(b.centres[0].share, 70)
        self.assertEqual(sum((b.centres[0].share, 100-b.centres[0].share)), 100)

    def test_investment_finishes_once(self):
        g = self.game()
        g.order(0, "invest")
        for _ in range(9): g.tick()
        self.assertEqual(g.centres[0].institutions, [1,0])

    def test_debate_expels_without_ownership_change(self):
        g = self.game()
        g.envoys[2].centre = 0
        g.envoys[2].conviction = 30
        g.order(0, "debate")
        for _ in range(3): g.tick()
        self.assertEqual(g.envoys[2].action, "withdraw")
        self.assertEqual(g.centres[0].owner, "ENGR")

    def test_no_absent_rival_and_low_conviction(self):
        g = self.game()
        with self.assertRaises(ValueError): g.order(0, "debate")
        g.envoys[0].conviction = 10
        with self.assertRaises(ValueError): g.order(0, "preach")
        g.order(0, "withdraw")
        for _ in range(3): g.tick()
        self.assertEqual(g.envoys[0].conviction, 45)

    def test_income_symmetry(self):
        g = self.game()
        for _ in range(10): g.tick()
        self.assertEqual(g.money, [98,98])

    def test_full_game_bounded_deterministic_and_final(self):
        a,b = Game(), Game()
        for _ in range(100): a.tick(); b.tick()
        self.assertEqual(a.day, 90)
        self.assertEqual(a.log, b.log)
        self.assertTrue(all(0 <= c.share <= 100 for c in a.centres))
        self.assertTrue(all(m >= 0 for m in a.money))
        self.assertAlmostEqual(a.score(0)+a.score(1), 100)
        self.assertIsNotNone(a.winner)
        self.assertTrue(any("envoy 3:" in line for line in a.log))
        with self.assertRaises(ValueError): a.order(0, "withdraw")


if __name__ == "__main__":
    unittest.main()
