import os
import sys
import time
import unittest

os.environ["TZ"] = "UTC"
time.tzset()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from cricket.canvas import width
from chessboard import board, feed, views
from chess_samples import PGN, ROUND, STANDINGS, TOP, TOUR

NOW = 100.0


def length(parts):
    return sum(width(p[0]) for p in parts)


def text(parts):
    return "".join(p[0] for p in parts)


def a_round():
    return feed.merge(feed.parse_round(ROUND, loaded=NOW - 2), feed.parse_pgn(PGN))


class PiecesTest(unittest.TestCase):
    def test_numbers(self):
        self.assertEqual([views.clock_text(s) for s in (None, 59.9, 905, 3723.5)], ["", "0:59", "15:05", "1:02:03"])
        self.assertEqual([views.points(s) for s in (7.5, 8.0, 0.5, None)], ["7½", "8", "½", ""])
        move = {"san": "e4", "eval": -2.4, "mate": None, "clock": None}
        self.assertEqual((views.eval_text(move), views.eval_text(dict(move, mate=3)), views.eval_text(None)), ("−2.4", "#3", ""))

    def test_share(self):
        self.assertEqual(views.share(None), 0.5)
        self.assertGreater(views.share({"eval": 2.0, "mate": None}), 0.7)
        self.assertEqual(views.share({"eval": None, "mate": -2}), 0.0)

    def test_the_bar_keeps_the_latest_known_evaluation(self):
        moves = [{"san": s, "eval": e, "mate": None, "clock": None} for s, e in (("e4", 0.3), ("e5", None), ("Nf3", None))]
        self.assertEqual(views.known(moves, 3), (moves[0], 1))  # nothing newer is known yet
        self.assertEqual(views.known(moves, 1), (moves[0], 1))
        self.assertEqual(views.known(moves, 0), (None, 0))
        moves[2]["eval"] = 0.5
        self.assertEqual(views.known(moves, 3), (moves[2], 3))

    def test_clock_runs_for_the_side_to_move(self):
        game = a_round()["games"][0]  # white to move, 905 s, 4 s thought before loading, loaded 2 s ago
        self.assertEqual(views.remaining(game, "w", NOW, NOW - 2), 899.0)
        self.assertEqual(views.remaining(game, "b", NOW, NOW - 2), 899.0)  # black's own clock, standing still


class BoardTest(unittest.TestCase):
    def test_small_board(self):
        rows = views.board_lines(board.Position.from_fen(board.START).cells, wide=2, tall=1, labels=False)
        self.assertEqual(len(rows), 8)
        self.assertTrue(all(length(r) == 16 for r in rows))
        self.assertEqual(text(rows[0]).replace(" ", ""), "♜♞♝♛♚♝♞♜")
        self.assertEqual(rows[0][0][1], views.BLACK_PIECE)

    def test_large_flipped_board_with_labels(self):
        rows = views.board_lines(board.Position.from_fen(board.START).cells, flip=True, wide=4, tall=2, labels=True)
        self.assertEqual(len(rows), 17)
        self.assertTrue(text(rows[1]).startswith("1 "))
        self.assertTrue(all(length(r) == 34 for r in rows))

    def test_pixel_board(self):
        rows = views.pixel_board_lines(board.Position.from_fen(board.START).cells)
        self.assertEqual(len(rows), 33)
        self.assertTrue(all(length(r) == 66 for r in rows))
        self.assertIn("▀▀▀▀▀▀", text(rows[3]))  # the foot of each black piece on rank 8
        self.assertTrue(text(rows[2]).startswith("8 "))  # the rank on the middle row of its squares
        self.assertTrue(text(rows[32]).strip().startswith("a"))

    def test_squares_only_when_pictures_show_the_pieces(self):
        rows = views.pixel_board_lines(board.Position.from_fen(board.START).cells, drawn=False)
        self.assertEqual(len(rows), 33)
        self.assertFalse(any(c in text(r) for r in rows for c in "▀▄█"))
        self.assertEqual(views.board_origin(), (1, 2))  # board rows start one line down, squares two columns in

    def test_pixels_need_room(self):
        self.assertTrue(views.uses_pixels(104, 40))
        self.assertFalse(views.uses_pixels(103, 40))
        self.assertFalse(views.uses_pixels(150, 39))
        self.assertFalse(views.uses_pixels(150, None))

    def test_pieces_are_well_formed(self):
        for kind, rows in views.PIECES.items():
            self.assertEqual((len(rows), {len(r) for r in rows}), (8, {8}), kind)

    def test_squares_contrast(self):
        def light(color):
            r, g, b = (int(color[i:i + 2], 16) for i in (0, 2, 4))
            return 0.299 * r + 0.587 * g + 0.114 * b
        self.assertGreater(light(views.LIGHT) - light(views.DARK_SQUARE), 60)
        self.assertGreater(light(views.WHITE_PIECE) - light(views.LIGHT), 40)
        self.assertGreater(light(views.DARK_SQUARE) - light(views.BLACK_PIECE), 60)

    def test_last_move_is_tinted(self):
        rows = views.board_lines({}, last=((4, 1), (4, 3)), wide=2, tall=1, labels=False)
        self.assertNotEqual(rows[4][4][3], rows[4][2][3])  # e4 tinted, c4 not


class ScreensTest(unittest.TestCase):
    def test_events(self):
        lines = views.events(feed.parse_events(TOP), NOW, 100)
        self.assertEqual([p[0][0] for p, t in lines if p and not t], ["Live", "Upcoming", "Recent"])
        self.assertEqual([t[1]["id"] for _, t in lines if t], ["A1", "C1", "T1", "P1"])
        for parts, _ in lines:
            self.assertLessEqual(length(parts), 100)

    def test_card_is_square_and_marks_your_player(self):
        game = a_round()["games"][1]
        lines = views.card_lines(game, ["Pragg"], NOW, NOW)
        self.assertEqual(len(lines), 12)
        self.assertTrue(all(length(line) == views.CARD for line in lines))
        self.assertIn("½–½", text(lines[11]))

    def test_grid_puts_your_players_first_and_fits(self):
        found = a_round()
        self.assertEqual([g["id"] for g in views.order(found, ["Pragg"])], ["g2", "g1"])
        for room in (80, 120, 160):
            for parts, _ in views.grid(found, ["Pragg"], NOW, room):
                self.assertLessEqual(length(parts), room)
        self.assertEqual(views.grid(found, [], NOW, 160)[0][1][0], "columns")
        self.assertEqual(views.grid(found, [], NOW, 30)[0][1], ("game", "g1"))

    def test_standings_and_rounds(self):
        lines = views.standings(feed.parse_standings(STANDINGS), ["Ahmad"], 100)
        self.assertIn("7½", text(lines[2][0]))
        self.assertTrue(any(len(p) > 3 and p[3] == views.DARK for p in lines[2][0]))
        rounds = views.rounds(feed.parse_tour(TOUR), NOW, 100)
        self.assertEqual([t for _, t in rounds], [("round", "R10"), ("round", "R11"), ("round", "R12")])
        self.assertIn("live", text(rounds[1][0]))

    def test_parts(self):
        self.assertEqual([t for _, t in views.parts(feed.parse_tour(TOUR), 80) if t], [("part", "A1"), ("part", "A2")])

    def test_game_view(self):
        game = a_round()["games"][0]
        positions = board.replay([m["san"] for m in game["moves"]])
        for at in (None, 0, 1):
            lines = views.game(game, positions, at, False, ["Pragg"], NOW, NOW - 2, 100)
            for parts, _ in lines:
                self.assertLessEqual(length(parts), 100)
        big = views.game(game, positions, None, False, [], NOW, NOW - 2, 150, height=40)
        small = views.game(game, positions, None, False, [], NOW, NOW - 2, 150, height=30)
        self.assertEqual(len(big), 36)  # pixel pieces in 40 rows: two players, 33 board rows, the evaluation
        beside = "\n".join(text(p) for p, _ in big)
        self.assertIn("King's Pawn Game", beside)  # the opening and the graph go beside the board, not below
        self.assertIn("Evaluation", beside)
        self.assertLess(len(small), 30)  # symbols otherwise
        for parts, _ in big:
            self.assertLessEqual(length(parts), 150)
        shown = "\n".join(text(p) for p, _ in views.game(game, positions, None, False, [], NOW, NOW - 2, 100))
        self.assertIn("Carlsen, Magnus", shown)
        self.assertIn("King's Pawn Game", shown)
        self.assertIn("e5", shown)

    def test_game_text(self):
        found = a_round()
        self.assertEqual(views.game_text(found["games"][1]), "Praggnanandhaa ½–½ Caruana")
        self.assertEqual(views.game_text(found["games"][0]), "Carlsen v Xiong  +0.2  move 1")


if __name__ == "__main__":
    unittest.main()
