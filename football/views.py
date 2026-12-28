"""What each tab shows, as lines.

A line is (parts, target). Parts are (text, color, bold, background), as
cricket.canvas.Canvas.line takes them. The target is what enter or a click opens:
("club", id), ("columns", ids, step), ("match", match), ("link", url) or None.
"""
import textwrap
import time

from cricket.canvas import BLUE, DARK, DIM, GREEN, INK, PINK, SOFT, TEXT, VIOLET, YELLOW, blend, fit, pill, width

from rice.ui import LIVE, section

from . import clubs as names

FORM = {"W": GREEN, "D": SOFT, "L": PINK}
CARD, GAP = 38, 3  # narrowest card, and the space between cards
ORDER = {"in": 0, "pre": 1, "post": 2}
ICONS = {"goal": ("⚽", TEXT), "pen": ("⚽", TEXT), "own": ("⚽", PINK), "miss": ("✕", PINK), "yellow": ("▮", YELLOW),
         "red": ("▮", PINK), "sub": ("⇄", SOFT)}
NOTES = {"pen": " (pen)", "own": " (og)", "miss": " (pen missed)"}


# ---- Small pieces ----
def when(start, now=None):
    if not start:
        return ""
    day, today = time.localtime(start), time.localtime(now or time.time())
    clock = time.strftime("%-I:%M %p", day)
    return "Today " + clock if day[:3] == today[:3] else time.strftime("%a %-d %b ", day) + clock


def countdown(start, now=None):
    left = int(start - (now or time.time()))
    if left <= 0:
        return ""
    days, hours, minutes = left // 86400, left % 86400 // 3600, left % 3600 // 60
    if days:
        return f"in {days}d {hours}h"
    return f"in {hours}h {minutes}m" if hours else f"in {max(minutes, 1)}m"


def ago(moment, now=None):
    seconds = max(int((now or time.time()) - moment), 0)
    if seconds < 3600:
        return f"{max(seconds // 60, 1)}m"
    return f"{seconds // 3600}h" if seconds < 86400 else f"{seconds // 86400}d"


def _sides(match, club):
    home = match["home"]["id"] == str(club)
    return (match["home"], match["away"]) if home else (match["away"], match["home"])


def score_for(match, club):
    """The score with the club's goals first."""
    if match["state"] == "pre":
        return "v"
    mine, other = _sides(match, club)
    return f"{mine['score'] or 0}–{other['score'] or 0}"


def opponent(match, club):
    return "v " + match["away"]["short"] if match["home"]["id"] == str(club) else "at " + match["home"]["short"]


def score(match):
    return "v" if match["state"] == "pre" else f"{match['home']['score'] or 0}–{match['away']['score'] or 0}"


def big_score(match):
    """What the Match tab draws in big digits: the score, or the kick-off time."""
    if match["state"] == "pre":
        return time.strftime("%H:%M", time.localtime(match["start"])) if match["start"] else "-"
    return f"{match['home']['score'] or 0}-{match['away']['score'] or 0}"


def ink(color):
    """Text color that reads on top of color."""
    r, g, b = (int(color[i:i + 2], 16) for i in (0, 2, 4))
    return INK if 0.299 * r + 0.587 * g + 0.114 * b > 150 else "ffffff"


def lift(color):
    """A club color made light enough to read on the dark background."""
    return blend([color, "ffffff"], 0.35)


def clip(parts, room):
    """Parts that fill exactly room columns: shortened with … or padded with spaces."""
    out, used = [], 0
    for part in parts:
        shown = fit(part[0], room - used)
        if shown:
            out.append((shown,) + tuple(part[1:]))
            used += width(shown)
        if shown != part[0]:
            break
    if used < room:
        out.append((" " * (room - used),))
    return out


def _title(name, room=60, note=""):
    return (section(name, room, note), None)


def _empty(title, detail=""):
    """The screen shows this centred: ui.empty."""
    return [([], ("empty", title, detail))]


# ---- My clubs ----
def card_lines(card, colors, now, room, chosen=False):
    """Five lines for one club."""
    lines = [[("  ",)] + pill((card["name"] or "?").upper(), ink(colors[0]), colors[0])
             + [("  ",), (card["position"], SOFT)]]
    form = []
    for letter in card["form"]:
        form += [(f" {letter} ", INK, True, FORM[letter]), (" ",)]
    lines.append([("  ",)] + (form or [("no results yet", DIM)]))
    live, last, coming = card["live"], card["last"], card["next"]
    if live:
        lines.append([("  Live  ", PINK, True), (f"{score_for(live, card['id'])} {opponent(live, card['id'])}", TEXT, True),
                      ("  " + live["detail"], PINK)])
    elif last:
        lines.append([("  Last  ", DIM), (f"{score_for(last, card['id'])} {opponent(last, card['id'])}", TEXT),
                      ("  " + last["competition"], DIM)])
    else:
        lines.append([("  Last  ", DIM), ("none yet", DIM)])
    if coming:
        lines.append([("  Next  ", DIM), (opponent(coming, card["id"]), TEXT), ("  " + when(coming["start"], now), SOFT)])
        lines.append([("        ",), (countdown(coming["start"], now), PINK), ("  " + coming["competition"], DIM)])
    else:
        lines += [[("  Next  ", DIM), ("not announced", DIM)], []]
    return [clip(line, room) for line in lines]


def cards(found, colors, now, room, chosen=0):
    """Cards side by side when there is room, otherwise one below the other."""
    if not found:
        return _empty("No clubs yet", "Add them under [football] in ~/.config/rice/me.toml")
    per = len(found) if room >= len(found) * CARD + (len(found) - 1) * GAP else 1
    wide = (room - (per - 1) * GAP) // per
    out = []
    for at in range(0, len(found), per):
        group = found[at:at + per]
        blocks = [card_lines(c, colors.get(c["id"], names.DEFAULT_COLORS), now, wide, at + i == chosen)
                  for i, c in enumerate(group)]
        target = ("columns", tuple(c["id"] for c in group), wide + GAP) if per > 1 else ("club", group[0]["id"])
        for row in range(len(blocks[0])):
            parts = []
            for i, block in enumerate(blocks):
                parts += ([(" " * GAP,)] if i else []) + block[row]
            out.append((parts, target))
        out.append(([], None))
    return out


# ---- Today ----
def match_line(match, mine, now, room):
    if match["state"] == "in":
        clock = (f"{match['detail']:>7}", PINK, True)
    elif match["state"] == "pre":
        day = time.localtime(match["start"])
        shape = "%-I:%M%p" if day[:3] == time.localtime(now)[:3] else "%a %-I%p"  # another day: its weekday
        clock = (f"{time.strftime(shape, day).lower():>7}", SOFT)
    else:
        clock = (f"{match['detail'] or 'FT':>7}", DIM)
    side = min(max((room - 18) // 2, 4), 22)  # names stay near the score in wide windows
    home, away = match["home"], match["away"]
    mark = ("●", LIVE) if match["state"] == "in" else ("★", PINK) if mine else (" ",)
    return clip([mark, clock, ("  ",),
                 (fit(home["short"], side).rjust(side), TEXT, home["winner"]), (f" {score(match):^5} ", TEXT, True),
                 (fit(away["short"], side), TEXT, away["winner"])], room)


def today(matches, clubs, now, room, nothing=""):
    if not matches:
        return _empty("No matches today", nothing)
    ids = {club for club, _ in clubs}
    mine = [m for m in matches if m["home"]["id"] in ids or m["away"]["id"] in ids]
    rest = [m for m in matches if m not in mine]
    groups = [("Your clubs", mine)] + [(name, [m for m in rest if m["competition"] == name])
                                       for name in dict.fromkeys(m["competition"] for m in rest)]
    out = []
    for name, group in groups:
        if group:
            out.append(_title(name, room, f"{len(group)} match" + ("es" if len(group) != 1 else "")))
            out += [(match_line(m, m in mine, now, room), ("match", m))
                    for m in sorted(group, key=lambda m: (ORDER.get(m["state"], 3), m["start"]))]
            out.append(([], None))
    return out


# ---- Match ----
def timeline(detail, room):
    if not detail.get("events"):
        return []
    out, half = [_title("Timeline", room)], max((room - 10) // 2, 10)
    for event in detail["events"]:
        icon, color = ICONS[event["kind"]]
        words = event["who"] + NOTES.get(event["kind"], "")
        if event["kind"] == "sub" and event["with"]:
            words = f"{event['who']} for {event['with']}"
        elif event["kind"] == "goal" and event["with"]:
            words += f", {event['with']}"
        bold = event["kind"] in ("goal", "pen", "own")
        parts = [(f"{event['minute']:>7}", DIM), ("  ",)]
        if event["team"] != detail["home"]["id"]:
            parts.append((" " * half,))
        out.append((clip(parts + [(icon, color), (" " + fit(words, half - 3), TEXT, bold)], room), None))
    return out + [([], None)]


def _number(text):
    try:
        return float(text)
    except ValueError:
        return 0.0


def stats(detail, room):
    if not detail.get("stats"):
        return []
    out, bar = [_title("Stats", room)], max(room - 30, 10)
    for label, home, away in detail["stats"]:
        h, a = _number(home), _number(away)
        left = round(bar * (0.5 if h + a == 0 else h / (h + a)))
        unit = "%" if label == "Possession" else ""
        out.append((clip([(f"{label:<11}", SOFT), (f"{home + unit:>6} ", TEXT, True), ("━" * left, BLUE),
                          ("━" * (bar - left), PINK), (f" {away + unit}", TEXT, True)], room), None))
    return out + [([], None)]


def commentary(detail, room):
    if not detail.get("commentary"):
        return []
    out = [_title("Commentary", room)]
    for minute, words in detail["commentary"]:
        for i, piece in enumerate(textwrap.wrap(words, max(room - 9, 10))):
            out.append((clip([(f"{minute if i == 0 else '':>7}  ", DIM), (piece, TEXT)], room), None))
    return out + [([], None)]


def lineups(detail, room):
    teams = detail.get("lineups") or {}
    if not any(team.get("starters") for team in teams.values()):
        return []  # not announced yet
    half = (room - GAP) // 2

    def column(where):
        team = teams.get(where) or {}
        rows = [[(f"{detail[where]['short']}  {team.get('formation', '')}", SOFT, True)]]
        rows += [[(f"{n:>3} ", DIM), (name, TEXT), (f" {pos}", DIM)] for n, name, pos in team.get("starters", [])]
        if team.get("subs"):
            rows += [[("Bench", DIM)]] + [[(f"{n:>3} ", DIM), (name, SOFT)] for n, name, _ in team["subs"]]
        return rows

    left, right = column("home"), column("away")
    out = [_title("Lineups", room)]
    for i in range(max(len(left), len(right))):
        row = clip(left[i] if i < len(left) else [], half) + [(" " * GAP,)] + (right[i] if i < len(right) else [])
        out.append((clip(row, room), None))
    return out


def match_body(detail, now, room):
    out = []
    if detail["state"] == "pre":
        out.append((clip([("Kick-off ", DIM), (when(detail["start"], now), TEXT),
                          ("  " + countdown(detail["start"], now), PINK)], room), None))
    return out + timeline(detail, room) + stats(detail, room) + commentary(detail, room) + lineups(detail, room)


# ---- Tables and news ----
def table(data, clubs, room):
    if not data or not data["rows"]:
        return _empty("No table for this competition", "[ ] other leagues")
    ids, name_room = {club for club, _ in clubs}, min(max(room - 26, 8), 30)
    out = [(clip([(data["name"], VIOLET, True), ("   [ ] other leagues", DIM)], room), None),
           (clip([("      #  ", DIM), ("Team".ljust(name_room), DIM), ("    P    GD   Pts", DIM)], room), None)]
    for row in data["rows"]:
        mine = row["id"] in ids
        bg = DARK if mine else None
        out.append((clip([("▌", row["color"]) if row["color"] else (" ",), (f" {row['rank']:>3}  ", SOFT, False, bg),
                          (fit(row["team"], name_room).ljust(name_room), TEXT, mine, bg),
                          (f"{row['played']:>5}{row['gd']:>6}{row['points']:>6}", TEXT, mine, bg)], room), None))
    return out


def news(items, clubs, room, now=None):
    if not items:
        return _empty("No news yet")
    wanted = [name for _, name in clubs]
    mine = [i for i in items if names.mentions(i["headline"] + " " + i["about"], wanted)]
    out = []
    for name, group in (("Your clubs", mine), ("Leagues", [i for i in items if i not in mine])):
        if group:
            out.append(_title(name, room, f"{len(group)} stor" + ("ies" if len(group) != 1 else "y")))
            out += [(clip([("  ",), (fit(i["headline"], room - 10), TEXT), (f"  {ago(i['published'], now)}", DIM)], room),
                     ("link", i["link"])) for i in group]
            out.append(([], None))
    return out
