import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from football import moments

BAR, RSO = "83", "89"
COLORS = {BAR: ("a50044", "004d98")}


def look(events, home=1, away=0, state="in", mid="20"):
    return {"id": mid, "state": state, "events": events,
            "home": {"id": BAR, "short": "Barcelona", "score": home, "winner": False},
            "away": {"id": RSO, "short": "Real Sociedad", "score": away, "winner": False}}


def happen(eid, team, who="Raphinha", minute="51'", kind="goal"):
    return {"id": eid, "kind": kind, "team": team, "who": who, "with": "", "minute": minute}


class MomentsTest(unittest.TestCase):
    def test_first_look_has_no_moments(self):
        self.assertEqual(moments.new(None, look([happen("1", BAR)]), COLORS), [])

    def test_another_match_has_no_moments(self):
        self.assertEqual(moments.new(look([], mid="21"), look([happen("1", BAR)]), COLORS), [])

    def test_goal_for_your_club_is_big(self):
        found = moments.new(look([], 0, 0), look([happen("1", BAR)], 1, 0), COLORS)
        self.assertEqual(found, [{"size": "big", "lines": ["Barcelona", "Raphinha 51'", "1–0"],
                                  "colors": ("a50044", "004d98"), "club": BAR}])

    def test_goal_against_is_a_banner(self):
        found = moments.new(look([], 1, 0), look([happen("2", RSO, "Oyarzabal", "60'")], 1, 1), COLORS)
        self.assertEqual((found[0]["size"], found[0]["lines"]), ("banner", ["Goal, Oyarzabal 60', 1–1"]))

    def test_own_goal_counts_for_the_side_whose_score_rose(self):
        found = moments.new(look([], 0, 0), look([happen("3", RSO, "Zubeldia", "30'", "own")], 1, 0), COLORS)
        self.assertEqual((found[0]["size"], found[0]["club"]), ("big", BAR))

    def test_red_card_and_missed_penalty_are_small(self):
        found = moments.new(look([]), look([happen("4", RSO, "Jon Martín", "67'", "red"),
                                            happen("5", BAR, "Lewandowski", "70'", "miss")]), COLORS)
        self.assertEqual([m["size"] for m in found], ["small", "small"])
        self.assertEqual(found[0]["lines"], ["Red card, Jon Martín 67' (Real Sociedad)"])

    def test_old_events_and_yellow_cards_give_nothing(self):
        old = look([happen("1", BAR)])
        self.assertEqual(moments.new(old, look([happen("1", BAR), happen("6", RSO, kind="yellow")]), COLORS), [])

    def test_at_most_three(self):
        self.assertEqual(len(moments.new(look([], 0, 0), look([happen(str(i), BAR) for i in range(5)], 5, 0), COLORS)), 3)

    def test_full_time_win_in_club_colors(self):
        found = moments.new(look([], 2, 1), look([], 2, 1, "post"), COLORS)
        self.assertEqual(found, [{"size": "banner", "lines": ["Full time: Barcelona 2–1 Real Sociedad"],
                                  "colors": ("a50044", "004d98"), "club": BAR}])

    def test_full_time_loss_is_plain(self):
        self.assertIsNone(moments.new(look([], 0, 1), look([], 0, 1, "post"), COLORS)[0]["colors"])


if __name__ == "__main__":
    unittest.main()
