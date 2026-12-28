"""The chess screen: events, an event's boards, standings and rounds, and one game."""
import os
import select
import signal
import subprocess  # noqa: F401 (used through football.screen._open)
import sys
import termios
import threading
import time
import tty

from cricket.canvas import DARK, DIM, INK, PINK, SOFT, TEXT, VIOLET, YELLOW, Canvas, paint, pill, width
from football.screen import _copy, _open
from rice import me, ui

from . import board, engine, feed, graphics, moments, views

TABS = ("Boards", "Standings", "Rounds")
HELP = ("enter, click   open", "esc  ⌫         back", "←  →  1-3     tabs, or moves in a game", "[  ]           other round",
        "home  end      first move, back to live", "f              flip the board", "o              open on Lichess",
        "r              load again now", "?              this help", "q              close")


class Loader(threading.Thread):
    """Keeps what the screens show up to date. Read its fields while holding change."""

    def __init__(self, wake, wanted):
        super().__init__(daemon=True)
        self.wake, self.wanted = wake, wanted
        self.change = threading.Condition()
        self.events = self.tour = self.round = None
        self.standings, self.tour_id, self.round_id = [], None, None
        self.moments, self.ready, self.due = [], False, {}
        self.watch, self.known = None, {}  # the game on screen; evaluations by position
        self.engine, self.engine_failed = None, False

    def watch_game(self, game_id):
        """The game whose evaluations to ask the cloud for, or None."""
        with self.change:
            self.watch = game_id
            if game_id:
                self.due["round"] = 0
                self.change.notify_all()

    def open_tour(self, tour_id):
        with self.change:
            if tour_id != self.tour_id:
                self.tour_id, self.tour, self.round_id, self.round, self.standings = tour_id, None, None, None, []
            self.due.update(tour=0, standings=0, round=0)
            self.change.notify_all()

    def open_round(self, round_id):
        with self.change:
            if round_id != self.round_id:
                self.round_id, self.round = round_id, None
            self.due["round"] = 0
            self.change.notify_all()

    def ask(self):
        with self.change:
            self.due = dict.fromkeys(self.due, 0)
            self.change.notify_all()

    def ongoing(self):
        return bool(self.round and self.round["ongoing"]) or bool(self.tour and any(r["ongoing"] for r in self.tour["rounds"]))

    # ---- Jobs: each gives back the seconds until it is due again ----
    def load_events(self):
        found = feed.events()
        with self.change:
            self.events = found
        return 300

    def load_tour(self):
        with self.change:
            tour_id = self.tour_id
        if not tour_id:
            return 3600
        found = feed.tour(tour_id)
        with self.change:
            if self.tour_id != tour_id:
                return 0
            self.tour = found
            if not self.round_id and found["default"]:
                self.round_id, self.due["round"] = found["default"], 0
                self.change.notify_all()
            return 60 if self.ongoing() else 300

    def load_round(self):
        with self.change:
            round_id = self.round_id
        if not round_id:
            return 3600
        found = feed.round(round_id)
        self.evaluate(found)
        with self.change:
            if self.round_id != round_id:
                return 0
            old, self.round = self.round, found
            if not feed.easy():
                self.moments += moments.new(old, found, self.wanted)
        return (60 if feed.easy() else 5) if found["ongoing"] else 300

    def evaluate(self, found):
        """Live games come without evaluations. For the game on screen, Stockfish looks at the
        latest position and then earlier ones, about a second's worth per update; without
        Stockfish, Lichess's cloud is asked about one. What comes back is kept for every board."""
        with self.change:
            watch, known = self.watch, dict(self.known)
        game = next((g for g in found["games"] if g["id"] == watch), None)
        local = self.local_engine() if game else None
        for _ in range(4 if local else 1):
            fen = feed.next_unknown(game, known) if game else None
            if not fen:
                break
            try:
                answer = local.evaluate(fen) if local else feed.cloud_eval(fen)
            except OSError:
                self.engine, self.engine_failed = None, True  # Stockfish stopped: the cloud from now on
                break
            except feed.Offline:
                break  # not kept: asked again next time
            with self.change:
                self.known[feed.key(fen)] = known[feed.key(fen)] = answer
        for each in found["games"]:
            feed.apply_evals(each, known)

    def local_engine(self):
        if self.engine is None and not self.engine_failed and not feed.easy() and engine.find():
            try:
                self.engine = engine.Engine(movetime=250)
            except OSError:
                self.engine_failed = True
        return self.engine

    def load_standings(self):
        with self.change:
            tour_id = self.tour_id
        if not tour_id:
            return 3600
        rows = feed.standings(tour_id)
        with self.change:
            if self.tour_id == tour_id:
                self.standings = rows
            return 120 if self.ongoing() else 1800

    def run(self):
        jobs = {"events": self.load_events, "tour": self.load_tour, "standings": self.load_standings, "round": self.load_round}
        feed.state["cache_first"] = True  # first what was kept, so the screen fills at once
        try:
            self.load_events()
        except Exception:
            pass
        feed.state["cache_first"] = False
        with self.change:
            self.ready = True
            for job in jobs:
                self.due.setdefault(job, 0)
        self.wake()
        # The round you look at has a thread of its own, so it never waits for the rest.
        threading.Thread(target=self.serve, args=({"round": jobs.pop("round")},), daemon=True).start()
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
        self.wanted = me.load()[0]["chess"]["players"]
        self.loader = Loader(self.wake, self.wanted)
        self.words = list(words)
        self.level, self.tab, self.picked, self.scroll = "events", 0, 0, 0
        self.part_chosen = self.help = self.chosen = self.flip = False
        self.game_id, self.at, self.positions = None, None, {}
        self.shown, self.spots, self.selected, self.targets, self.hits, self.base = [], [], None, [], {}, None
        self.pictures = False  # whether the terminal shows the pieces as pictures; known once it runs

    def wake(self):
        try:
            os.write(self.write_end, b".")
        except OSError:
            pass

    def choose(self):
        """Opens the event named on the command line, once the events are known."""
        if self.chosen or not self.loader.ready:
            return
        self.chosen = True
        found = feed.find_event(self.loader.events, self.words) if self.words else None
        if found:
            self.open_event(found)

    def open_event(self, found):
        self.loader.open_tour(found["id"])
        self.level, self.tab, self.picked, self.scroll, self.part_chosen = "event", 0, 0, 0, False

    def game(self):
        load = self.loader
        return next((g for g in load.round["games"] if g["id"] == self.game_id), None) if load.round else None

    def replay(self, found):
        key = (found["id"], len(found["moves"]))
        if key not in self.positions:
            self.positions[key] = board.replay([m["san"] for m in found["moves"]], found["tags"].get("FEN") or board.START)
        return self.positions[key]

    def games(self):
        return views.order(self.loader.round, self.wanted) if self.loader.round else []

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
            top = self.header(canvas)
            self.body(canvas, top, canvas.h - 2, self.lines(canvas.w - 6, canvas.h))
            self.place_pieces(canvas, top)
            self.footer(canvas)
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

    def header(self, canvas):
        """Row 0: the headline with its badge. Row 1: the tabs of an event. Gives the first free row."""
        load = self.loader
        if self.level == "events":
            live = len((load.events or {}).get("live", []))
            ui.headline(canvas, 0, "Chess", "elite and major events, from Lichess", ui.badge(f"{live} LIVE", "live") if live else None)
            return 2
        tour, current = load.tour, load.round
        title = (tour["group"] or tour["name"]) if tour else "…"
        part = next((name for p, name in tour["parts"] if p == tour["id"]), "") if tour and len(tour["parts"]) > 1 else ""
        if self.level == "game":
            found = self.game()
            if found:
                state = found["status"]
                mark = ui.badge("LIVE", "live") if state == "*" else ui.badge(views.SHOWN[state], "done")
                ui.headline(canvas, 0, f"{found['white']['name']} v {found['black']['name']}",
                            f"Board {found['board']} · {current['name']} · {title}", mark)
            return 2
        mark = None
        if current:
            mark = ui.badge("LIVE", "live") if current["ongoing"] else ui.badge(current["name"].upper(), "soon")
        ui.headline(canvas, 0, title, part, mark)
        ui.tabs(canvas, 1, TABS, self.tab, self.spots)
        return 3

    def lines(self, room, height=None):
        load, moment = self.loader, time.time()
        if not load.ready:
            return [([], ("empty", "Loading…", ""))]
        if self.level == "events":
            return views.events(load.events, moment, room)
        if self.level == "event":
            if not load.tour:
                return [([], ("empty", "Loading the event…", ""))]
            if len(load.tour["parts"]) > 1 and not self.part_chosen:
                return views.parts(load.tour, room)
            if self.tab == 0:
                if not load.round:
                    return [([], ("empty", "Loading the round…", ""))]
                self.picked %= max(len(load.round["games"]), 1)
                return views.grid(load.round, self.wanted, moment, room)
            if self.tab == 1:
                return views.standings(load.standings, self.wanted, room)
            return views.rounds(load.tour, moment, room)
        found = self.game()
        if not found:
            return [([], ("empty", "This game is not in the round any more", "esc goes back to the boards"))]
        return views.game(found, self.replay(found), self.at, self.flip, self.wanted, moment, load.round["loaded"], room, height,
                          self.pictures)

    def listing(self):
        """Whether the screen is a list that enter moves through, rather than boards or one game."""
        if self.level == "events":
            return True
        return self.level == "event" and (not self.part_chosen and self.loader.tour and len(self.loader.tour["parts"]) > 1
                                          or self.tab == 2)

    def body(self, canvas, top, bottom, lines):
        """Lines from column 3; the pointer on the picked row or board; the scrollbar."""
        room = max(bottom - top, 1)
        if len(lines) == 1 and lines[0][1] and lines[0][1][0] == "empty":
            self.selected, self.targets = None, []
            ui.empty(canvas, top, bottom, lines[0][1][1], lines[0][1][2])
            return
        targets = [i for i, (_, target) in enumerate(lines) if target] if self.listing() else []
        self.selected, self.targets = None, [lines[i][1] for i in targets]
        if targets:
            self.picked = min(max(self.picked, 0), len(targets) - 1)
            at = targets[self.picked]
            self.selected = lines[at][1]
            self.scroll = min(self.scroll, at) if at < self.scroll + room else at - room + 1
        self.scroll = min(max(self.scroll, 0), max(len(lines) - room, 0))
        grid = self.level == "event" and self.tab == 0 and not self.listing()
        chosen = self.games()[self.picked % len(self.games())]["id"] if grid and self.games() else None
        block = []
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
                block.append((row, 3 + target[1].index(chosen) * target[2] - 2))  # in the gap before the board
            elif chosen and target == ("game", chosen):
                block.append((row, 1))
        if block:
            ui.pointer_block(canvas, block[0][1], block[0][0], len(block), views.CARD + 2)
        ui.scrollbar(canvas, top, room, len(lines), self.scroll)

    def place_pieces(self, canvas, top):
        """Writes the placeholders that show each piece's picture over its square of the large board."""
        found = self.game() if self.level == "game" and self.pictures and not self.scroll else None
        if not found or not views.uses_pixels(canvas.w - 6, canvas.h):
            return
        cells, _, _ = views.shown(found, self.replay(found), self.at)
        down, across = views.board_origin()
        for (f, r), piece in cells.items():
            x0 = 3 + across + graphics.WIDE * (7 - f if self.flip else f)
            y0 = top + down + graphics.TALL * (r if self.flip else 7 - r)
            for row in range(graphics.TALL):
                for col in range(graphics.WIDE):
                    if 0 <= y0 + row < canvas.h and 0 <= x0 + col < canvas.w:
                        bg = canvas.rows[y0 + row][x0 + col][2]
                        canvas.rows[y0 + row][x0 + col] = (graphics.cell(row, col), graphics.color(piece), bg, False)

    def footer(self, canvas):
        keys = {"events": (("↑↓", "move"), ("enter", "open"), ("o", "Lichess"), ("?", "help"), ("q", "close")),
                "event": (("↑↓", "move"), ("enter", "open"), ("1-3", "tabs"), ("[ ]", "rounds"), ("esc", "back"), ("?", "help")),
                "game": (("←→", "moves"), ("home end", "first, live"), ("f", "flip"), ("o", "Lichess"), ("esc", "back"),
                         ("?", "help"))}[self.level]
        since = feed.state["offline"]
        ui.footer(canvas, keys, f"offline, {max(int((time.time() - since) // 60), 1)} min old" if since else None)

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
        """Plays one banner over the screen. A key skips it and gives back False."""
        bg, fg = (PINK, INK) if moment["mine"] else (DARK, TEXT)
        line, y = moment["lines"][0], max(base.h // 2 - 1, 1)
        hold = 1.6 if moment["size"] == "small" else 2.4
        for share in (0.34, 0.67, 1.0):
            canvas = _copy(base)
            for row in (y - 1, y, y + 1):
                canvas.put(0, row, " " * int(base.w * share), bg=bg)
            if share == 1.0:
                canvas.put(max((base.w - width(line)) // 2, 0), y, line, fg, True, bg=bg)
            self.show(canvas)
            if select.select([stdin], [], [], 0.04 if share < 1 else hold)[0]:
                self.keys()
                return False
        return True

    # ---- Keys ----
    def keys(self):
        data = os.read(sys.stdin.fileno(), 4096)
        if not data:
            return ["q"]
        if data.endswith(b"\x1b") and select.select([sys.stdin], [], [], 0.03)[0]:
            data += os.read(sys.stdin.fileno(), 4096)
        return [{"esc": "back", "ctrl-c": "q", "tab": "right"}.get(k, k) if isinstance(k, str) else k for k in ui.parse_keys(data)]

    def hover(self, x, y):
        """The mouse moved: the pointer goes to the row or board under it."""
        if y in self.hits:
            self.picked = self.hits[y]
            return
        for x0, x1, row, target in self.spots:
            if row == y and x0 <= x < x1 and target[0] in ("columns", "game"):
                game_id = target[1][min((x - x0) // target[2], len(target[1]) - 1)] if target[0] == "columns" else target[1]
                ids = [g["id"] for g in self.games()]
                if game_id in ids:
                    self.picked = ids.index(game_id)
                return

    def set_tab(self, tab):
        """Rounds opens with the pointer on the round on screen; the others at the top."""
        self.tab, self.picked, self.scroll = tab, 0, 0
        tour = self.loader.tour
        if tab == 2 and tour:
            ids = [r["id"] for r in tour["rounds"]]
            self.picked = ids.index(self.loader.round_id) if self.loader.round_id in ids else 0

    def back(self):
        """False when there is nothing to go back to."""
        if self.level == "game":
            self.level = "event"
            self.loader.watch_game(None)
        elif self.level == "event":
            self.level, self.picked, self.scroll = "events", 0, 0
        else:
            return False
        return True

    def step(self, delta):
        found = self.game()
        if found:
            end = len(found["moves"])
            at = end if self.at is None else self.at
            at = max(0, min(at + delta, end))
            self.at = None if at == end else at

    def other_round(self, delta):
        tour, load = self.loader.tour, self.loader
        if not tour or not tour["rounds"]:
            return
        ids = [r["id"] for r in tour["rounds"]]
        at = ids.index(load.round_id) if load.round_id in ids else 0
        load.open_round(ids[max(0, min(at + delta, len(ids) - 1))])
        self.picked = 0

    def activate(self, target):
        kind, value = target[0], target[1]
        if kind == "tab":
            self.set_tab(value)
        elif kind == "event":
            self.open_event(value)
        elif kind == "part":
            self.loader.open_tour(value)
            self.part_chosen, self.picked = True, 0
        elif kind == "round":
            self.loader.open_round(value)
            self.tab, self.picked = 0, 0
        elif kind == "game":
            self.level, self.game_id, self.at, self.scroll = "game", value, None, 0
            self.loader.watch_game(value)

    def link(self):
        load = self.loader
        if self.level == "game" and self.game():
            found = self.game()
            return found["tags"].get("GameURL") or (load.round["url"] + "/" + found["id"] if load.round["url"] else "")
        if self.level == "event" and load.tour:
            return load.tour["url"]
        return self.selected[1]["url"] if self.selected and self.selected[0] == "event" else ""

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
                            target = ("game", target[1][min((x - x0) // target[2], len(target[1]) - 1)])
                        self.activate(target)
                        break
            return True
        if key == "q":
            return False
        if key == "back":
            return self.back()
        if key in ("up", "k"):
            self.move(-1)
        elif key in ("down", "j"):
            self.move(1)
        elif key in ("pageup", "pagedown", " "):
            self.move(-10 if key == "pageup" else 10)
        elif key in ("left", "h", "right", "l"):
            delta = -1 if key in ("left", "h") else 1
            if self.level == "game":
                self.step(delta)
            elif self.level == "event" and self.part_chosen or self.level == "event" and self.loader.tour \
                    and len(self.loader.tour["parts"]) <= 1:
                self.set_tab((self.tab + delta) % len(TABS))
        elif key in ("home", "g") and self.level == "game":
            self.at = 0
        elif key in ("end", "G") and self.level == "game":
            self.at = None
        elif key and key in "123" and self.level == "event":
            self.set_tab(int(key) - 1)
        elif key in ("[", "]") and self.level in ("event", "game"):
            self.other_round(-1 if key == "[" else 1)
            self.level = "event"
        elif key == "f":
            self.flip = not self.flip
        elif key == "o":
            _open(self.link())
        elif key == "r":
            self.loader.ask()
        elif key == "?":
            self.help = True
        elif key == "enter":
            if self.level == "event" and self.tab == 0 and not self.listing() and self.games():
                self.activate(("game", self.games()[self.picked % len(self.games())]["id"]))
            elif self.targets:  # where picked is now: ↓ and enter can arrive together, before a new drawing
                self.activate(self.targets[min(max(self.picked, 0), len(self.targets) - 1)])
        return True

    def move(self, step, wheel=False):
        if self.level == "game":
            self.step(1 if step > 0 else -1)
        elif self.listing():
            self.picked += step if not wheel else (1 if step > 0 else -1)
        elif self.level == "event" and self.tab == 0:
            self.picked = (self.picked + (1 if step > 0 else -1)) % max(len(self.games()), 1)
        else:
            self.scroll += step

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
            try:
                if graphics.supported():
                    sys.stdout.write(graphics.send_all(bool(os.environ.get("TMUX"))))
                    self.pictures = True
            except OSError:
                pass  # no pictures: the pieces are drawn in half blocks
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
                    continue  # draw the screen again over the banner
                # Clocks tick every second while a round is live and on screen.
                ticking = self.level != "events" and self.loader.round and self.loader.round["ongoing"]
                ready = self.wait(stdin, 1 if ticking else 30 - time.time() % 30)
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
                if self.pictures:
                    sys.stdout.write(graphics.forget(bool(os.environ.get("TMUX"))))
                sys.stdout.write("\033[0m\033[?1000l\033[?1003l\033[?1006l\033[?25h\033[?1049l")
                sys.stdout.flush()
                termios.tcsetattr(stdin, termios.TCSADRAIN, saved)
            except OSError:  # the terminal is already gone, as when its window closes
                os._exit(0)
