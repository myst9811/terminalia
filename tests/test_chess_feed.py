import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from chessboard import feed
from chess_samples import PGN, ROUND, STANDINGS, TOP, TOUR


class EventsTest(unittest.TestCase):
    def test_only_elite_and_major_once_per_group(self):
        events = feed.parse_events(TOP)
        self.assertEqual([e["name"] for e in events["live"]], ["World Rapid 2026", "Cracovia 2026 | Group A"])
        self.assertEqual([e["name"] for e in events["upcoming"]], ["Tata Steel Masters 2027"])
        self.assertEqual([e["name"] for e in events["recent"]], ["London Classic 2026"])

    def test_event_fields(self):
        rapid = feed.parse_events(TOP)["live"][0]
        self.assertEqual((rapid["id"], rapid["tier"], rapid["location"], rapid["start"], rapid["end"]),
                         ("A1", 5, "Istanbul, Türkiye", 60, 120))
        self.assertEqual(rapid["round"], {"id": "R11", "name": "Round 11", "ongoing": True, "starts": 60, "finished": False})

    def test_find_event(self):
        events = feed.parse_events(TOP)
        self.assertEqual(feed.find_event(events, ["tata"])["id"], "T1")
        self.assertEqual(feed.find_event(events, ["world", "rapid"])["id"], "A1")
        self.assertIsNone(feed.find_event(events, ["candidates"]))

    def test_tour(self):
        tour = feed.parse_tour(TOUR)
        self.assertEqual((tour["group"], tour["default"], [r["id"] for r in tour["rounds"]]), ("World Rapid 2026", "R11", ["R10", "R11", "R12"]))
        self.assertEqual(tour["parts"], [("A1", "Rapid | Open | Boards 1-30"), ("A2", "Rapid | Women")])
        self.assertEqual((tour["rounds"][0]["finished"], tour["rounds"][1]["ongoing"], tour["rounds"][2]["starts"]), (True, True, 3))

    def test_a_finished_event_opens_on_its_last_round(self):
        done = copy.deepcopy(TOUR)
        for found in done["rounds"]:
            found.update(finished=True, ongoing=None)
        done["defaultRoundId"] = "R10"  # Lichess points a finished event at its first round
        self.assertEqual(feed.parse_tour(done)["default"], "R12")
        self.assertEqual(feed.parse_tour(TOUR)["default"], "R11")  # the round being played

    def test_missing_fields_do_not_crash(self):
        self.assertEqual(feed.parse_events({}), {"live": [], "upcoming": [], "recent": []})
        self.assertEqual(feed.parse_tour({})["rounds"], [])
        self.assertEqual(feed.parse_round({})["games"], [])


class RoundTest(unittest.TestCase):
    def test_round_games(self):
        found = feed.parse_round(ROUND, loaded=100)
        first, second = found["games"]
        self.assertEqual((found["id"], found["ongoing"], found["loaded"]), ("R11", True, 100))
        self.assertEqual((first["board"], first["turn"], first["last"], first["status"], first["think"]), (1, "w", "e7e5", "*", 4))
        self.assertEqual(first["white"], {"name": "Carlsen, Magnus", "title": "GM", "rating": 2792, "fed": "NOR", "clock": 905.0})
        self.assertEqual(second["status"], "½-½")

    def test_pgn(self):
        games = feed.parse_pgn(PGN)
        self.assertEqual([g["id"] for g in games], ["g1", "g2"])
        self.assertEqual(games[0]["moves"], [{"san": "e4", "eval": 0.3, "mate": None, "clock": 905.0},
                                             {"san": "e5", "eval": 0.25, "mate": None, "clock": 899.0}])
        self.assertEqual((games[1]["moves"][1]["mate"], games[1]["moves"][2]["san"], games[1]["moves"][2]["clock"]), (-3, "c4?!", 3723.5))
        self.assertEqual((games[0]["tags"]["Opening"], games[1]["result"]), ("King's Pawn Game", "½-½"))

    def test_merge_puts_moves_on_games(self):
        found = feed.parse_round(ROUND)
        feed.merge(found, feed.parse_pgn(PGN))
        self.assertEqual([len(g["moves"]) for g in found["games"]], [2, 3])
        self.assertEqual(found["games"][0]["tags"]["ECO"], "C20")

    def test_merge_trusts_the_moves_over_a_late_position(self):
        late = copy.deepcopy(ROUND)
        late["games"][0]["fen"], late["games"][0]["lastMove"] = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1", "e2e4"
        game = feed.merge(feed.parse_round(late), feed.parse_pgn(PGN))["games"][0]
        self.assertEqual((game["fen"], game["turn"], game["last"]),
                         ("rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2", "w", "e7e5"))

    def test_merge_keeps_the_position_when_a_move_cannot_be_read(self):
        broken = feed.parse_pgn(PGN.replace("1... e5", "1... Qh9"))
        game = feed.merge(feed.parse_round(ROUND), broken)["games"][0]
        self.assertEqual(game["fen"], ROUND["games"][0]["fen"])

    def test_cloud_answer(self):
        self.assertEqual(feed.parse_cloud({"pvs": [{"moves": "h7h6", "cp": 115}]}), (1.15, None))
        self.assertEqual(feed.parse_cloud({"pvs": [{"moves": "d8h4", "mate": -3}]}), (None, -3))
        self.assertIsNone(feed.parse_cloud({}))

    def test_evaluations_from_the_cloud_fill_moves_latest_first(self):
        found = feed.merge(feed.parse_round(ROUND), feed.parse_pgn(PGN))
        game = found["games"][0]
        for move in game["moves"]:
            move["eval"] = None  # as during a live game
        self.assertEqual(len(game["fens"]), 2)
        latest = game["fens"][-1]
        self.assertEqual(feed.next_unknown(game, {}), latest)
        known = {feed.key(latest): (1.15, None)}
        feed.apply_evals(game, known)
        self.assertEqual((game["moves"][-1]["eval"], game["moves"][0]["eval"]), (1.15, None))
        self.assertEqual(feed.next_unknown(game, known), game["fens"][0])
        known[feed.key(game["fens"][0])] = None  # nobody has looked at it: not asked again
        self.assertIsNone(feed.next_unknown(game, known))

    def test_standings(self):
        rows = feed.parse_standings(STANDINGS)
        self.assertEqual([r["name"] for r in rows], ["Ahmad, Khagan", "Erigaisi Arjun"])
        self.assertEqual({k: rows[0][k] for k in ("rank", "score", "played", "performance", "fed")},
                         {"rank": 1, "score": 7.5, "played": 10, "performance": 2811, "fed": "AZE"})
        self.assertEqual(feed.parse_standings({"error": "not found"}), [])


if __name__ == "__main__":
    unittest.main()
