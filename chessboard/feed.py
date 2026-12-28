"""Chess from Lichess's official broadcasts, turned into small plain dictionaries.

Nothing here draws. Every request is a plain read without an account or any details
about you. Every answer is kept in ~/.cache/rice/chess, so the next start has something
to show at once, and a request that fails falls back to it.
"""
import gzip
import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from . import board, players as names

BASE = "https://lichess.org/"
CACHE = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "rice", "chess")
EASY = os.path.join(os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state"), "rice", "easy.conf")
TIER = 4  # elite and major events
RESULTS = {"1-0": "1-0", "0-1": "0-1", "½-½": "½-½", "1/2-1/2": "½-½"}
state = {"offline": None, "cache_first": False}


class Offline(Exception):
    """Nothing could be loaded, and nothing was kept from before."""


def easy():
    return os.path.exists(EASY)


# ---- Loading ----
def get(path, text=False, **query):
    url = BASE + path + ("?" + urllib.parse.urlencode(query) if query else "")
    keep = os.path.join(CACHE, hashlib.sha1(url.encode()).hexdigest()[:16] + (".pgn" if text else ".json"))
    if state["cache_first"] and os.path.exists(keep):
        return _read(keep, text)
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "chess-cli/1.0", "Accept-Encoding": "gzip",
                                                       "Accept": "application/json" if not text else "*/*"})
        with urllib.request.urlopen(request, timeout=12) as answer:
            body = answer.read()
            if answer.headers.get("Content-Encoding") == "gzip":
                body = gzip.decompress(body)
        data = body.decode() if text else json.loads(body)
    except Exception as error:
        if os.path.exists(keep):
            state["offline"] = state["offline"] or time.time()
            return _read(keep, text)
        raise Offline(str(error)) from error
    state["offline"] = None
    os.makedirs(CACHE, exist_ok=True)
    with open(keep + ".new", "w") as handle:
        handle.write(data if text else json.dumps(data))
    os.replace(keep + ".new", keep)
    return data


def _read(path, text):
    with open(path) as handle:
        return handle.read() if text else json.load(handle)


# ---- Turning answers into dictionaries ----
def _seconds(ms):
    return (ms or 0) / 1000


def _event(entry):
    tour, current = entry.get("tour") or {}, entry.get("round") or {}
    info, dates = tour.get("info") or {}, [_seconds(d) for d in tour.get("dates") or ()]
    return {"id": tour.get("id") or "", "name": entry.get("group") or tour.get("name") or "", "tier": tour.get("tier") or 0,
            "location": info.get("location") or "", "tc": info.get("tc") or "", "url": tour.get("url") or "",
            "start": dates[0] if dates else 0, "end": dates[-1] if dates else 0,
            "round": {"id": current.get("id") or "", "name": current.get("name") or "", "ongoing": bool(current.get("ongoing")),
                      "starts": _seconds(current.get("startsAt")), "finished": bool(current.get("finished"))}}


def parse_events(data):
    def pick(entries):
        out, seen = [], set()
        for found in map(_event, entries or ()):
            if found["tier"] >= TIER and found["name"] not in seen:
                seen.add(found["name"])
                out.append(found)
        return out
    past = data.get("past")
    past = past.get("currentPageResults") if isinstance(past, dict) else past
    return {"live": pick(data.get("active")), "upcoming": pick(data.get("upcoming")), "recent": pick(past)[:8]}


def find_event(events, words):
    """The first live or upcoming event whose name has all the words."""
    for found in (events or {}).get("live", []) + (events or {}).get("upcoming", []):
        if all(names.norm(word) in names.norm(found["name"]) for word in words):
            return found
    return None


def parse_tour(data):
    tour, group = data.get("tour") or {}, data.get("group") or {}
    rounds = [{"id": r.get("id") or "", "name": r.get("name") or "", "starts": _seconds(r.get("startsAt")),
               "ongoing": bool(r.get("ongoing")), "finished": bool(r.get("finished")), "url": r.get("url") or ""}
              for r in data.get("rounds") or ()]
    ongoing = next((r["id"] for r in rounds if r["ongoing"]), None)
    finished = rounds and all(r["finished"] for r in rounds)
    default = ongoing or (rounds[-1]["id"] if finished else "") or data.get("defaultRoundId") or (rounds[-1]["id"] if rounds else "")
    return {"id": tour.get("id") or "", "name": tour.get("name") or "", "group": group.get("name") or "",
            "parts": [(t.get("id") or "", t.get("name") or "") for t in group.get("tours") or ()],
            "rounds": rounds, "default": default, "url": tour.get("url") or ""}


def _player(found):
    clock = found.get("clock")
    return {"name": found.get("name") or "?", "title": found.get("title") or "", "rating": found.get("rating") or 0,
            "fed": found.get("fed") or "", "clock": clock / 100 if isinstance(clock, (int, float)) else None}


def parse_round(data, loaded=None):
    current, games = data.get("round") or {}, []
    for i, game in enumerate(data.get("games") or ()):
        sides = list(game.get("players") or ()) + [{}, {}]
        fen = game.get("fen") or board.START
        games.append({"id": game.get("id") or "", "board": i + 1, "white": _player(sides[0]), "black": _player(sides[1]),
                      "fen": fen, "turn": (fen.split() + ["w", "w"])[1], "last": game.get("lastMove") or "",
                      "status": RESULTS.get(game.get("status"), "*"), "think": game.get("thinkTime"), "moves": [], "tags": {}})
    return {"id": current.get("id") or "", "name": current.get("name") or "", "ongoing": bool(current.get("ongoing")),
            "starts": _seconds(current.get("startsAt")), "url": current.get("url") or "", "games": games,
            "loaded": loaded or time.time()}


TAG = re.compile(r'^\[(\w+) "(.*)"\]\s*$', re.M)
TOKEN = re.compile(r"\{([^}]*)\}|(\d+\.+)|(1-0|0-1|1/2-1/2|\*)|([^\s{}()]+)")


def _note(move, comment):
    found = re.search(r"\[%eval\s+(#?-?[\d.]+)", comment)
    if found:
        value = found.group(1)
        move["mate" if value.startswith("#") else "eval"] = int(value[1:]) if value.startswith("#") else float(value)
    found = re.search(r"\[%clk\s+(\d+):(\d+):(\d+(?:\.\d+)?)\]", comment)
    if found:
        hours, minutes, seconds = found.groups()
        move["clock"] = int(hours) * 3600 + int(minutes) * 60 + float(seconds)


def parse_pgn(text):
    """Games from a round's PGN, each with its tags and its moves."""
    games = []
    for chunk in re.split(r"\n\s*\n(?=\[)", (text or "").strip()):
        tags = dict(TAG.findall(chunk))
        if not tags:
            continue
        moves = []
        for comment, _, _, san in TOKEN.findall(TAG.sub("", chunk)):
            if san and not san.startswith("$"):
                moves.append({"san": san, "eval": None, "mate": None, "clock": None})
            elif comment and moves:
                _note(moves[-1], comment)
        games.append({"id": tags.get("GameURL", "").rstrip("/").rsplit("/", 1)[-1], "tags": tags, "moves": moves,
                      "result": RESULTS.get(tags.get("Result"), "*")})
    return games


def merge(found, games):
    """Puts the moves and tags from the PGN on the round's games, by game id or by both names."""
    by_id = {g["id"]: g for g in games}
    by_names = {(g["tags"].get("White"), g["tags"].get("Black")): g for g in games}
    for game in found["games"]:
        match = by_id.get(game["id"]) or by_names.get((game["white"]["name"], game["black"]["name"]))
        if match:
            game["moves"], game["tags"] = match["moves"], match["tags"]
            _catch_up(game)
    return found


def _catch_up(game):
    """Lichess's position sometimes lags a move or two behind its own moves. When every move
    replays, the replayed position is used, so the board always matches the moves."""
    if not game["moves"]:
        return
    positions = board.replay([m["san"] for m in game["moves"]], game["tags"].get("FEN") or board.START)
    game["fens"] = [position.fen() for position, _ in positions[1:]]  # after each move, for the cloud
    if len(positions) - 1 == len(game["moves"]):
        position, squares = positions[-1]
        game["fen"], game["turn"] = position.fen(), position.turn
        game["last"] = board.name(squares[0]) + board.name(squares[1]) if squares else game["last"]


def key(fen):
    """A position without its move counters, so the same position is asked about once."""
    return " ".join(fen.split()[:4])


def parse_cloud(data):
    """(pawns, None) or (None, mate in n) from Lichess's cloud evaluation, from white's side."""
    line = ((data or {}).get("pvs") or [{}])[0]
    if "mate" in line:
        return None, line["mate"]
    if "cp" in line:
        return line["cp"] / 100, None
    return None


def apply_evals(game, known):
    """Puts evaluations from the cloud on moves that came without one, as during a live game."""
    for move, fen in zip(game["moves"], game.get("fens") or ()):
        found = known.get(key(fen))
        if found and move["eval"] is None and move["mate"] is None:
            move["eval"], move["mate"] = found


def next_unknown(game, known):
    """The position to ask the cloud about next: the latest move without an evaluation first."""
    for move, fen in reversed(list(zip(game["moves"], game.get("fens") or ()))):
        if move["eval"] is None and move["mate"] is None and key(fen) not in known:
            return fen
    return None


def parse_standings(data):
    rows = []
    for found in data if isinstance(data, list) else ():
        performance = next(iter((found.get("performances") or {}).values()), {}) or {}
        rows.append({"rank": found.get("rank") or 0, "name": found.get("name") or "?", "title": found.get("title") or "",
                     "rating": found.get("rating") or 0, "fed": found.get("fed") or "", "score": found.get("score"),
                     "played": found.get("played") or 0, "performance": performance.get("rating") or 0})
    rows.sort(key=lambda r: r["rank"] or 10 ** 6)
    return rows


# ---- What the screen asks for ----
def events():
    return parse_events(get("api/broadcast/top"))


def tour(tour_id):
    return parse_tour(get(f"api/broadcast/{tour_id}"))


def round(round_id):  # noqa: A001 (the name reads best here)
    found = parse_round(get(f"api/broadcast/-/-/{round_id}"))
    try:
        merge(found, parse_pgn(get(f"api/broadcast/round/{round_id}.pgn", text=True)))
    except Offline:
        pass  # the boards are still worth showing without moves
    return found


def cloud_eval(fen):
    """The cloud's evaluation of a position, or None when nobody has analysed it. Offline when it cannot ask."""
    url = BASE + "api/cloud-eval?" + urllib.parse.urlencode({"fen": fen})
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "chess-cli/1.0", "Accept": "application/json"})
        with urllib.request.urlopen(request, timeout=12) as answer:
            return parse_cloud(json.loads(answer.read()))
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        raise Offline(str(error)) from error  # 429 too: the loader waits longer and tries again
    except Exception as error:
        raise Offline(str(error)) from error


def standings(tour_id):
    return parse_standings(get(f"broadcast/{tour_id}/players"))
