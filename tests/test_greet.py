import datetime
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from rice import greet

AT = datetime.datetime(2026, 12, 28, 14, 30)  # a Monday afternoon


class FillTest(unittest.TestCase):
    def test_part_of_day(self):
        self.assertEqual([greet.part_of_day(h) for h in (4, 5, 11, 12, 16, 17, 21, 22)],
                         ["night", "morning", "morning", "afternoon", "afternoon", "evening", "evening", "night"])

    def test_hello_has_no_good_night(self):
        self.assertEqual(greet.hello(9), "Good morning")
        self.assertEqual(greet.hello(23), "Hello")

    def test_away_text(self):
        self.assertEqual(greet.away_text(30), "1 minute")
        self.assertEqual(greet.away_text(40 * 60), "40 minutes")
        self.assertEqual(greet.away_text(3600), "1 hour")
        self.assertEqual(greet.away_text(5 * 3600 + 59 * 60), "5 hours")
        self.assertEqual(greet.away_text(3 * 86400), "3 days")

    def test_clock(self):
        self.assertEqual(greet.clock(datetime.datetime(2026, 1, 1, 2, 5)), "2 a.m.")
        self.assertEqual(greet.clock(datetime.datetime(2026, 1, 1, 0, 5)), "12 a.m.")
        self.assertEqual(greet.clock(datetime.datetime(2026, 1, 1, 13, 0)), "1 p.m.")

    def test_fill_with_name(self):
        self.assertEqual(greet.fill("{hello}, {name}. Happy {weekday}.", "Shannen", AT, 0),
                         "Good afternoon, Shannen. Happy Monday.")

    def test_fill_without_name_drops_it_cleanly(self):
        self.assertEqual(greet.fill("Oh, it's you again, {name}.", "", AT, 0), "Oh, it's you again.")

    def test_fill_survives_stray_braces(self):
        self.assertEqual(greet.fill("a {thing} and {", "Shannen", AT, 0), "a {thing} and {")
        self.assertEqual(greet.fill("a {thing}", "Shannen", AT, 0), "a {thing}")


def profile(name="Shannen", quotes=(), mix=None, warm=(), cheeky=()):
    return {"name": name, "greet": {"break_minutes": 30, "quotes": list(quotes), "warm": list(warm),
                                    "cheeky": list(cheeky), "mix": mix or {"warm": 70, "cheeky": 20, "quote": 10}}}


def kinds(p, now, draws=2000, away=3600):
    rng, found = random.Random(7), {"warm": 0, "cheeky": 0, "quote": 0}
    cheeky = set(greet.CHEEKY + greet.NIGHT + p["greet"]["cheeky"])
    for _ in range(draws):
        lines, key = greet.choose(p, now, away, False, [], rng)
        found["quote" if len(lines) == 2 else "cheeky" if key in cheeky else "warm"] += 1
    return {k: v / draws for k, v in found.items()}


class ChooseTest(unittest.TestCase):
    def test_first_of_the_day_is_a_warm_hello(self):
        lines, key = greet.choose(profile(), AT, 5 * 3600, True, [], random.Random(1))
        self.assertIn(key, greet.FIRST)
        self.assertTrue(lines[0].startswith("Good afternoon, Shannen."))

    def test_first_of_the_day_before_five_counts_as_night(self):
        late = datetime.datetime(2026, 12, 28, 2, 0)
        _, key = greet.choose(profile(), late, 2 * 3600, True, [], random.Random(1))
        self.assertNotIn(key, greet.FIRST)

    def test_long_break_is_welcome_back(self):
        lines, key = greet.choose(profile(), AT, 4 * 3600, False, [], random.Random(1))
        self.assertIn(key, greet.WELCOME)
        self.assertIn("4 hours", lines[0])

    def test_mix_is_followed(self):
        share = kinds(profile(quotes=["Q"]), AT)
        self.assertAlmostEqual(share["warm"], 0.7, delta=0.05)
        self.assertAlmostEqual(share["cheeky"], 0.2, delta=0.05)
        self.assertAlmostEqual(share["quote"], 0.1, delta=0.05)

    def test_night_favours_cheeky_night_lines(self):
        share = kinds(profile(), datetime.datetime(2026, 12, 28, 2, 0))
        self.assertGreater(share["cheeky"], 0.45)  # 80 against 70

    def test_no_quotes_means_never_a_quote(self):
        self.assertEqual(kinds(profile(quotes=[]), AT)["quote"], 0)

    def test_quote_comes_under_a_short_hello(self):
        lines, key = greet.choose(profile(quotes=["Més que un club."], mix={"quote": 1}), AT, 3600, False, [],
                                  random.Random(1))
        self.assertEqual(len(lines), 2)
        self.assertEqual(lines[1], "Més que un club.")
        self.assertEqual(key, "Més que un club.")

    def test_all_weights_zero_falls_back_to_warm(self):
        _, key = greet.choose(profile(mix={"warm": 0, "cheeky": 0, "quote": 0}), AT, 3600, False, [],
                              random.Random(1))
        self.assertIn(key, greet.WARM)

    def test_own_lines_are_used(self):
        p = profile(warm=["Hola, {name}!"], mix={"warm": 1})
        keys = {greet.choose(p, AT, 3600, False, [], random.Random(seed))[1] for seed in range(200)}
        self.assertIn("Hola, {name}!", keys)

    def test_recent_lines_are_not_repeated(self):
        p = profile(mix={"warm": 1})
        recent = greet.WARM[:-1]
        for seed in range(20):
            self.assertEqual(greet.choose(p, AT, 3600, False, recent, random.Random(seed))[1], greet.WARM[-1])

    def test_everything_recent_still_gives_a_line(self):
        lines, _ = greet.choose(profile(mix={"warm": 1}), AT, 3600, False, list(greet.WARM), random.Random(1))
        self.assertEqual(len(lines), 1)

    def test_event_lines_win(self):
        lines, key = greet.choose(profile(), AT, 3600, True, [], random.Random(1), events=["Chelsea in 2 hours."])
        self.assertEqual((lines, key), (["Chelsea in 2 hours."], "Chelsea in 2 hours."))


if __name__ == "__main__":
    unittest.main()
