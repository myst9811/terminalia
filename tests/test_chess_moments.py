import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from chessboard import feed, moments
from chess_samples import PGN, ROUND

PLAYERS = ["Pragg"]


def look():
    found = feed.merge(feed.parse_round(ROUND), feed.parse_pgn(PGN))
    found["games"][1]["status"] = "*"  # the second game is still on in this look
    return found


def move(san, value=None, mate=None):
    return {"san": san, "eval": value, "mate": mate, "clock": None}


class MomentsTest(unittest.TestCase):
    def test_first_look_and_another_round_give_nothing(self):
        later = look()
        later["games"][0]["status"] = "1-0"
        self.assertEqual(moments.new(None, later, PLAYERS), [])
        other = dict(look(), id="R12")
        self.assertEqual(moments.new(other, later, PLAYERS), [])

    def test_a_result_on_the_boards(self):
        old, now = look(), look()
        now["games"][0]["status"] = "1-0"
        self.assertEqual(moments.new(old, now, PLAYERS), [{"size": "banner", "lines": ["Board 1: Carlsen 1–0 Xiong"], "mine": False}])

    def test_a_result_of_your_player(self):
        old, now = look(), look()
        now["games"][1]["status"] = "1-0"
        self.assertEqual(moments.new(old, now, PLAYERS)[0], {"size": "banner", "lines": ["Praggnanandhaa beats Caruana"], "mine": True})
        now["games"][1]["status"] = "½-½"
        self.assertEqual(moments.new(old, now, PLAYERS)[0]["lines"], ["Praggnanandhaa and Caruana draw"])

    def test_a_big_swing(self):
        old, now = look(), look()
        now["games"][0]["moves"] = copy.deepcopy(old["games"][0]["moves"]) + [move("Nf3", 0.3), move("Qh4", -2.4)]
        old["games"][0]["moves"].append(move("Nf3", 0.3))
        self.assertEqual(moments.new(old, now, PLAYERS), [{"size": "small", "lines": ["Big swing on board 1, move 2: +0.3 → −2.4"], "mine": False}])

    def test_small_changes_give_nothing(self):
        old, now = look(), look()
        now["games"][0]["moves"] = old["games"][0]["moves"] + [move("Nf3", 0.9)]
        self.assertEqual(moments.new(old, now, PLAYERS), [])

    def test_a_mate_appearing_is_a_swing(self):
        old, now = look(), look()
        now["games"][0]["moves"] = old["games"][0]["moves"] + [move("Qh5", mate=3)]
        self.assertIn("#3", moments.new(old, now, PLAYERS)[0]["lines"][0])

    def test_at_most_three(self):
        old, now = look(), look()
        for game in old["games"] + now["games"]:
            game["status"] = "*"
        old["games"] += [dict(old["games"][0], id=f"x{i}", board=3 + i) for i in range(4)]
        now["games"] += [dict(now["games"][0], id=f"x{i}", board=3 + i, status="0-1") for i in range(4)]
        self.assertEqual(len(moments.new(old, now, PLAYERS)), 3)


if __name__ == "__main__":
    unittest.main()
