import os
import sys
import time
import unittest

os.environ["TZ"] = "UTC"
time.tzset()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from cricket.canvas import width
from football import feed, views
from football_samples import summary

NOW = 3 * 86400 + 12 * 3600  # Sunday 4 January 1970, noon
COLS = {"83": ("a50044", "004d98"), "363": ("034694", "ffffff"), "382": ("6cabdd", "1c2c5b")}


def length(parts):
    return sum(width(p[0]) for p in parts)


def text(parts):
    return "".join(p[0] for p in parts)


def match(mid, state, hs=None, aws=None, start=0, home=("83", "Barcelona"), away=("89", "Real Sociedad"), comp="La Liga",
          detail="FT"):
    return {"id": mid, "league": "esp.1", "competition": comp, "start": start, "state": state, "detail": detail,
            "link": "https://www.espn.com/m",
            "home": {"id": home[0], "name": home[1], "short": home[1], "abbr": "", "score": hs, "winner": False},
            "away": {"id": away[0], "name": away[1], "short": away[1], "abbr": "", "score": aws, "winner": False}}


def card(cid, name):
    return {"id": cid, "name": name, "position": "1st in Spanish LALIGA", "form": "WWDLW", "live": None,
            "last": match("1", "post", 3, 0, home=(cid, name)),
            "next": match("2", "pre", start=NOW + 7200, home=("88", "Espanyol"), away=(cid, name))}


CARDS = [card("83", "Barcelona"), card("363", "Chelsea"), card("382", "Manchester City")]


class TextTest(unittest.TestCase):
    def test_when(self):
        self.assertEqual(views.when(NOW + 3600, NOW), "Today 1:00 PM")
        self.assertEqual(views.when(NOW + 86400 + 9 * 3600, NOW), "Mon 5 Jan 9:00 PM")
        self.assertEqual(views.when(0, NOW), "")

    def test_countdown(self):
        self.assertEqual(views.countdown(NOW + 4 * 86400 + 6 * 3600 + 59, NOW), "in 4d 6h")
        self.assertEqual(views.countdown(NOW + 3 * 3600 + 20 * 60, NOW), "in 3h 20m")
        self.assertEqual(views.countdown(NOW + 30, NOW), "in 1m")
        self.assertEqual(views.countdown(NOW - 5, NOW), "")

    def test_score_from_the_clubs_side(self):
        away_win = match("1", "post", 1, 2, home=("88", "Espanyol"), away=("83", "Barcelona"))
        self.assertEqual((views.score_for(away_win, "83"), views.opponent(away_win, "83")), ("2–1", "at Espanyol"))
        self.assertEqual(views.score_for(match("2", "pre"), "83"), "v")

    def test_big_score(self):
        self.assertEqual(views.big_score(match("1", "in", 2, 1)), "2-1")
        self.assertEqual(views.big_score(match("1", "pre", start=NOW + 3600)), "13:00")

    def test_clip_pads_and_shortens(self):
        self.assertEqual(length(views.clip([("abc",)], 6)), 6)
        parts = views.clip([("a very long name indeed", "ffffff")], 10)
        self.assertEqual(length(parts), 10)
        self.assertTrue(parts[0][0].endswith("…"))


class CardsTest(unittest.TestCase):
    def test_wide_window_puts_cards_side_by_side(self):
        lines = views.cards(CARDS, COLS, NOW, 160)
        self.assertEqual(lines[0][1][0], "columns")
        self.assertIn("BARCELONA", text(lines[0][0]))
        self.assertIn("MANCHESTER CITY", text(lines[0][0]))

    def test_narrow_window_stacks_them(self):
        targets = [t for _, t in views.cards(CARDS, COLS, NOW, 80) if t]
        self.assertEqual(targets[0], ("club", "83"))
        self.assertIn(("club", "382"), targets)

    def test_lines_never_overflow(self):
        for room in (40, 80, 160):
            for parts, _ in views.cards(CARDS, COLS, NOW, room):
                self.assertLessEqual(length(parts), room)

    def test_card_text(self):
        shown = [text(line) for line in views.card_lines(CARDS[0], COLS["83"], NOW, 60)]
        self.assertIn("3–0 v Real Sociedad", shown[2])
        self.assertIn("at Espanyol", shown[3])
        self.assertIn("Today 2:00 PM", shown[3])
        self.assertIn("in 2h 0m", shown[4])

    def test_no_clubs_says_where_to_add_them(self):
        self.assertIn("me.toml", views.cards([], {}, NOW, 80)[0][1][2])  # shown centred by the screen


class ListsTest(unittest.TestCase):
    def test_today_puts_your_clubs_first(self):
        found = [match("a", "post", 1, 0, home=("1", "Getafe"), away=("2", "Elche")),
                 match("b", "pre", start=NOW + 60, home=("363", "Chelsea"), away=("3", "Ipswich"), comp="Premier League"),
                 match("c", "in", 0, 0, home=("4", "Rayo"), away=("5", "Atlético"), detail="12'")]
        lines = views.today(found, [("363", "Chelsea")], NOW, 80)
        self.assertEqual([p[0][0] for p, t in lines if p and not t], ["Your clubs", "La Liga"])
        self.assertEqual([t[1]["id"] for _, t in lines if t], ["b", "c", "a"])
        for parts, _ in lines:
            self.assertLessEqual(length(parts), 80)

    def test_wide_windows_do_not_stretch_names(self):
        line = views.match_line(match("f", "post", 1, 0, home=("1", "Leeds"), away=("2", "Hull")), False, NOW, 160)
        self.assertLess(text(line).index("Hull") - text(line).index("Leeds"), 40)
        data = {"name": "La Liga", "rows": [{"rank": "1", "id": "83", "team": "Barcelona", "played": "18", "gd": "+53",
                                             "points": "51", "note": "", "color": ""}]}
        self.assertLess(text(views.table(data, [], 160)[2][0]).index("51"), 60)

    def test_lineups_wait_until_announced(self):
        empty = {"home": {"formation": "", "starters": [], "subs": []}, "away": {"formation": "", "starters": [], "subs": []}}
        self.assertEqual(views.lineups({"lineups": empty}, 80), [])

    def test_another_day_shows_the_weekday(self):
        later = match("d", "pre", start=NOW + 86400 + 7 * 3600, home=("1", "Leeds"), away=("2", "Hull"))
        self.assertIn("mon 7pm", text(views.match_line(later, False, NOW, 80)))
        soon = match("e", "pre", start=NOW + 3600, home=("1", "Leeds"), away=("2", "Hull"))
        self.assertIn("1:00pm", text(views.match_line(soon, False, NOW, 80)))

    def test_table_marks_your_club(self):
        data = {"name": "La Liga", "rows": [
            {"rank": "1", "id": "83", "team": "Barcelona", "played": "18", "gd": "+53", "points": "51",
             "note": "Champions League", "color": "81d6ac"},
            {"rank": "2", "id": "86", "team": "Real Madrid", "played": "18", "gd": "+30", "points": "45", "note": "", "color": ""}]}
        lines = views.table(data, [("83", "Barcelona")], 60)
        mine, other = lines[2][0], lines[3][0]
        self.assertEqual(mine[0], ("▌", "81d6ac"))
        self.assertTrue(any(len(p) > 3 and p[3] == views.DARK for p in mine))
        self.assertFalse(any(len(p) > 3 and p[3] for p in other))
        for parts, _ in lines:
            self.assertLessEqual(length(parts), 60)

    def test_news_puts_your_clubs_first(self):
        items = [{"headline": "Arsenal win", "about": "", "published": NOW - 7200, "link": "https://a"},
                 {"headline": "Barça sign a striker", "about": "", "published": NOW - 60, "link": "https://b"}]
        lines = views.news(items, [("83", "Barcelona")], 80, NOW)
        self.assertEqual([t[1] for _, t in lines if t], ["https://b", "https://a"])

    def test_match_body_has_every_section(self):
        lines = views.match_body(feed.parse_summary(summary(), "esp.1"), NOW, 80)
        titles = [p[0][0] for p, _ in lines if p and p[0][0] in ("Timeline", "Stats", "Commentary", "Lineups")]
        self.assertEqual(titles, ["Timeline", "Stats", "Commentary", "Lineups"])
        for parts, _ in lines:
            self.assertLessEqual(length(parts), 80)


if __name__ == "__main__":
    unittest.main()
