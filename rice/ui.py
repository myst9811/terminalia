"""The look football and chess share, taken from Yash's cricket screen: tabs, badges, the
headline, rules and section breaks, the scrollbar, the footer, the pointer on the selected
row, pulsing live dots and empty screens. Every piece draws on a cricket.canvas.Canvas."""
import math
import re

from cricket.canvas import BLUE, DARK, DIM, INK, LINE, PINK, SOFT, TEXT, VIOLET, YELLOW, blend, pill, width

LIVE = "ff6fb6"  # live dots are drawn in this colour, so pulse can find them; it looks pink
PULSE = 1.6  # seconds for one breath of a live dot
DIM_PINK = "6b3b5c"
BADGES = {"live": (INK, PINK), "break": (INK, YELLOW), "done": (TEXT, LINE), "soon": (INK, BLUE)}
KEY = re.compile(rb"\x1b\[<(\d+);(\d+);(\d+)([Mm])|\x1b[\[O]([\d;]*)([A-Za-z~])|(\x1b)|([^\x1b])")
NAMED = {"A": "up", "B": "down", "C": "right", "D": "left", "H": "home", "F": "end", "Z": "left",
         "5~": "pageup", "6~": "pagedown", "1~": "home", "4~": "end"}
PLAIN = {b"\r": "enter", b"\n": "enter", b"\t": "tab", b"\x03": "ctrl-c", b"\x7f": "back"}


def tabs(canvas, y, names, active, spots):
    """Words, the active one a pink pill, as cricket's tabs. Spots get ("tab", i)."""
    x = 1
    for i, name in enumerate(names):
        label = f" {name} "
        end = canvas.line(x, y, pill(label, INK, PINK)) if i == active else canvas.put(x, y, " " + label + " ", SOFT)
        spots.append((x, end, y, ("tab", i)))
        x = end + 1
    return x


def badge(text, kind):
    fg, bg = BADGES[kind]
    return pill(f" {text} ", fg, bg)


def headline(canvas, y, title, details, found=None):
    """A bold title, soft details, and a badge pinned to the right."""
    room = canvas.w - 4 - (sum(width(p[0]) for p in found) + 2 if found else 0)
    end = canvas.put(2, y, title, TEXT, True, room=room)
    if details and end < 2 + room - 3:
        canvas.put(end + 2, y, details, SOFT, room=2 + room - end - 2)
    if found:
        canvas.line(canvas.w - 2 - sum(width(p[0]) for p in found), y, found)


def rule(canvas, y):
    canvas.put(0, y, "─" * canvas.w, LINE)


def section(name, room, note=""):
    """name ──── note ──── filling room exactly."""
    left = [(name, VIOLET, True), (" ",)]
    middle = [(f" {note} ", SOFT)] if note else []
    used = sum(width(p[0]) for p in left + middle)
    lead = min(4, max(room - used, 0)) if note else 0
    rest = max(room - used - lead, 0)
    return left + ([("─" * lead, LINE)] + middle if note else []) + [("─" * rest, LINE)]


def scrollbar(canvas, top, room, total, scroll):
    if total <= room:
        return
    size = max(room * room // total, 1)
    start = (room - size) * scroll // max(total - room, 1)
    for i in range(size):
        canvas.put(canvas.w - 1, top + start + i, "▐", LINE)


def footer(canvas, keys, note=None):
    y, x = canvas.h - 1, 1
    room = canvas.w - (width(note) + 4 if note else 1)
    for key, what in keys:
        if x + width(key + what) + 3 < room:
            x = canvas.put(canvas.put(x, y, key + " ", PINK), y, what + "   ", DIM)
    if note:
        canvas.put(canvas.w - 2 - width(note), y, note, YELLOW)


def _band(canvas, y, start, end):
    for x in range(max(start, 0), min(end, canvas.w)):
        char, fg, bg, _ = canvas.rows[y][x]
        canvas.rows[y][x] = (char, fg, DARK if bg is None else bg, True)


def pointer(canvas, y):
    """The selected row: a pink edge bar and chevron, a dark band where cells have no colour
    of their own, its text bold. The last column stays free for the scrollbar."""
    _band(canvas, y, 0, canvas.w - 1)
    canvas.put(0, y, "▌", PINK)
    canvas.put(1, y, "❯", PINK, True)


def pointer_block(canvas, x, top, height, wide):
    """The same down a card: the edge bar on every line, the chevron on the first."""
    for y in range(top, min(top + height, canvas.h)):
        _band(canvas, y, x + 1, x + wide)
        canvas.put(x, y, "▌", PINK)
    canvas.put(x + 1, top, "❯", PINK, True)


def pulse_color(now):
    return blend([PINK, DIM_PINK], (1 - math.cos(2 * math.pi * now / PULSE)) / 2)


def pulsing(canvas):
    return any(cell[1] == LIVE for row in canvas.rows for cell in row)


def pulse(canvas, now):
    """Recolours the live dots for this moment of their breath."""
    color = pulse_color(now)
    for row in canvas.rows:
        for x, cell in enumerate(row):
            if cell[1] == LIVE:
                row[x] = (cell[0], color, cell[2], cell[3])


def empty(canvas, top, bottom, title, detail=""):
    middle = top + max((bottom - top) // 2 - 1, 0)
    canvas.put(max((canvas.w - width(title)) // 2, 0), middle, title, TEXT, True)
    if detail:
        canvas.put(max((canvas.w - width(detail)) // 2, 0), middle + 1, detail, SOFT)


def parse_keys(data):
    """Keys as names, mouse events as (button, x, y, pressed); 35 is the mouse moving."""
    found = []
    for m in KEY.finditer(data):
        if m.group(1):
            found.append((int(m.group(1)), int(m.group(2)) - 1, int(m.group(3)) - 1, m.group(4) == b"M"))
        elif m.group(6):
            last = m.group(6).decode()
            found.append(NAMED.get(m.group(5).decode() + last if last == "~" else last, ""))
        elif m.group(7):
            found.append("esc")
        else:
            found.append(PLAIN.get(m.group(8), m.group(8).decode("latin-1")))
    return found
