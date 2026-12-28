"""Which moments a new look at a round brings. Pure: it compares two looks at the same round.

A moment is {"size": "banner" | "small", "lines": [text], "mine": bool}; mine when a
player you follow is in the game. Only what changed since the last look counts.
"""
from . import players as names

LIMIT = 3
SWING = 2.0  # pawns
SHOWN = {"1-0": "1–0", "0-1": "0–1", "½-½": "½–½"}


def value(move):
    """The evaluation as one number in pawns, a mate counting as 100."""
    if move is None:
        return None
    if move["mate"] is not None:
        return 100.0 if move["mate"] > 0 else -100.0
    return move["eval"]


def text(move):
    if move["mate"] is not None:
        return f"#{move['mate']}".replace("-", "−")
    return f"{move['eval']:+.1f}".replace("-", "−")


def _result(game, mine):
    white, black = names.short(game["white"]["name"]), names.short(game["black"]["name"])
    if mine:
        if game["status"] == "½-½":
            line = f"{white} and {black} draw"
        else:
            line = f"{white} beats {black}" if game["status"] == "1-0" else f"{black} beats {white}"
    else:
        line = f"Board {game['board']}: {white} {SHOWN[game['status']]} {black}"
    return {"size": "banner", "lines": [line], "mine": mine}


def new(old, now, players):
    if not old or old["id"] != now["id"]:
        return []
    before, found = {g["id"]: g for g in old["games"]}, []
    for game in now["games"]:
        was = before.get(game["id"])
        if not was:
            continue
        mine = names.followed(game["white"]["name"], players) or names.followed(game["black"]["name"], players)
        if was["status"] == "*" and game["status"] in SHOWN:
            found.append(_result(game, mine))
            continue
        moves = game["moves"]
        for i in range(max(len(was["moves"]), 1), len(moves)):
            before_value, after_value = value(moves[i - 1]), value(moves[i])
            if before_value is not None and after_value is not None and abs(after_value - before_value) >= SWING:
                found.append({"size": "small", "mine": mine, "lines": [
                    f"Big swing on board {game['board']}, move {i // 2 + 1}: {text(moves[i - 1])} → {text(moves[i])}"]})
                break
    return found[:LIMIT]
