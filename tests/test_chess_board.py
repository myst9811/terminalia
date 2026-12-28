import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from chessboard import board

# Two games of round 10 of the World Rapid 2026, with the final position Lichess gives.
BU = ("Nf3 d5 d4 Nf6 c4 e6 Nc3 Bb4 Qa4+ Nc6 e3 O-O Qc2 Re8 Bd2 Bf8 Be2 dxc4 Bxc4 h6 O-O e5 Qb3 Qd7 Bb5?! exd4 exd4 Qd8?! "
      "Bc4 Be6?? d5 Bg4 dxc6 Bxf3 gxf3 Qxd2 Bxf7+ Kh8 cxb7 Rab8 Bxe8 Bd6 Rfd1 Bxh2+ Kf1 Qg5 Bf7").split()
BU_END = "1r5k/pPp2Bp1/5n1p/6q1/8/1QN2P2/PP3P1b/R2R1K2 b - - 3 24"
DRYGALOV = ("d4 Nf6 c4 e6 Nf3 d5 Nc3 Nbd7 Bf4 Bb4 cxd5 exd5 e3 Ne4 Qc2 g5 Be5 Nxe5 Nxe5 c6 Bd3 f6 Nf3 Qe7 a3 Bxc3+ "
            "bxc3 Nd6 Rb1 h5 Nd2 Be6 O-O h4 e4 h3?! exd5 cxd5 Rfe1 Kf8 c4 Qf7 c5 Nc4?? Nxc4?? dxc4 Bg6 Qd7 Be4?! Bd5 "
            "Bxd5?! Qxd5 Qe4 Qxe4 Rxe4 Re8 Rxe8+ Kxe8 Rxb7 Rh4 c6 Rxd4?? Rb8+ Ke7 gxh3 c3 c7 c2? c8=Q Rd1+ Kg2 c1=Q "
            "Qe8+?!").split()
DRYGALOV_END = "1R2Q3/p3k3/5p2/6p1/8/P6P/5PKP/2qr4 b - - 1 37"


def play(fen, *moves):
    position = board.Position.from_fen(fen)
    for san in moves:
        position, _ = position.play(san)
    return position


class BoardTest(unittest.TestCase):
    def test_fen_round_trip(self):
        self.assertEqual(board.Position.from_fen(board.START).fen(), board.START)
        self.assertEqual(board.Position.from_fen(BU_END).fen(), BU_END)

    def test_squares(self):
        self.assertEqual(board.square("e4"), (4, 3))
        self.assertEqual(board.name((4, 3)), "e4")
        self.assertEqual(board.uci_squares("d7b5"), ((3, 6), (1, 4)))
        self.assertEqual(board.uci_squares(""), ())

    def test_pawn_moves_and_squares(self):
        position, squares = board.Position.from_fen(board.START).play("e4")
        self.assertEqual(squares, ((4, 1), (4, 3)))
        self.assertEqual(position.fen(), "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1")

    def test_en_passant(self):
        position = play(board.START, "e4", "a6", "e5", "d5")
        self.assertEqual(position.passant, (3, 5))
        after = play(position.fen(), "exd6")
        self.assertNotIn((3, 4), after.cells)
        self.assertEqual(after.cells[(3, 5)], "P")

    def test_castling_both_sides(self):
        short = play("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", "O-O")
        self.assertEqual((short.cells[(6, 0)], short.cells[(5, 0)], short.castling), ("K", "R", "kq"))
        long = play("r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1", "O-O-O")
        self.assertEqual((long.cells[(2, 7)], long.cells[(3, 7)], long.castling), ("k", "r", "KQ"))

    def test_promotion_with_check(self):
        position = play("8/4P3/8/8/8/8/8/k6K w - - 0 1", "e8=Q+")
        self.assertEqual(position.cells[(4, 7)], "Q")

    def test_two_pieces_that_could_move(self):
        position = play("k7/8/8/8/8/8/8/KR4R1 w - - 0 1", "Rbd1")
        self.assertEqual((position.cells.get((3, 0)), position.cells.get((1, 0)), position.cells.get((6, 0))), ("R", None, "R"))

    def test_pinned_piece_is_not_the_one(self):
        # Both knights reach d4, but the one on e2 is pinned to its king by the rook on e8.
        position = play("4r2k/8/8/8/8/8/2N1N3/4K3 w - - 0 1", "Nd4")
        self.assertEqual((position.cells.get((3, 3)), position.cells.get((4, 1))), ("N", "N"))

    def test_real_games_end_where_lichess_says(self):
        self.assertEqual(board.replay(BU)[-1][0].fen(), BU_END)
        self.assertEqual(board.replay(DRYGALOV)[-1][0].fen(), DRYGALOV_END)
        self.assertEqual(len(board.replay(BU)), len(BU) + 1)

    def test_a_bad_move_ends_the_game_there(self):
        positions = board.replay(["e4", "e5", "Qh9", "Nc6"])
        self.assertEqual(len(positions), 3)
        self.assertEqual(positions[0][1], None)


if __name__ == "__main__":
    unittest.main()
