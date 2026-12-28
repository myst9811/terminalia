import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from football import clubs

TEAMS = [("359", "Arsenal"), ("86", "Real Madrid"), ("1068", "Atlético Madrid"), ("382", "Manchester City"),
         ("360", "Manchester United")]
MINE = [("83", "Barcelona"), ("363", "Chelsea"), ("382", "Manchester City")]


class NamesTest(unittest.TestCase):
    def test_norm(self):
        self.assertEqual(clubs.norm("FC Barcelona"), "barcelona")
        self.assertEqual(clubs.norm("Barça"), "barca")
        self.assertEqual(clubs.norm("Atlético  Madrid"), "atletico madrid")

    def test_known_and_nicknames(self):
        self.assertEqual([clubs.known(n) for n in ("Barcelona", "barca", "Chelsea", "Man City", "Manchester City", "Arsenal")],
                         ["83", "83", "363", "382", "382", None])

    def test_resolve(self):
        self.assertEqual(clubs.resolve("arsenal fc", TEAMS), "359")
        self.assertEqual(clubs.resolve("Atletico Madrid", TEAMS), "1068")
        self.assertIsNone(clubs.resolve("Madrid", TEAMS))  # two teams
        self.assertEqual(clubs.resolve("united", TEAMS), "360")
        self.assertIsNone(clubs.resolve("Juventus", TEAMS))

    def test_suggest(self):
        self.assertEqual(clubs.suggest("Arsenl", TEAMS), ["Arsenal"])

    def test_find(self):
        self.assertEqual([clubs.find([w], MINE) for w in ("barca", "blues", "city", "chelsea", "arsenal")],
                         ["83", "363", "382", "363", None])

    def test_mentions(self):
        self.assertTrue(clubs.mentions("Man City beat Spurs", ["Manchester City"]))
        self.assertTrue(clubs.mentions("Barça sign a striker", ["Barcelona"]))
        self.assertFalse(clubs.mentions("City of London news", ["Manchester City"]))


class ColorsAndLeaguesTest(unittest.TestCase):
    def test_colors(self):
        self.assertEqual(clubs.colors("83", "Barcelona", {"football": {}}), ("a50044", "004d98"))
        self.assertEqual(clubs.colors("1", "Arsenal", {"football": {}}), clubs.DEFAULT_COLORS)
        own = {"football": {"colors": {"Arsenal": ["#EF0107", "ffffff"], "Barça": ["zz", "ffffff"]}}}
        self.assertEqual(clubs.colors("1", "Arsenal", own), ("ef0107", "ffffff"))
        self.assertEqual(clubs.colors("83", "Barcelona", own), ("a50044", "004d98"))  # a broken one is ignored

    def test_leagues(self):
        self.assertEqual([clubs.league_code(n) for n in ("La Liga", "premier league", "Champions League", "ita.1", "Eredivisie")],
                         ["esp.1", "eng.1", "uefa.champions", "ita.1", None])
        self.assertEqual(clubs.league_name("esp.1", "Spanish LALIGA"), "La Liga")
        self.assertEqual(clubs.league_name("ned.1", "Dutch Eredivisie"), "Dutch Eredivisie")


if __name__ == "__main__":
    unittest.main()
