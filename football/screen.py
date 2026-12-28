"""The football screen: tabs, keys, loading in the background, and the big moments."""
import os
import re
import select
import signal
import subprocess
import sys
import termios
import threading
import time
import tty

from cricket.canvas import BLUE, DARK, DIM, INK, PINK, SOFT, TEXT, VIOLET, YELLOW, Canvas, GLYPHS, big_width, fit, paint, pill, width
from rice import me, ui

from . import clubs as names, feed, letters, moments, views  # noqa: F401 (letters adds big letters)

TABS = ("My clubs", "Match", "Today", "Tables", "News")
KEY = re.compile(rb"\x1b\[<(\d+);(\d+);(\d+)([Mm])|\x1b[\[O]([\d;]*)([A-Za-z~])|(\x1b)|([^\x1b])")
NAMED = {"A": "up", "B": "down", "C": "right", "D": "left", "H": "home", "F": "end", "Z": "left",
         "5~": "pageup", "6~": "pagedown", "1~": "home", "4~": "end"}
HELP = ("←  →  1-5     switch tabs", "↑  ↓  wheel   move and scroll", "enter, click   open", "[  ]           other live match, other table",
        "o              open on ESPN", "r              load again now", "?              this help", "esc  q         close")


def _open(link):
    if str(link).startswith("https://"):
        subprocess.Popen(["open", link], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _copy(base):
    canvas = Canvas(base.w, base.h)
    canvas.rows = [list(row) for row in base.rows]
    return canvas


class Loader(threading.Thread):
    """Keeps what the tabs show up to date. Read its fields while holding change."""

    def __init__(self, wake, profile):
        super().__init__(daemon=True)
        self.wake, self.profile = wake, profile
        self.change = threading.Condition()  # its lock can be taken twice by the same thread
        self.clubs, self.cards, self.today, self.tables, self.news = [], {}, [], {}, []
        self.match = self.detail = None
        self.moments, self.ready, self.due = [], False, {}

    def open(self, match):
        with self.change:
            if not self.match or self.match["id"] != match["id"]:
                self.match, self.detail = match, None
            self.due["match"] = 0
            self.change.notify_all()

    def ask(self):
        with self.change:
            self.due = dict.fromkeys(self.due, 0)
            self.change.notify_all()

    def colors(self):
        return {club: names.colors(club, name, self.profile) for club, name in self.clubs}

    # ---- Jobs: each gives back the seconds until it is due again ----
    def load_clubs(self):
        cards = {club: feed.card(club) for club, _ in self.clubs}
        with self.change:
            self.cards = cards
        return 30 if any(c["live"] for c in cards.values()) else 600

    def load_today(self):
        with self.change:
            cards = list(self.cards.values())
        matches = feed.today(feed.today_codes(self.profile, cards))
        with self.change:
            self.today = matches
        return 60 if any(m["state"] == "in" for m in matches) else 600

    def load_tables(self):
        tables = {}
        for code in feed.leagues(self.profile):
            try:
                tables[code] = feed.table(code)
            except feed.Offline:
                pass
        with self.change:
            self.tables = tables
        return 1800

    def load_news(self):
        items = feed.news(feed.leagues(self.profile))
        with self.change:
            self.news = items
        return 1800

    def load_match(self):
        with self.change:
            match = self.match
        if not match:
            return 3600
        detail = feed.detail(match["league"], match["id"])
        with self.change:
            if not self.match or self.match["id"] != detail["id"]:
                return 0  # another match was opened meanwhile
            old, self.detail = self.detail, detail
            if not feed.easy():
                self.moments += moments.new(old, detail, self.colors())
        if detail["state"] == "in":
            return 60 if feed.easy() else 15
        return 3600 if detail["state"] == "post" else 60

    def run(self):
        try:
            self.clubs = feed.clubs(self.profile)
        except Exception:
            self.clubs = []
        jobs = {"clubs": self.load_clubs, "today": self.load_today, "tables": self.load_tables,
                "news": self.load_news, "match": self.load_match}
        feed.state["cache_first"] = True  # first what was kept, so the screen fills at once
        for job in jobs.values():
            try:
                job()
            except Exception:
                pass
        feed.state["cache_first"] = False
        with self.change:
            self.ready = True
            for job in jobs:
                self.due[job] = 0
        self.wake()
        # The match you look at has a thread of its own, so opening one never waits for the rest.
        threading.Thread(target=self.serve, args=({"match": jobs.pop("match")},), daemon=True).start()
        self.serve(jobs)

    def serve(self, jobs):
        failures = 0
        while True:
            with self.change:
                waiting = [job for job in jobs if self.due[job] <= time.time()]
                if not waiting:
                    self.change.wait(max(0.5, min(self.due[job] for job in jobs) - time.time()))
                    continue
                job = waiting[0]
                claim = self.due[job] = time.time() + 10 ** 6
            try:
                every, failures = jobs[job](), 0
            except Exception:
                failures += 1
                every = min(15 * 2 ** min(failures - 1, 5), 300)
            with self.change:
                if self.due[job] == claim:  # nobody asked for it again meanwhile
                    self.due[job] = time.time() + every
            self.wake()


class Screen:
    def __init__(self, words=()):
        self.read_end, self.write_end = os.pipe()
        os.set_blocking(self.read_end, False)
        os.set_blocking(self.write_end, False)
        self.profile, _ = me.load()
        self.loader = Loader(self.wake, self.profile)
        self.words = list(words)
        self.tab = self.scroll = self.picked = self.table_at = 0
        self.help = self.chosen = False
        self.shown, self.spots, self.selected, self.hits, self.base = [], [], None, {}, None

    def wake(self):
        try:
            os.write(self.write_end, b".")
        except OSError:
            pass

    def my_cards(self):
        return [self.loader.cards[club] for club, _ in self.loader.clubs if club in self.loader.cards]

    def choose(self):
        """Opens your club's live match by itself, once, when the first data is there."""
        load = self.loader
        if self.chosen or not load.ready:
            return
        self.chosen = True
        if self.words:
            found = load.cards.get(names.find(self.words, load.clubs))
            match = found and (found["live"] or found["next"] or found["last"])
        else:
            match = next((c["live"] for c in self.my_cards() if c["live"]), None)
        if match:
            load.open(match)
            self.tab = 1

    # ---- Drawing ----
    def draw(self):
        try:
            size = os.get_terminal_size(sys.stdout.fileno())
        except OSError:
            size = os.terminal_size((80, 24))
        canvas = Canvas(max(size.columns, 30), max(size.lines, 8))
        if self.shown and (len(self.shown), len(self.shown[0])) != (canvas.h, canvas.w):
            self.shown = []
            sys.stdout.write("\033[0m\033[2J")
        self.spots, self.hits = [], {}
        with self.loader.change:
            ui.tabs(canvas, 0, TABS, self.tab, self.spots)
            top = self.match_head(canvas, 2) if self.tab == 1 and self.loader.match else 2
            self.body(canvas, top, canvas.h - 2, self.lines(canvas.w - 6))
            since = feed.state["offline"]
            ui.footer(canvas, (("↑↓", "move"), ("enter", "open"), ("←→", "tabs"), ("o", "ESPN"), ("?", "help"), ("q", "close")),
                      f"offline, {max(int((time.time() - since) // 60), 1)} min old" if since else None)
            if self.help:
                self.help_box(canvas)
        self.base = canvas
        self.show(self.pulsed(canvas))
        return canvas

    def pulsed(self, canvas):
        """A copy with the live dots at this moment of their breath; none in easy mode."""
        copy = _copy(canvas)
        if not feed.easy():
            ui.pulse(copy, time.time())
        return copy

    def show(self, canvas):
        sys.stdout.write(paint(canvas.rows, self.shown))
        sys.stdout.flush()
        self.shown = canvas.rows

    def lines(self, room):
        load, moment = self.loader, time.time()
        if not load.ready:
            return [([], ("empty", "Loading…", ""))]
        if self.tab == 0:
            found = self.my_cards()
            if load.clubs and not found:
                return [([], ("empty", "Your clubs are loading", "Trying again in a moment"))]
            self.picked %= max(len(found), 1)
            return views.cards(found, load.colors(), moment, room)
        if self.tab == 1:
            if not load.match:
                return [([], ("empty", "No match open", "Pick one in My clubs or Today"))]
            return views.match_body(load.detail, moment, room) if load.detail else [([], ("empty", "Loading the match…", ""))]
        if self.tab == 2:
            coming = [c["next"] for c in self.my_cards() if c["next"]]
            first = min(coming, key=lambda m: m["start"], default=None)
            nothing = f"Next: {first['home']['short']} v {first['away']['short']} · {views.when(first['start'])}" if first else ""
            return views.today(load.today, load.clubs, moment, room, nothing)
        if self.tab == 3:
            codes = [code for code in feed.leagues(self.profile) if code in load.tables]
            return views.table(load.tables[codes[self.table_at % len(codes)]] if codes else None, load.clubs, room)
        return views.news(load.news, load.clubs, room, moment)

    def body(self, canvas, top, bottom, lines):
        """Lines from column 3; the pointer on the picked row or card; the scrollbar."""
        room = max(bottom - top, 1)
        if len(lines) == 1 and lines[0][1] and lines[0][1][0] == "empty":
            ui.empty(canvas, top, bottom, lines[0][1][1], lines[0][1][2])
            return
        targets = [i for i, (_, target) in enumerate(lines) if target] if self.tab in (2, 4) else []
        self.selected = None
        if targets:
            self.picked = min(max(self.picked, 0), len(targets) - 1)
            at = targets[self.picked]
            self.selected = lines[at][1]
            self.scroll = min(self.scroll, at) if at < self.scroll + room else at - room + 1
        self.scroll = min(max(self.scroll, 0), max(len(lines) - room, 0))
        chosen = self.my_cards()[self.picked]["id"] if self.tab == 0 and self.my_cards() else None
        block = []  # the rows of the chosen card, and its column
        for y, (parts, target) in enumerate(lines[self.scroll:self.scroll + room]):
            row, index = top + y, self.scroll + y
            end = canvas.line(3, row, parts, room=canvas.w - 5)
            if target:
                self.spots.append((3, end, row, target))
            if targets and index in targets:
                self.hits[row] = targets.index(index)
            if targets and index == targets[self.picked]:
                ui.pointer(canvas, row)
            if chosen and target and target[0] == "columns" and chosen in target[1]:
                block.append((row, 3 + target[1].index(chosen) * target[2] - 2, target[2] - 1))
            elif chosen and target == ("club", chosen):
                block.append((row, 1, canvas.w - 3))
        if block:
            ui.pointer_block(canvas, block[0][1], block[0][0], len(block), block[0][2])
        ui.scrollbar(canvas, top, room, len(lines), self.scroll)

    def match_head(self, canvas, top):
        """Cricket's head: the headline with its badge, the big score, the minute, a rule."""
        load = self.loader
        match, colors = load.detail or load.match, load.colors()
        home, away = match["home"], match["away"]
        if match["state"] == "in" and match["detail"] in ("HT", "Half Time"):
            found = ui.badge("HALF TIME", "break")
        elif match["state"] == "in":
            found = ui.badge(f"LIVE {match['detail']}".strip(), "live")
        elif match["state"] == "post":
            found = ui.badge("FULL TIME" if match["detail"] in ("FT", "") else match["detail"], "done")
        else:
            found = ui.badge("KICK-OFF " + views.when(match["start"]), "soon")
        details = " · ".join(x for x in (match["competition"], (load.detail or {}).get("venue", "")) if x)
        ui.headline(canvas, top, f"{home['short']} v {away['short']}", details, found)
        digits = views.big_score(match)
        x = 3
        end = canvas.big(x, top + 2, digits, [PINK, VIOLET, BLUE])
        for i, team in enumerate((home, away)):
            color = views.lift(colors[team["id"]][0]) if team["id"] in colors else TEXT
            canvas.put(end + 4, top + 3 + i, team["name"], color, True, room=canvas.w - end - 8)
        if match["state"] == "pre":
            status = f"{views.when(match['start'])}  ·  {views.countdown(match['start'])}"
        else:
            status = match["detail"]
        canvas.put(x, top + 6, status, PINK if match["state"] == "in" else SOFT)
        ui.rule(canvas, top + 8)
        return top + 10

    def help_box(self, canvas):
        w, h = max(width(line) for line in HELP) + 6, len(HELP) + 4
        x0, y0 = max((canvas.w - w) // 2, 0), max((canvas.h - h) // 2, 0)
        for y in range(h):
            canvas.put(x0, y0 + y, " " * w, bg=DARK)
        canvas.put(x0 + 3, y0 + 1, "Keys", VIOLET, True, bg=DARK)
        for i, line in enumerate(HELP):
            canvas.put(x0 + 3, y0 + 3 + i, line, TEXT, bg=DARK)

    # ---- Moments ----
    def play(self, base, moment, stdin):
        """Plays one moment over the screen. A key skips it and gives back False."""
        big = moment["size"] == "big" and base.h >= 14 and base.w >= 40
        for canvas, hold in (self.big_frames(base, moment) if big else self.banner_frames(base, moment)):
            self.show(canvas)
            if select.select([stdin], [], [], hold)[0]:
                self.keys()
                return False
        return True

    def big_frames(self, base, moment):
        colors = [views.lift(c) for c in moment["colors"]]
        word, mid = "GOAL", max(base.h // 2 - 6, 1)
        wide = big_width(word)
        target = max((base.w - wide) // 2, 0)
        club = names.BIG.get(moment["club"]) or "".join(c for c in moment["lines"][0].upper() if c in GLYPHS)
        for step in range(11):
            canvas = _copy(base)
            for y in range(mid - 1, min(mid + 12, base.h - 1)):
                canvas.put(0, y, " " * base.w, bg=INK)
            canvas.big(int(-wide + (target + wide) * step / 10), mid, word, colors)
            yield canvas, 0.03
        canvas = _copy(canvas)  # the last frame is on screen: change a copy, or nothing would be drawn
        if club and big_width(club) <= base.w - 4:
            canvas.big(max((base.w - big_width(club)) // 2, 0), mid + 5, club, colors[::-1])
        for i, line in enumerate(moment["lines"][1:]):
            canvas.put(max((base.w - width(line)) // 2, 0), mid + 10 + i, line, TEXT, True, bg=INK)
        yield canvas, 2.6

    def banner_frames(self, base, moment):
        bg = moment["colors"][0] if moment["colors"] else DARK
        fg = views.ink(bg) if moment["colors"] else TEXT
        line, y = moment["lines"][0] if moment["size"] != "big" else " · ".join(moment["lines"]), max(base.h // 2 - 1, 1)
        hold = 1.6 if moment["size"] == "small" else 2.4
        for share in (0.34, 0.67, 1.0):
            canvas = _copy(base)
            for row in (y - 1, y, y + 1):
                canvas.put(0, row, " " * int(base.w * share), bg=bg)
            if share == 1.0:
                canvas.put(max((base.w - width(line)) // 2, 0), y, line, fg, True, bg=bg)
            yield canvas, 0.04 if share < 1 else hold

    # ---- Keys ----
    def keys(self):
        data = os.read(sys.stdin.fileno(), 4096)
        if not data:
            return ["quit"]
        if data.endswith(b"\x1b") and select.select([sys.stdin], [], [], 0.03)[0]:
            data += os.read(sys.stdin.fileno(), 4096)
        return [{"esc": "quit", "ctrl-c": "quit", "tab": "right"}.get(k, k) if isinstance(k, str) else k
                for k in ui.parse_keys(data)]

    def hover(self, x, y):
        """The mouse moved: the pointer goes to the row or card under it."""
        if y in self.hits:
            self.picked = self.hits[y]
            return
        for x0, x1, row, target in self.spots:
            if row == y and x0 <= x < x1 and target[0] in ("columns", "club") and self.tab == 0:
                club = target[1][min((x - x0) // target[2], len(target[1]) - 1)] if target[0] == "columns" else target[1]
                ids = [c["id"] for c in self.my_cards()]
                if club in ids:
                    self.picked = ids.index(club)
                return

    def go(self, tab):
        self.tab, self.scroll = tab % len(TABS), 0
        if self.tab in (2, 4):
            self.picked = 0

    def move(self, step, wheel=False):
        if self.tab == 0:
            self.picked = (self.picked + (1 if step > 0 else -1)) % max(len(self.my_cards()), 1)
        elif self.tab in (2, 4):
            self.picked += step if not wheel else (1 if step > 0 else -1)
        else:
            self.scroll += step

    def activate(self, target):
        load = self.loader
        if target[0] == "tab":
            self.go(target[1])
        elif target[0] == "club":
            found = load.cards.get(target[1])
            match = found and (found["live"] or found["next"] or found["last"])
            if match:
                load.open(match)
                self.go(1)
        elif target[0] == "match":
            load.open(target[1])
            self.go(1)
        elif target[0] == "link":
            _open(target[1])

    def other(self, step):
        """[ and ]: another of your clubs' live matches, or another league's table."""
        if self.tab == 3:
            self.table_at += step
        elif self.tab == 1:
            live = [c["live"] for c in self.my_cards() if c["live"]]
            ids = [m["id"] for m in live]
            if live:
                at = ids.index(self.loader.match["id"]) if self.loader.match and self.loader.match["id"] in ids else -1
                self.loader.open(live[(at + step) % len(live)])

    def press(self, key):
        """False closes the screen."""
        if self.help:
            self.help = False
            return True
        if isinstance(key, tuple):
            button, x, y, down = key
            if button in (32, 35):  # the mouse moved
                self.hover(x, y)
            elif button in (64, 65):
                self.move(-3 if button == 64 else 3, wheel=True)
            elif button == 0 and down:
                for x0, x1, row, target in self.spots:
                    if row == y and x0 <= x < x1:
                        if target[0] == "columns":
                            target = ("club", target[1][min((x - x0) // target[2], len(target[1]) - 1)])
                        self.activate(target)
                        break
            return True
        page = 10
        if key in ("quit", "q"):
            return False
        if key in ("up", "k"):
            self.move(-1)
        elif key in ("down", "j"):
            self.move(1)
        elif key == "pageup":
            self.move(-page)
        elif key in ("pagedown", " "):
            self.move(page)
        elif key in ("home", "g"):
            self.scroll = 0
        elif key in ("right", "l"):
            self.go(self.tab + 1)
        elif key in ("left", "h"):
            self.go(self.tab - 1)
        elif key and key in "12345":
            self.go(int(key) - 1)
        elif key in ("[", "]"):
            self.other(-1 if key == "[" else 1)
        elif key == "?":
            self.help = True
        elif key == "r":
            self.loader.ask()
        elif key == "enter":
            if self.tab == 0 and self.my_cards():
                self.activate(("club", self.my_cards()[self.picked % len(self.my_cards())]["id"]))
            elif self.selected:
                self.activate(self.selected)
        elif key == "o":
            self.open_link()
        return True

    def open_link(self):
        load = self.loader
        if self.tab == 1 and (load.detail or load.match):
            _open((load.detail or load.match)["link"])
        elif self.tab == 0 and self.my_cards():
            found = self.my_cards()[self.picked % len(self.my_cards())]
            match = found["live"] or found["next"] or found["last"]
            _open(match["link"] if match else "")
        elif self.selected and self.selected[0] == "match":
            _open(self.selected[1]["link"])
        elif self.selected and self.selected[0] == "link":
            _open(self.selected[1])

    # ---- Running ----
    def wait(self, stdin, longest):
        """Waits for a key or the loader. Live dots breathe meanwhile: only they are redrawn."""
        breathing = self.base is not None and not feed.easy() and ui.pulsing(self.base)
        deadline = time.time() + longest
        while True:
            ready = select.select([stdin, self.read_end], [], [], min(0.12, deadline - time.time()) if breathing else longest)[0]
            if ready or not breathing or time.time() >= deadline:
                return ready
            self.show(self.pulsed(self.base))

    def run(self):
        self.loader.start()
        stdin, saved = sys.stdin.fileno(), termios.tcgetattr(sys.stdin.fileno())
        for name in (signal.SIGTERM, signal.SIGHUP):
            signal.signal(name, lambda *_: sys.exit(0))
        signal.signal(signal.SIGWINCH, lambda *_: None)
        signal.set_wakeup_fd(self.write_end, warn_on_full_buffer=False)
        try:
            tty.setcbreak(stdin)
            sys.stdout.write("\033[?1049h\033[?25l\033[?1000h\033[?1003h\033[?1006h\033[2J")
            while True:
                with self.loader.change:
                    self.choose()
                canvas = self.draw()
                with self.loader.change:
                    queue, self.loader.moments = self.loader.moments[:moments.LIMIT], []
                for moment in queue:
                    if not self.play(canvas, moment, stdin):
                        break
                if queue:
                    continue  # draw the screen again over the moment
                # Wakes for a key, for news from the loader, and every 30 seconds for the clocks;
                # while a live dot is on screen, also to let it breathe.
                ready = self.wait(stdin, 30 - time.time() % 30)
                if self.read_end in ready:
                    try:
                        os.read(self.read_end, 4096)
                    except BlockingIOError:
                        pass
                if stdin in ready and not all([self.press(key) for key in self.keys()]):
                    return
        except KeyboardInterrupt:
            pass
        finally:
            try:
                sys.stdout.write("\033[0m\033[?1000l\033[?1003l\033[?1006l\033[?25h\033[?1049l")
                sys.stdout.flush()
                termios.tcsetattr(stdin, termios.TCSADRAIN, saved)
            except OSError:  # the terminal is already gone, as when its window closes
                os._exit(0)
