"""What each chess screen shows, as lines of (parts, target), like football's views."""
import time

from cricket.canvas import BLUE, DARK, DIM, INK, LINE, PINK, SOFT, TEXT, VIOLET, blend, fit, width
from football.views import clip, countdown, when

from rice.ui import LIVE, section

from . import board, moments, players as names

GLYPHS = {"K": "♚", "Q": "♛", "R": "♜", "B": "♝", "N": "♞", "P": "♟"}
# Squares far apart, and pieces far from both, so either colour reads on either square.
LIGHT, DARK_SQUARE = "8f9fd0", "45548a"
WHITE_PIECE, BLACK_PIECE = "ffffff", "0f1426"
# 8×8 pixel pieces for the large board, drawn with half blocks: a square is 8 wide and 4 tall.
PIECES = {
    "K": ["...##...", ".######.", "...##...", "..####..", ".######.", "..####..", ".######.", "........"],
    "Q": ["#..##..#", ".#.##.#.", ".######.", "..####..", "..####..", "..####..", ".######.", "........"],
    "R": [".#.##.#.", ".######.", "..####..", "..####..", "..####..", "..####..", ".######.", "........"],
    "B": ["...##...", "..####..", "..##.#..", "..#.##..", "..####..", "...##...", ".######.", "........"],
    "N": ["..##.#..", ".######.", "####.##.", "...####.", "..####..", "..####..", ".######.", "........"],
    "P": ["........", "...##...", "..####..", "..####..", "...##...", "..####..", ".######.", "........"],
}
PIXEL_ROOM = (104, 40)  # columns and rows the pixel board needs; a smaller window gets symbols
CARD, GAP = 16, 3
BLOCKS = "▁▂▃▄▅▆▇█"
SHOWN = moments.SHOWN


# ---- Small pieces ----
def clock_text(seconds):
    if seconds is None:
        return ""
    left = max(int(seconds), 0)
    hours, minutes, rest = left // 3600, left % 3600 // 60, left % 60
    return f"{hours}:{minutes:02}:{rest:02}" if hours else f"{minutes}:{rest:02}"


def points(score):
    if score is None:
        return ""
    whole, half = int(score), score - int(score) >= 0.5
    return (str(whole) if whole or not half else "") + ("½" if half else "")


def eval_text(move):
    return moments.text(move) if move and (move.get("mate") is not None or move.get("eval") is not None) else ""


def share(move):
    """White's part of the evaluation bar, 0 to 1."""
    if not move:
        return 0.5
    if move.get("mate") is not None:
        return 1.0 if move["mate"] > 0 else 0.0
    if move.get("eval") is None:
        return 0.5
    return 1 / (1 + 10 ** (-move["eval"] / 4))


def remaining(game, color, now, loaded):
    """A player's clock now: the side to move loses the time since the last move."""
    clock = game["white" if color == "w" else "black"]["clock"]
    if clock is None:
        return None
    if game["status"] == "*" and game["turn"] == color and game["last"]:
        return clock - (game["think"] or 0) - (now - loaded)
    return clock


def day(moment):
    return time.strftime("%a %-d %b", time.localtime(moment)) if moment else ""


def _title(name, room=60, note=""):
    return (section(name, room, note), None)


def _empty(title, detail=""):
    """The screen shows this centred: ui.empty."""
    return [([], ("empty", title, detail))]


def _last_move(game):
    return game["moves"][-1] if game["moves"] else None


def game_text(game):
    white, black = names.short(game["white"]["name"]), names.short(game["black"]["name"])
    if game["status"] in SHOWN:
        return f"{white} {SHOWN[game['status']]} {black}"
    count = (len(game["moves"]) + 1) // 2
    return f"{white} v {black}  {eval_text(_last_move(game))}  move {count}".replace("    ", "  ")


# ---- Boards ----
def _square(f, r, last):
    color = DARK_SQUARE if (f + r) % 2 == 0 else LIGHT
    return blend([color, PINK], 0.45) if (f, r) in last else color


def uses_pixels(room, height):
    """Whether the window is big enough for the large board."""
    return height is not None and room >= PIXEL_ROOM[0] and height >= PIXEL_ROOM[1]


def board_origin():
    """Where the first square of the large board is, counted from the start of the game view's lines."""
    return 1, 2  # after the top player's line; after the rank numbers


def pixel_board_lines(cells, last=(), flip=False, drawn=True):
    """33 rows, 66 wide: the board in pixel pieces with ranks on the left, then the files.
    Without drawn, only the squares: pictures of the pieces go on top of them."""
    out = []
    ranks = range(8) if flip else range(7, -1, -1)
    files = list(range(7, -1, -1)) if flip else list(range(8))
    for r in ranks:
        for row in range(4):
            parts = [(f"{r + 1} " if row == 2 else "  ", DIM)]
            for f in files:
                piece, bg = cells.get((f, r)), _square(f, r, last)
                if not piece or not drawn:
                    parts.append(("        ", TEXT, False, bg))
                    continue
                top, low = PIECES[piece.upper()][2 * row], PIECES[piece.upper()][2 * row + 1]
                drawn = "".join("█" if t == "#" and b == "#" else "▀" if t == "#" else "▄" if b == "#" else " "
                                for t, b in zip(top, low))
                parts.append((drawn, WHITE_PIECE if piece.isupper() else BLACK_PIECE, False, bg))
            out.append(parts)
    out.append([("  ",)] + [("   " + board.FILES[f] + "    ", DIM) for f in files])
    return out


def board_lines(cells, last=(), flip=False, wide=2, tall=1, labels=True):
    """Rows of a board, white at the bottom unless flipped; labels add ranks on the left and files below."""
    out = []
    ranks = range(8) if flip else range(7, -1, -1)
    files = list(range(7, -1, -1)) if flip else list(range(8))
    left = (wide - 1) // 2
    for r in ranks:
        for row in range(tall):
            middle = row == tall // 2
            parts = [(f"{r + 1} " if middle else "  ", DIM)] if labels else []
            for f in files:
                color = _square(f, r, last)
                piece = cells.get((f, r)) if middle else None
                glyph = GLYPHS[piece.upper()] if piece else " "
                parts.append((" " * left + glyph + " " * (wide - 1 - left),
                              WHITE_PIECE if piece and piece.isupper() else BLACK_PIECE, True, color))
            out.append(parts)
    if labels:
        out.append([("  ",)] + [(" " * left + board.FILES[f] + " " * (wide - 1 - left), DIM) for f in files])
    return out


def _side(game, color, wanted, now, loaded, room):
    found = game["white" if color == "w" else "black"]
    to_move = game["status"] == "*" and game["turn"] == color and bool(game["last"])
    clock = clock_text(remaining(game, color, now, loaded))
    mine = names.followed(found["name"], wanted)
    label = (found["title"] + " " if found["title"] else "") + names.short(found["name"])
    return clip([(label, PINK if mine else TEXT, mine)], room - width(clock) - 1) + [(" ",), (clock, PINK if to_move else SOFT, to_move)]


def card_lines(game, wanted, now, loaded, chosen=False):
    """Twelve lines, CARD wide: black, the board, white, the evaluation bar, the result."""
    cells = board.Position.from_fen(game["fen"]).cells
    lines = [_side(game, "b", wanted, now, loaded, CARD)]
    lines += board_lines(cells, board.uci_squares(game["last"]), wide=2, tall=1, labels=False)
    lines.append(_side(game, "w", wanted, now, loaded, CARD))
    filled = round(share(_last_move(game)) * CARD)
    lines.append([("━" * filled, TEXT), ("━" * (CARD - filled), LINE)])
    if game["status"] in SHOWN:
        state = [(SHOWN[game["status"]], PINK, True)]
    else:
        state = [(eval_text(_last_move(game)) or "live" if game["last"] else "not started", SOFT)]
    lines.append(clip(state + [(f"  board {game['board']}", DIM)], CARD))
    return lines


def order(found, wanted):
    """Games of your players first, then by board."""
    return sorted(found["games"], key=lambda g: (not (names.followed(g["white"]["name"], wanted)
                                                      or names.followed(g["black"]["name"], wanted)), g["board"]))


def grid(found, wanted, now, room, chosen=0):
    games = order(found, wanted) if found else []
    if not games:
        return _empty("No games in this round yet", (found or {}).get("name", ""))
    per = max(1, min(len(games), (room + GAP) // (CARD + GAP)))
    out = []
    for at in range(0, len(games), per):
        group = games[at:at + per]
        blocks = [card_lines(g, wanted, now, found["loaded"], at + i == chosen) for i, g in enumerate(group)]
        target = ("columns", tuple(g["id"] for g in group), CARD + GAP) if per > 1 else ("game", group[0]["id"])
        for row in range(len(blocks[0])):
            parts = []
            for i, block in enumerate(blocks):
                parts += ([(" " * GAP,)] if i else []) + block[row]
            out.append((parts, target))
        out.append(([], None))
    return out


# ---- Lists ----
def events(data, now, room):
    if not data:
        return _empty("Loading the events…")
    out, name_room = [], min(max(room - 44, 12), 50)  # names stay near the rest in wide windows
    for title, key in (("Live", "live"), ("Upcoming", "upcoming"), ("Recent", "recent")):
        if not data.get(key):
            continue
        count = len(data[key])
        out.append(_title(title, room, f"{count} event" + ("s" if count != 1 else "")))
        for found in data[key]:
            current = found["round"]
            if key == "live":
                mark = ("● ", LIVE)
                state = (f"{current['name']} · live", PINK) if current["ongoing"] else \
                    (f"{current['name']} · {countdown(current['starts'], now) or 'today'}", SOFT)
            else:
                mark = ("  ",)
                state = ("from " + day(found["start"]), SOFT) if key == "upcoming" else ("ended " + day(found["end"]), DIM)
            out.append((clip([mark, (fit(found["name"], name_room).ljust(name_room), TEXT, key == "live"), ("  ",),
                              (fit(found["location"], 16).ljust(16), DIM), ("  ",), state], room), ("event", found)))
        out.append(([], None))
    return out or _empty("No elite events right now", "Elite and major events appear here when Lichess broadcasts them")


def parts(tour, room):
    out = [_title(tour["group"] or tour["name"], room, "choose a part"), ([], None)]
    out += [(clip([("  ",), (name, TEXT)], room), ("part", part)) for part, name in tour["parts"]]
    return out


def standings(rows, wanted, room):
    if not rows:
        return _empty("No standings yet", "They appear after the first round")
    name_room = min(max(room - 40, 12), 30)
    out = [(clip([("   #  ", DIM), ("Player".ljust(name_room), DIM), ("  Fed   Rating  Pts   G   Perf", DIM)], room), None),
           ([], None)]
    for row in rows:
        mine = names.followed(row["name"], wanted)
        bg = DARK if mine else None
        label = (row["title"] + " " if row["title"] else "") + row["name"]
        out.append((clip([(f"{row['rank']:>4}  ", SOFT, False, bg), (fit(label, name_room).ljust(name_room), TEXT, mine, bg),
                          (f"  {row['fed']:<4} {row['rating'] or '':>7} {points(row['score']):>4} {row['played']:>3} "
                           f"{row['performance'] or '':>6}", TEXT, mine, bg)], room), None))
    return out


def rounds(tour, now, room):
    if not tour or not tour["rounds"]:
        return _empty("No rounds yet")
    out = []
    for found in tour["rounds"]:
        if found["ongoing"]:
            state = ("live", PINK, True)
        elif found["finished"]:
            state = ("finished", DIM)
        else:
            state = (countdown(found["starts"], now), SOFT)
        out.append((clip([(fit(found["name"], 22).ljust(22), TEXT, found["ongoing"]),
                          (when(found["starts"], now).ljust(22), SOFT), state], room), ("round", found["id"])))
    return out


# ---- One game ----
def _moves(moves, at, height):
    lines = []
    for n in range(0, len(moves), 2):
        parts = [(f"{n // 2 + 1:>3}. ", DIM)]
        for i in (n, n + 1):
            if i < len(moves):
                current = i == at - 1
                parts.append((f"{moves[i]['san']:<9}", INK if current else TEXT, current, PINK if current else None))
        lines.append(parts)
    if len(lines) > height:
        start = max(0, min(max(at - 1, 0) // 2 - height // 2, len(lines) - height))
        lines = lines[start:start + height]
    return lines


def graph(moves, at, room):
    """The evaluation over the game as one row of blocks, the shown move in pink."""
    if not moves or room < 4:
        return []
    count = min(len(moves), room)
    out = []
    for k in range(count):
        first, after = k * len(moves) // count, (k + 1) * len(moves) // count
        level = BLOCKS[min(int(share(moves[first]) * 8), 7)]
        out.append((level, PINK if at and first <= at - 1 < max(after, first + 1) else SOFT))
    return out


def known(moves, at):
    """The latest move up to move number at whose evaluation is known, and its number; the bar
    keeps showing it while the newest position is still being looked at."""
    for i in range(min(at, len(moves)), 0, -1):
        if moves[i - 1].get("eval") is not None or moves[i - 1].get("mate") is not None:
            return moves[i - 1], i
    return None, 0


def shown(found, positions, at):
    """The pieces on the board at move at (None: live), the last move's squares, and at as a number."""
    end = len(found["moves"])
    at = end if at is None else max(0, min(at, end))
    if at == end:
        return board.Position.from_fen(found["fen"]).cells, board.uci_squares(found["last"]), at
    position, squares = positions[min(at, len(positions) - 1)]
    return position.cells, squares or (), at


def game(found, positions, at, flip, wanted, now, loaded, room, height=None, pictures=False):
    """The large board with its evaluation bar and players, the moves beside it, then the graph."""
    moves, end = found["moves"], len(found["moves"])
    cells, last, at = shown(found, positions, at)
    move, measured = known(moves, at)
    top, bottom = ("w", "b") if flip else ("b", "w")
    left = [_full_side(found, top, wanted, now, loaded)]
    pixels = uses_pixels(room, height)
    rows = pixel_board_lines(cells, last, flip, drawn=not pictures) if pixels else \
        board_lines(cells, last, flip, wide=4, tall=2, labels=True)
    tall = len(rows) - 1  # the board without its file letters
    filled = round(share(move) * tall)
    for i, row in enumerate(rows):
        if i < tall:
            whites = i < filled if flip else i >= tall - filled
            row = row + [(" ",), ("██", "e8ecf8" if whites else LINE)]
        left.append(row)
    left.append(_full_side(found, bottom, wanted, now, loaded))
    older = f"  after move {(measured + 1) // 2}" if move and measured < at else ""
    left.append([("  ",), (eval_text(move) or "", SOFT, True), (older, DIM)])
    board_room = 72 if pixels else 42
    side_room = room - board_room - 2
    tags = found.get("tags") or {}
    opening = " ".join(x for x in (tags.get("ECO", "").strip("?"), tags.get("Opening", "").strip("?")) if x)
    if found["status"] in SHOWN:
        state = (f"Result {SHOWN[found['status']]}", PINK, True)
    elif at == end:
        state = ("Live", PINK, True)
    else:
        state = (f"Move {(at + 1) // 2} of {(end + 1) // 2}   end: back to live", SOFT)
    graph_room = (side_room if pixels else room) - 12
    extra = [[], [("Evaluation  ", DIM)] + graph(moves, at, graph_room)] + ([[(opening, DIM)]] if opening else []) + [[state]]
    if pixels:  # beside the board, under the moves, so the whole view fits in 40 rows
        right = _moves(moves, at, len(left) - len(extra)) + extra
        rows_after = []
    else:
        right, rows_after = _moves(moves, at, len(left)), extra
    out = []
    for i in range(max(len(left), len(right))):
        row = clip(left[i] if i < len(left) else [], board_room) + [("  ",)] + clip(right[i] if i < len(right) else [], side_room)
        out.append((clip(row, room), None))
    return out + [(clip(row, room), None) for row in rows_after]


def _full_side(found, color, wanted, now, loaded):
    player = found["white" if color == "w" else "black"]
    to_move = found["status"] == "*" and found["turn"] == color and bool(found["last"])
    clock = clock_text(remaining(found, color, now, loaded))
    mine = names.followed(player["name"], wanted)
    label = f"{player['title'] + ' ' if player['title'] else ''}{player['name']}  {player['rating'] or ''} {player['fed']}"
    return clip([("  ",), (label, PINK if mine else TEXT, True)], 30) + [(f"{clock:>9}", PINK if to_move else SOFT, to_move)]
