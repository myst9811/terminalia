"""Football from ESPN's public feed, turned into small plain dictionaries.

Nothing here draws. Every request is a plain read without a key or any details
about you. Every answer is kept in ~/.cache/rice/football, so the next start has
something to show at once, and a request that fails falls back to it.
"""
import calendar
import gzip
import hashlib
import json
import os
import time
import urllib.parse
import urllib.request

from . import clubs as names

BASE = "https://site.api.espn.com/apis/"
SOCCER = "site/v2/sports/soccer/"
CACHE = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "rice", "football")
EASY = os.path.join(os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state"), "rice", "easy.conf")
state = {"offline": None, "cache_first": False}  # offline: when requests began to fail


class Offline(Exception):
    """Nothing could be loaded, and nothing was kept from before."""


def easy():
    return os.path.exists(EASY)


# ---- Loading ----
def get(path, **query):
    url = BASE + path + ("?" + urllib.parse.urlencode(query) if query else "")
    keep = os.path.join(CACHE, hashlib.sha1(url.encode()).hexdigest()[:16] + ".json")
    if state["cache_first"] and os.path.exists(keep):
        return _read(keep)
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "football-cli/1.0", "Accept-Encoding": "gzip"})
        with urllib.request.urlopen(request, timeout=12) as answer:
            body = answer.read()
            if answer.headers.get("Content-Encoding") == "gzip":
                body = gzip.decompress(body)
        data = json.loads(body)
    except Exception as error:
        if os.path.exists(keep):
            state["offline"] = state["offline"] or time.time()
            return _read(keep)
        raise Offline(str(error)) from error
    state["offline"] = None
    _write(keep, data)
    return data


def _read(path):
    with open(path) as handle:
        return json.load(handle)


def _write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".new", "w") as handle:
        json.dump(data, handle)
    os.replace(path + ".new", path)


# ---- Turning answers into dictionaries ----
def _time(text):
    for form in ("%Y-%m-%dT%H:%MZ", "%Y-%m-%dT%H:%M:%SZ"):
        try:
            return calendar.timegm(time.strptime(text, form))
        except (TypeError, ValueError):
            pass
    return 0


def _score(value):
    if isinstance(value, dict):
        value = value.get("value", value.get("displayValue"))
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _side(competitor):
    team = competitor.get("team") or {}
    name = team.get("displayName") or ""
    return {"id": str(team.get("id") or competitor.get("id") or ""), "name": name,
            "short": team.get("shortDisplayName") or name, "abbr": team.get("abbreviation") or "",
            "score": _score(competitor.get("score")), "winner": bool(competitor.get("winner"))}


def _link(links):
    links = [link for link in links or () if str(link.get("href", "")).startswith("https://")]
    for link in links:
        if "summary" in (link.get("rel") or ()):
            return link["href"]
    return links[0]["href"] if links else ""


def parse_event(event, league="", competition=""):
    """One match from a scoreboard, a schedule or a team's next match."""
    comp = (event.get("competitions") or [{}])[0]
    kind = (comp.get("status") or event.get("status") or {}).get("type") or {}
    sides = {c.get("homeAway"): _side(c) for c in comp.get("competitors") or ()}
    code = (event.get("league") or {}).get("slug") or league
    return {"id": str(event.get("id") or comp.get("id") or ""), "league": code,
            "competition": names.league_name(code, (event.get("league") or {}).get("name") or competition),
            "start": _time(event.get("date") or comp.get("date")), "state": kind.get("state") or "pre",
            "detail": kind.get("shortDetail") or "", "home": sides.get("home") or _side({}),
            "away": sides.get("away") or _side({}), "link": _link(event.get("links"))}


def parse_schedule(data):
    return sorted((parse_event(e) for e in (data or {}).get("events") or ()), key=lambda m: m["start"])


def result(match, club):
    """W, D or L for the club."""
    mine, other = (match["home"], match["away"]) if match["home"]["id"] == str(club) else (match["away"], match["home"])
    if mine["winner"] or other["winner"]:
        return "W" if mine["winner"] else "L"
    if None not in (mine["score"], other["score"]) and mine["score"] != other["score"]:
        return "W" if mine["score"] > other["score"] else "L"
    return "D"


def parse_card(club, team_data, results, fixtures):
    team = (team_data or {}).get("team") or {}
    played, ahead = parse_schedule(results), parse_schedule(fixtures)
    past = sorted((m for m in played if m["state"] == "post"), key=lambda m: -m["start"])
    nexts = [parse_event(e) for e in team.get("nextEvent") or ()]
    live = next((m for m in ahead + nexts + played if m["state"] == "in"), None)
    coming = sorted((m for m in ahead + nexts if m["state"] == "pre"), key=lambda m: m["start"])
    return {"id": str(club), "name": team.get("displayName") or "", "position": team.get("standingSummary") or "",
            "form": "".join(result(m, club) for m in reversed(past[:5])), "last": past[0] if past else None,
            "next": coming[0] if coming else None, "live": live}


KINDS = (("own-goal", "own"), ("penalty---scored", "pen"), ("penalty---missed", "miss"), ("penalty---saved", "miss"),
         ("yellow-red", "red"), ("red-card", "red"), ("yellow-card", "yellow"), ("substitution", "sub"), ("goal", "goal"))
STATS = (("possessionPct", "Possession"), ("totalShots", "Shots"), ("shotsOnTarget", "On target"),
         ("wonCorners", "Corners"), ("foulsCommitted", "Fouls"), ("saves", "Saves"))


def _kind(item):
    name = str((item.get("type") or {}).get("type") or "")
    for start, kind in KINDS:
        if name.startswith(start):
            return kind
    return "goal" if item.get("scoringPlay") else None


def parse_summary(data, league=""):
    """Everything about one match: the match itself, events, stats, commentary and lineups."""
    header = data.get("header") or {}
    comp = (header.get("competitions") or [{}])[0]
    match = parse_event({"id": header.get("id") or comp.get("id"), "date": comp.get("date"), "competitions": [comp],
                         "links": header.get("links"), "league": header.get("league") or {}}, league)
    events = []
    for item in data.get("keyEvents") or ():
        kind = _kind(item)
        if kind:
            people = [(p.get("athlete") or {}).get("displayName") or "" for p in item.get("participants") or ()]
            events.append({"id": str(item.get("id") or ""), "kind": kind,
                           "minute": (item.get("clock") or {}).get("displayValue") or "",
                           "team": str((item.get("team") or {}).get("id") or ""),
                           "who": people[0] if people else "", "with": people[1] if len(people) > 1 else ""})
    box = {str((t.get("team") or {}).get("id")): {s.get("name"): s.get("displayValue") or "" for s in t.get("statistics") or ()}
           for t in (data.get("boxscore") or {}).get("teams") or ()}
    home, away = box.get(match["home"]["id"], {}), box.get(match["away"]["id"], {})
    lineups = {}
    for roster in data.get("rosters") or ():
        players = [(str(p.get("jersey") or ""), (p.get("athlete") or {}).get("displayName") or "",
                    (p.get("position") or {}).get("abbreviation") or "", bool(p.get("starter")))
                   for p in roster.get("roster") or ()]
        lineups[roster.get("homeAway")] = {"formation": roster.get("formation") or "",
                                           "starters": [p[:3] for p in players if p[3]],
                                           "subs": [p[:3] for p in players if not p[3]]}
    commentary = [((c.get("time") or {}).get("displayValue") or "", c["text"]) for c in data.get("commentary") or ()
                  if c.get("text")]
    match.update(events=events, stats=[(label, home[key], away.get(key, "")) for key, label in STATS if key in home],
                 commentary=commentary[::-1], lineups=lineups,
                 venue=((data.get("gameInfo") or {}).get("venue") or {}).get("fullName") or "")
    return match


def parse_table(data, code=""):
    rows = []
    for child in data.get("children") or ():
        for entry in (child.get("standings") or {}).get("entries") or ():
            stats = {s.get("name"): s.get("displayValue") or "" for s in entry.get("stats") or ()}
            note, team = entry.get("note") or {}, entry.get("team") or {}
            rows.append({"rank": stats.get("rank", ""), "id": str(team.get("id") or ""), "team": team.get("displayName") or "",
                         "played": stats.get("gamesPlayed", ""), "gd": stats.get("pointDifferential", ""),
                         "points": stats.get("points", ""), "note": note.get("description") or "",
                         "color": (note.get("color") or "").lstrip("#").lower()})
    rows.sort(key=lambda r: int(r["rank"]) if r["rank"].isdigit() else 999)
    return {"league": code, "name": names.league_name(code, data.get("name") or ""), "rows": rows}


def parse_news(data):
    return [{"headline": a.get("headline") or "", "about": a.get("description") or "", "published": _time(a.get("published")),
             "link": ((a.get("links") or {}).get("web") or {}).get("href") or ""} for a in data.get("articles") or ()]


# ---- What the screen asks for ----
def leagues(profile):
    return [code for code in (names.league_code(n) for n in profile["football"]["leagues"]) if code]


def league_teams(codes):
    teams = []
    for code in codes:
        try:
            data = get(SOCCER + code + "/teams")
        except Offline:
            continue
        for league in ((data.get("sports") or [{}])[0]).get("leagues") or ():
            teams += [(str(t["team"]["id"]), t["team"].get("displayName") or "") for t in league.get("teams") or () if t.get("team")]
    return teams


def clubs(profile):
    """[(id, name)] for the clubs in the profile, in its order. Ids found once are kept."""
    path = os.path.join(CACHE, "clubs.json")
    try:
        saved = _read(path)
    except (OSError, ValueError):
        saved = {}
    found, teams = [], None
    for name in profile["football"]["clubs"]:
        club = names.known(name) or saved.get(names.norm(name))
        if not club:
            teams = league_teams(leagues(profile)) if teams is None else teams
            club = names.resolve(name, teams)
            if club:
                saved[names.norm(name)] = club
                _write(path, saved)
        if club:
            found.append((club, name))
    return found


def card(club):
    base = SOCCER + "all/teams/" + club
    return parse_card(club, get(base), get(base + "/schedule"), get(base + "/schedule", fixture="true"))


def today_codes(profile, cards, now=None):
    """The profile's leagues, and those of club matches today, such as a cup."""
    day = time.localtime(now or time.time())[:3]
    codes = leagues(profile)
    for found in cards:
        for match in (found.get("live"), found.get("next")):
            if match and match["league"] and match["league"] not in codes and time.localtime(match["start"])[:3] == day:
                codes.append(match["league"])
    return codes


def today(codes):
    """Today's matches in these leagues; on a day without any, the next day that has some."""
    found = _scoreboards(codes, dates=time.strftime("%Y%m%d"))
    return found or _scoreboards(codes)  # without a date, ESPN gives its next match day


def _scoreboards(codes, **query):
    found = {}
    for code in codes:
        try:
            data = get(SOCCER + code + "/scoreboard", **query)
        except Offline:
            continue
        name = ((data.get("leagues") or [{}])[0]).get("name") or ""
        for event in data.get("events") or ():
            match = parse_event(event, code, name)
            found.setdefault(match["id"], match)
    return sorted(found.values(), key=lambda m: m["start"])


def detail(league, match_id):
    return parse_summary(get(SOCCER + league + "/summary", event=match_id), league)


def table(code):
    return parse_table(get("v2/sports/soccer/" + code + "/standings"), code)


def news(codes):
    items, seen = [], set()
    for code in codes:
        try:
            data = get(SOCCER + code + "/news")
        except Offline:
            continue
        for item in parse_news(data):
            if item["link"] not in seen:
                seen.add(item["link"])
                items.append(item)
    return sorted(items, key=lambda i: -i["published"])
