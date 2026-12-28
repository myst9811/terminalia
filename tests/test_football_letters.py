import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from cricket.canvas import GLYPHS
from football import letters  # noqa: F401


class LettersTest(unittest.TestCase):
    def test_new_letters_are_well_formed(self):
        for letter in "ABGMPVYÇ":
            rows = GLYPHS[letter]
            self.assertEqual(len(rows), 8, letter)
            self.assertEqual(len(set(map(len, rows))), 1, letter)

    def test_words_for_moments_can_be_drawn(self):
        for word in ("GOAL", "BARÇA", "CHELSEA", "CITY", "FULL TIME"):
            self.assertTrue(all(c in GLYPHS for c in word), word)


if __name__ == "__main__":
    unittest.main()
