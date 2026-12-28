"""Which moments a new look at a match brings. Pure: it compares two looks at the same match.

A moment is {"size": "big" | "banner" | "small", "lines": [...], "colors": (a, b) or None,
"club": id or None}. Only what is new since the last look counts, so opening the app late
in a match replays nothing.
"""
LIMIT = 3
GOALS = {"goal": "Goal", "pen": "Penalty goal", "own": "Own goal"}


def score(match):
    home, away = match["home"]["score"], match["away"]["score"]
    return f"{home or 0}–{away or 0}"


def _name(match, team):
    for side in (match["home"], match["away"]):
        if side["id"] == team:
            return side["short"]
    return ""


def _gainer(old, now):
    """The side whose score rose, when exactly one did."""
    rose = [side["id"] for side, before in ((now["home"], old["home"]), (now["away"], old["away"]))
            if (side["score"] or 0) > (before["score"] or 0)]
    return rose[0] if len(rose) == 1 else ""


def new(old, now, colors):
    """colors maps the ids of your clubs to their two colors."""
    if not old or old["id"] != now["id"]:
        return []
    seen = {event["id"] for event in old.get("events") or ()}
    found = []
    for event in now.get("events") or ():
        if event["id"] in seen:
            continue
        kind, who = event["kind"], f"{event['who']} {event['minute']}".strip()
        if kind in GOALS:
            team = _gainer(old, now) if kind == "own" else event["team"]
            if team in colors:
                found.append({"size": "big", "lines": [_name(now, team), who, score(now)], "colors": colors[team], "club": team})
            else:
                found.append({"size": "banner", "lines": [f"{GOALS[kind]}, {who}, {score(now)}"], "colors": None, "club": None})
        elif kind in ("red", "miss"):
            label = "Red card" if kind == "red" else "Penalty missed"
            found.append({"size": "small", "lines": [f"{label}, {who} ({_name(now, event['team'])})"], "colors": None, "club": None})
    if old.get("state") == "in" and now.get("state") == "post":
        for side, other in ((now["home"], now["away"]), (now["away"], now["home"])):
            if side["id"] in colors:
                won = side["winner"] or (side["score"] or 0) > (other["score"] or 0)
                found.append({"size": "banner", "lines": [f"Full time: {now['home']['short']} {score(now)} {now['away']['short']}"],
                              "colors": colors[side["id"]] if won else None, "club": side["id"]})
                break
    return found[:LIMIT]
