"""Small answers shaped like ESPN's, for the football tests."""
BAR, RSO, ESP = "83", "89", "88"


def side(club, name, score=None, home=True, winner=False, as_value=False):
    if score is None:
        shown = None
    else:
        shown = {"value": float(score), "displayValue": str(score)} if as_value else str(score)
    return {"id": club, "homeAway": "home" if home else "away", "winner": winner, "score": shown,
            "team": {"id": club, "displayName": name, "shortDisplayName": name, "abbreviation": name[:3].upper()}}


def event(eid, date, state, home, away, detail="FT", league=None):
    found = {"id": eid, "date": date,
             "competitions": [{"id": eid, "date": date, "competitors": [home, away],
                               "status": {"type": {"state": state, "shortDetail": detail}}}],
             "links": [{"rel": ["summary", "desktop", "event"], "href": f"https://www.espn.com/soccer/match/_/gameId/{eid}"}]}
    if league:
        found["league"] = {"slug": league, "name": "Spanish LALIGA"}
    return found


def person(name):
    return {"athlete": {"displayName": name}}


def summary():
    head = event("20", "1970-01-01T00:00Z", "in", side(BAR, "Barcelona", 2), side(RSO, "Real Sociedad", 1, home=False),
                 detail="67'")
    return {
        "header": {"id": "20", "competitions": head["competitions"], "links": head["links"],
                   "league": {"slug": "esp.1", "name": "Spanish LALIGA"}},
        "keyEvents": [
            {"id": "1", "type": {"type": "kickoff"}, "clock": {"displayValue": ""}},
            {"id": "2", "type": {"type": "goal"}, "scoringPlay": True, "clock": {"displayValue": "1'"}, "team": {"id": BAR},
             "participants": [person("Raphinha"), person("Rodri")]},
            {"id": "3", "type": {"type": "yellow-card"}, "clock": {"displayValue": "24'"}, "team": {"id": RSO},
             "participants": [person("Jon Martín")]},
            {"id": "4", "type": {"type": "penalty---scored"}, "scoringPlay": True, "clock": {"displayValue": "40'"},
             "team": {"id": RSO}, "participants": [person("Oyarzabal")]},
            {"id": "5", "type": {"type": "substitution"}, "clock": {"displayValue": "45'"}, "team": {"id": BAR},
             "participants": [person("Pedri"), person("Dani Olmo")]},
            {"id": "6", "type": {"type": "goal---header"}, "scoringPlay": True, "clock": {"displayValue": "51'"},
             "team": {"id": BAR}, "participants": [person("Lewandowski")]},
        ],
        "boxscore": {"teams": [
            {"team": {"id": RSO}, "statistics": [{"name": "possessionPct", "displayValue": "38.7"},
                                                 {"name": "totalShots", "displayValue": "6"}]},
            {"team": {"id": BAR}, "statistics": [{"name": "possessionPct", "displayValue": "61.3"},
                                                 {"name": "totalShots", "displayValue": "20"}]},
        ]},
        "commentary": [{"time": {"displayValue": ""}, "text": "Lineups are announced."},
                       {"time": {"displayValue": "1'"}, "text": "Goal! Barcelona 1, Real Sociedad 0."},
                       {"time": {"displayValue": "2'"}, "text": ""}],
        "rosters": [{"homeAway": "home", "formation": "4-3-3", "roster": [
            {"starter": True, "jersey": "1", "athlete": {"displayName": "Joan García"}, "position": {"abbreviation": "G"}},
            {"starter": False, "jersey": "8", "athlete": {"displayName": "Pedri"}, "position": {"abbreviation": "CM"}},
        ]}],
        "gameInfo": {"venue": {"fullName": "Spotify Camp Nou"}},
    }
