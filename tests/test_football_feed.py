import os
import sys
import time
import unittest

os.environ["TZ"] = "UTC"
time.tzset()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from football import feed
from football_samples import BAR, ESP, RSO, event, side, summary


class BasicsTest(unittest.TestCase):
    def test_time_reads_both_forms(self):
        self.assertEqual(feed._time("1970-01-01T00:01Z"), 60)
        self.assertEqual(feed._time("1970-01-01T00:01:30Z"), 90)
        self.assertEqual(feed._time("soon"), 0)
        self.assertEqual(feed._time(None), 0)

    def test_score_from_text_or_value(self):
        self.assertEqual(feed._score("3"), 3)
        self.assertEqual(feed._score({"value": 2.0}), 2)
        self.assertIsNone(feed._score(None))
        self.assertIsNone(feed._score(""))


class EventTest(unittest.TestCase):
    def test_scoreboard_event(self):
        m = feed.parse_event(event("1", "1970-01-01T00:01Z", "in", side(BAR, "Barcelona", 2),
                                   side(RSO, "Real Sociedad", 1, home=False), detail="67'"), "esp.1", "Spanish LALIGA")
        self.assertEqual((m["id"], m["league"], m["competition"], m["start"], m["state"], m["detail"]),
                         ("1", "esp.1", "La Liga", 60, "in", "67'"))
        self.assertEqual((m["home"]["name"], m["home"]["score"], m["away"]["score"]), ("Barcelona", 2, 1))
        self.assertTrue(m["link"].startswith("https://www.espn.com/"))

    def test_schedule_event_names_its_league(self):
        m = feed.parse_event(event("2", "1970-01-01T00:01Z", "post", side(BAR, "Barcelona", 3, winner=True, as_value=True),
                                   side(RSO, "Real Sociedad", 0, home=False, as_value=True), league="esp.1"))
        self.assertEqual((m["league"], m["competition"], m["home"]["score"], m["home"]["winner"]), ("esp.1", "La Liga", 3, True))

    def test_missing_fields_do_not_crash(self):
        m = feed.parse_event({})
        self.assertEqual((m["id"], m["state"], m["home"]["name"], m["home"]["score"], m["link"]), ("", "pre", "", None, ""))


class CardTest(unittest.TestCase):
    def test_card_from_team_results_and_fixtures(self):
        results = {"events": [
            event("10", "1970-01-03T00:00Z", "post", side(BAR, "Barcelona", 3, winner=True), side(RSO, "Real Sociedad", 0, home=False)),
            event("9", "1970-01-02T00:00Z", "post", side(ESP, "Espanyol", 1), side(BAR, "Barcelona", 1, home=False)),
            event("8", "1970-01-01T00:00Z", "post", side(ESP, "Espanyol", 2, winner=True), side(BAR, "Barcelona", 0, home=False)),
        ]}
        fixtures = {"events": [event("11", "1970-01-05T00:00Z", "pre", side(ESP, "Espanyol"), side(BAR, "Barcelona", home=False),
                                     detail="")]}
        team = {"team": {"displayName": "Barcelona", "standingSummary": "1st in Spanish LALIGA"}}
        card = feed.parse_card(BAR, team, results, fixtures)
        self.assertEqual((card["name"], card["position"], card["form"]), ("Barcelona", "1st in Spanish LALIGA", "LDW"))
        self.assertEqual((card["last"]["id"], card["next"]["id"], card["live"]), ("10", "11", None))

    def test_live_match_is_found(self):
        fixtures = {"events": [event("12", "1970-01-05T00:00Z", "in", side(BAR, "Barcelona", 1),
                                     side(RSO, "Real Sociedad", 0, home=False), detail="12'")]}
        card = feed.parse_card(BAR, {}, {}, fixtures)
        self.assertEqual((card["live"]["id"], card["next"], card["form"]), ("12", None, ""))

    def test_shootout_winner_counts_as_win(self):
        m = feed.parse_event(event("13", "1970-01-01T00:00Z", "post", side(BAR, "Barcelona", 1, winner=True),
                                   side(RSO, "Real Sociedad", 1, home=False)))
        self.assertEqual((feed.result(m, BAR), feed.result(m, RSO)), ("W", "L"))


class SummaryTableNewsTest(unittest.TestCase):
    def test_summary(self):
        d = feed.parse_summary(summary(), "esp.1")
        self.assertEqual((d["id"], d["state"], d["detail"], d["venue"]), ("20", "in", "67'", "Spotify Camp Nou"))
        self.assertEqual([e["kind"] for e in d["events"]], ["goal", "yellow", "pen", "sub", "goal"])
        self.assertEqual((d["events"][0]["who"], d["events"][0]["with"], d["events"][0]["team"]), ("Raphinha", "Rodri", BAR))
        self.assertEqual(d["stats"], [("Possession", "61.3", "38.7"), ("Shots", "20", "6")])
        self.assertEqual(d["commentary"], [("1'", "Goal! Barcelona 1, Real Sociedad 0."), ("", "Lineups are announced.")])
        self.assertEqual(d["lineups"]["home"], {"formation": "4-3-3", "starters": [("1", "Joan García", "G")],
                                                "subs": [("8", "Pedri", "CM")]})

    def test_empty_summary(self):
        d = feed.parse_summary({})
        self.assertEqual((d["events"], d["stats"], d["commentary"], d["lineups"], d["venue"]), ([], [], [], {}, ""))

    def test_table(self):
        data = {"name": "Spanish LALIGA", "children": [{"standings": {"entries": [
            {"team": {"id": "86", "displayName": "Real Madrid"}, "note": {},
             "stats": [{"name": "rank", "displayValue": "2"}, {"name": "points", "displayValue": "45"}]},
            {"team": {"id": BAR, "displayName": "Barcelona"}, "note": {"color": "#81D6AC", "description": "Champions League"},
             "stats": [{"name": "rank", "displayValue": "1"}, {"name": "gamesPlayed", "displayValue": "18"},
                       {"name": "pointDifferential", "displayValue": "+53"}, {"name": "points", "displayValue": "51"}]},
        ]}}]}
        t = feed.parse_table(data, "esp.1")
        self.assertEqual((t["name"], [r["team"] for r in t["rows"]]), ("La Liga", ["Barcelona", "Real Madrid"]))
        self.assertEqual({k: t["rows"][0][k] for k in ("played", "gd", "points", "note", "color")},
                         {"played": "18", "gd": "+53", "points": "51", "note": "Champions League", "color": "81d6ac"})

    def test_news(self):
        n = feed.parse_news({"articles": [{"headline": "Raphinha shines", "description": "Barça win",
                                           "published": "1970-01-01T00:01:30Z", "links": {"web": {"href": "https://www.espn.com/x"}}}]})
        self.assertEqual(n, [{"headline": "Raphinha shines", "about": "Barça win", "published": 90, "link": "https://www.espn.com/x"}])

    def test_today_codes_add_club_leagues_playing_today(self):
        profile = {"football": {"leagues": ["La Liga", "Premier League"]}}
        now = 100000  # 2 Jan 1970, 03:46 UTC
        cards = [{"live": None, "next": {"league": "esp.copa_del_rey", "start": now + 3600}},
                 {"live": None, "next": {"league": "eng.fa", "start": now + 5 * 86400}}]
        self.assertEqual(feed.today_codes(profile, cards, now), ["esp.1", "eng.1", "esp.copa_del_rey"])


if __name__ == "__main__":
    unittest.main()
