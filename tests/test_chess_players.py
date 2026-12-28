import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from chessboard import players


class PlayersTest(unittest.TestCase):
    def test_matches(self):
        self.assertTrue(players.matches("Pragg", "Praggnanandhaa R"))
        self.assertTrue(players.matches("Carlsen", "Carlsen, Magnus"))
        self.assertTrue(players.matches("Magnus Carlsen", "Carlsen, Magnus"))
        self.assertTrue(players.matches("Hou Yifan", "Hou, Yifan"))
        self.assertTrue(players.matches("gukesh", "Gukesh D"))
        self.assertTrue(players.matches("Bu", "Bu, Xiangzhi"))
        self.assertTrue(players.matches("Alireza", "Firouzja, Alireza"))
        self.assertFalse(players.matches("Car", "Carlsen, Magnus"))
        self.assertFalse(players.matches("Gukesh", "Carlsen, Magnus"))
        self.assertFalse(players.matches("", "Carlsen, Magnus"))

    def test_followed(self):
        self.assertTrue(players.followed("Praggnanandhaa R", ["Gukesh", "Pragg"]))
        self.assertFalse(players.followed("Caruana, Fabiano", ["Gukesh", "Pragg"]))

    def test_short(self):
        self.assertEqual([players.short(n) for n in ("Carlsen, Magnus", "Praggnanandhaa R", "Erigaisi Arjun", "Ding")],
                         ["Carlsen", "Praggnanandhaa", "Erigaisi", "Ding"])


if __name__ == "__main__":
    unittest.main()
