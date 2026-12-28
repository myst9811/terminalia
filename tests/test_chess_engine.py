import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from chessboard import engine

AFTER_NF3 = "rnbqkbnr/pppp1ppp/8/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R b KQkq - 1 2"
MATE_IN_ONE = "6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1"


class ParseTest(unittest.TestCase):
    def test_scores_turn_into_whites_view(self):
        line = "info depth 22 seldepth 30 multipv 1 score cp -35 nodes 164464 pv g8f6"
        self.assertEqual(engine.score(line, "b"), (0.35, None))
        self.assertEqual(engine.score(line, "w"), (-0.35, None))
        self.assertEqual(engine.score("info depth 2 score mate 1 pv d1d8", "w"), (None, 1))
        self.assertEqual(engine.score("info depth 9 score mate -2 pv h2h3", "b"), (None, 2))
        self.assertEqual(engine.score("info depth 9 score cp 12 upperbound pv e2e4", "w"), (0.12, None))
        self.assertIsNone(engine.score("info string NNUE evaluation using nn.nnue", "w"))


@unittest.skipUnless(engine.find(), "Stockfish is not installed")
class EngineTest(unittest.TestCase):
    def test_a_real_evaluation(self):
        with engine.Engine(movetime=200) as found:
            pawns, mate = found.evaluate(AFTER_NF3)
            self.assertIsNone(mate)
            self.assertGreater(pawns, -1)
            self.assertLess(pawns, 1.5)
            self.assertEqual(found.evaluate(MATE_IN_ONE), (None, 1))


if __name__ == "__main__":
    unittest.main()
