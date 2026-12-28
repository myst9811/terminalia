# Profile and greetings Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Greet you with a short line above the first prompt after you have been away from every terminal for a while, chosen from your profile in `~/.config/rice/me.toml`.

**Architecture:** A shared profile reader (`rice/me.py`) and a pure line chooser (`rice/greet.py`), both standard-library Python. `bin/greet` ties them to state files. `zsh/greet.zsh` decides with builtins only whether a greeting is due, and only then starts `bin/greet` in the background with `zle -F`, the pattern `zsh/prompt.zsh` uses for git.

**Tech Stack:** Python 3.11+ (`/opt/homebrew/bin/python3`, `tomllib`, `unittest`), zsh (`zsh/datetime`, `zsh/system`, `zsh/sched`, `zle -F`).

Spec: `docs/superpowers/specs/2026-12-28-greetings-design.md`. One refinement over the spec: `choose` returns `(lines, key)`, where `key` is what goes into the no-repeat list (the template, or the quote).

Run every Python test command from the repository root (`~/dotfiles`) as written, so no `__pycache__` lands in the repo:

```bash
PYTHONPYCACHEPREFIX=~/.cache/rice/python /opt/homebrew/bin/python3 -m unittest discover -s tests -v
```

## Files

| File | Responsibility |
|---|---|
| `rice/__init__.py` | Makes `rice` a package (empty) |
| `rice/me.py` | Reads the profile, fills defaults, never raises |
| `rice/greet.py` | Built-in lines, filling placeholders, `choose` |
| `bin/greet` | Command line: state files, colors, `--check` |
| `zsh/greet.zsh` | Break detection and showing the line |
| `zsh/rice.zsh` | Modify: source `greet.zsh` after `prompt.zsh` |
| `me.example.toml` | Example profile |
| `tests/test_me.py`, `tests/test_greet.py` | Unit tests |
| `README.md` | Modify: a Greetings section, contents link, one row in "Change it or turn it off" |

---

### Task 1: Profile reader

**Files:**
- Create: `rice/__init__.py`, `rice/me.py`
- Test: `tests/test_me.py`

- [ ] **Step 1: Write the failing tests**

`tests/test_me.py`:

```python
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from rice import me


def write(text):
    handle = tempfile.NamedTemporaryFile("w", suffix=".toml", delete=False)
    handle.write(text)
    handle.close()
    return handle.name


class LoadTest(unittest.TestCase):
    def test_missing_file_gives_defaults_and_says_so(self):
        profile, problems = me.load("/nonexistent/me.toml")
        self.assertEqual(profile["name"], "")
        self.assertEqual(profile["greet"]["break_minutes"], 30)
        self.assertEqual(profile["greet"]["mix"], {"warm": 70, "cheeky": 20, "quote": 10})
        self.assertEqual(len(problems), 1)
        self.assertIn("does not exist", problems[0])

    def test_broken_toml_gives_defaults(self):
        profile, problems = me.load(write('name = "Shannen\n'))
        self.assertEqual(profile["name"], "")
        self.assertIn("cannot be read", problems[0])

    def test_values_are_read_and_missing_keys_filled(self):
        profile, problems = me.load(write('name = " Shannen "\n[greet]\nquotes = ["Més que un club."]\n'))
        self.assertEqual(problems, [])
        self.assertEqual(profile["name"], "Shannen")
        self.assertEqual(profile["greet"]["quotes"], ["Més que un club."])
        self.assertEqual(profile["greet"]["break_minutes"], 30)
        self.assertEqual(profile["football"]["clubs"], [])

    def test_wrong_types_fall_back_and_are_reported(self):
        profile, problems = me.load(write('name = 3\n[greet]\nbreak_minutes = "soon"\nquotes = "one"\n'))
        self.assertEqual(profile["name"], "")
        self.assertEqual(profile["greet"]["break_minutes"], 30)
        self.assertEqual(profile["greet"]["quotes"], [])
        self.assertEqual(len(problems), 3)

    def test_unknown_keys_are_kept(self):
        profile, problems = me.load(write('[weather]\ncity = "Pune"\n'))
        self.assertEqual(problems, [])
        self.assertEqual(profile["weather"], {"city": "Pune"})


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the tests to see them fail**

Run: `PYTHONPYCACHEPREFIX=~/.cache/rice/python /opt/homebrew/bin/python3 -m unittest discover -s tests -v`
Expected: ERROR, `ImportError: cannot import name 'me' from 'rice'` (or `No module named 'rice'`).

- [ ] **Step 3: Write the implementation**

`rice/__init__.py`: an empty file.

`rice/me.py`:

```python
"""Your profile: ~/.config/rice/me.toml, read with a default for everything.

Nothing here prints. load() never raises: a missing or broken file gives the
defaults, and the problems come back as text for "greet --check" to show.
Keys this file does not know are kept, so later parts can add sections.
"""
import copy
import os
import tomllib

PATH = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "rice", "me.toml")

DEFAULTS = {
    "name": "",
    "birthday": "",
    "greet": {
        "break_minutes": 30,
        "mix": {"warm": 70, "cheeky": 20, "quote": 10},
        "quotes": [],
        "warm": [],
        "cheeky": [],
    },
    "football": {"clubs": [], "leagues": []},
    "chess": {"players": []},
}


def load(path=None):
    """Returns (profile, problems)."""
    path = path or PATH
    try:
        with open(path, "rb") as handle:
            given = tomllib.load(handle)
    except FileNotFoundError:
        return copy.deepcopy(DEFAULTS), [f"{path} does not exist, so the defaults are used"]
    except (OSError, tomllib.TOMLDecodeError) as error:
        return copy.deepcopy(DEFAULTS), [f"{path} cannot be read: {error}"]
    problems = []
    return _merge(DEFAULTS, given, problems, ""), problems


def _merge(defaults, given, problems, where):
    out = {}
    for key, default in defaults.items():
        if key not in given:
            out[key] = copy.deepcopy(default)
            continue
        value, name = given[key], where + key
        if isinstance(default, dict):
            ok = isinstance(value, dict)
            out[key] = _merge(default, value, problems, name + ".") if ok else copy.deepcopy(default)
            kind = "a table"
        elif isinstance(default, list):
            ok = isinstance(value, list) and all(isinstance(item, str) for item in value)
            out[key] = list(value) if ok else list(default)
            kind = "a list of text"
        elif isinstance(default, int):
            ok = isinstance(value, int) and not isinstance(value, bool) and value >= 0
            out[key] = value if ok else default
            kind = "a whole number, 0 or more"
        else:
            ok = isinstance(value, str)
            out[key] = value.strip() if ok else default
            kind = "text"
        if not ok:
            problems.append(f"{name} should be {kind}")
    for key, value in given.items():
        if key not in defaults:
            out[key] = value
    return out
```

- [ ] **Step 4: Run the tests to see them pass**

Run: `PYTHONPYCACHEPREFIX=~/.cache/rice/python /opt/homebrew/bin/python3 -m unittest discover -s tests -v`
Expected: 5 tests, `OK`.

- [ ] **Step 5: Commit**

```bash
git add rice/__init__.py rice/me.py tests/test_me.py
git commit -m "Read a personal profile with defaults for everything"
```

---

### Task 2: Filling a line

**Files:**
- Create: `rice/greet.py`
- Test: `tests/test_greet.py`

- [ ] **Step 1: Write the failing tests**

`tests/test_greet.py`:

```python
import datetime
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from rice import greet

AT = datetime.datetime(2026, 12, 28, 14, 30)  # a Monday afternoon


class FillTest(unittest.TestCase):
    def test_part_of_day(self):
        self.assertEqual([greet.part_of_day(h) for h in (4, 5, 11, 12, 16, 17, 21, 22)],
                         ["night", "morning", "morning", "afternoon", "afternoon", "evening", "evening", "night"])

    def test_hello_has_no_good_night(self):
        self.assertEqual(greet.hello(9), "Good morning")
        self.assertEqual(greet.hello(23), "Hello")

    def test_away_text(self):
        self.assertEqual(greet.away_text(30), "1 minute")
        self.assertEqual(greet.away_text(40 * 60), "40 minutes")
        self.assertEqual(greet.away_text(3600), "1 hour")
        self.assertEqual(greet.away_text(5 * 3600 + 59 * 60), "5 hours")
        self.assertEqual(greet.away_text(3 * 86400), "3 days")

    def test_clock(self):
        self.assertEqual(greet.clock(datetime.datetime(2026, 1, 1, 2, 5)), "2 a.m.")
        self.assertEqual(greet.clock(datetime.datetime(2026, 1, 1, 0, 5)), "12 a.m.")
        self.assertEqual(greet.clock(datetime.datetime(2026, 1, 1, 13, 0)), "1 p.m.")

    def test_fill_with_name(self):
        self.assertEqual(greet.fill("{hello}, {name}. Happy {weekday}.", "Shannen", AT, 0),
                         "Good afternoon, Shannen. Happy Monday.")

    def test_fill_without_name_drops_it_cleanly(self):
        self.assertEqual(greet.fill("Oh, it's you again, {name}.", "", AT, 0), "Oh, it's you again.")

    def test_fill_survives_stray_braces(self):
        self.assertEqual(greet.fill("a {thing} and {", "Shannen", AT, 0), "a {thing} and {")
        self.assertEqual(greet.fill("a {thing}", "Shannen", AT, 0), "a {thing}")


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the tests to see them fail**

Run: `PYTHONPYCACHEPREFIX=~/.cache/rice/python /opt/homebrew/bin/python3 -m unittest discover -s tests -v`
Expected: ERROR, `cannot import name 'greet' from 'rice'`.

- [ ] **Step 3: Write the implementation**

`rice/greet.py`:

```python
"""Which hello to show when you come back to the terminal.

Nothing here reads files or the clock: choose() gets the profile, the time and a
random generator, so every case can be tested exactly. bin/greet does the rest.
Placeholders in lines: {name} {hello} {part_of_day} {weekday} {away} {clock}.
"""
import re

FIRST = [  # the first hello of the day
    "{hello}, {name}.",
    "{hello}, {name}. Fresh start today.",
    "{hello}, {name}. What are we making today?",
]
WELCOME = [  # away for more than three hours
    "Welcome back, {name}. You were away {away}.",
    "Back after {away}, {name}. Missed you.",
    "There you are, {name}. It has been {away}.",
]
WARM = [  # none of these may also be in FIRST: tests tell them apart by text
    "Hi, {name}. Good to see you.",
    "Hello again, {name}.",
    "Nice to see you, {name}.",
    "Happy {weekday}, {name}.",
    "Ready when you are, {name}.",
    "Let's make something good, {name}.",
]
CHEEKY = [
    "Back already, {name}? That was quick.",
    "Oh, it's you again, {name}.",
    "Couldn't stay away, could you, {name}?",
    "The terminal missed you. Mostly.",
    "Another {weekday} {part_of_day}, another tab, {name}.",
]
NIGHT = [  # cheeky, between midnight and five
    "{clock} again, {name}? Bold.",
    "Still up, {name}? The bugs will wait.",
    "Night owl mode, {name}.",
    "The rest of the world is asleep, {name}.",
]
QUOTE_HELLO = ["Hi, {name}.", "{hello}, {name}.", "Hello, {name}."]

WELCOME_AFTER = 3 * 3600
NIGHT_UNTIL = 5  # hour
NIGHT_CHEEKY = 4  # cheeky is this many times more likely at night
REMEMBER = 10  # lines that are not repeated


def part_of_day(hour):
    if 5 <= hour < 12:
        return "morning"
    if 12 <= hour < 17:
        return "afternoon"
    if 17 <= hour < 22:
        return "evening"
    return "night"


def hello(hour):
    part = part_of_day(hour)
    return "Hello" if part == "night" else "Good " + part


def away_text(seconds):
    def count(n, word):
        return f"{n} {word}" + ("" if n == 1 else "s")
    if seconds < 3600:
        return count(max(1, seconds // 60), "minute")
    if seconds < 86400:
        return count(seconds // 3600, "hour")
    return count(seconds // 86400, "day")


def clock(now):
    return f"{now.hour % 12 or 12} {'a.m.' if now.hour < 12 else 'p.m.'}"


class _Keep(dict):
    def __missing__(self, key):  # an unknown {word} stays as it is
        return "{" + key + "}"


def fill(template, name, now, away_seconds):
    if not name:
        template = re.sub(r",? \{name\}", "", template)
    values = _Keep(name=name, hello=hello(now.hour), part_of_day=part_of_day(now.hour),
                   weekday=now.strftime("%A"), away=away_text(away_seconds), clock=clock(now))
    try:
        return template.format_map(values)
    except (ValueError, IndexError):  # a stray brace in your own line
        return template
```

- [ ] **Step 4: Run the tests to see them pass**

Run: `PYTHONPYCACHEPREFIX=~/.cache/rice/python /opt/homebrew/bin/python3 -m unittest discover -s tests -v`
Expected: 12 tests, `OK`.

- [ ] **Step 5: Commit**

```bash
git add rice/greet.py tests/test_greet.py
git commit -m "Fill greeting lines with name, time of day and time away"
```

---

### Task 3: Choosing a line

**Files:**
- Modify: `rice/greet.py` (append `choose` and `_fresh`)
- Modify: `tests/test_greet.py` (append `ChooseTest` above the `if __name__` line)

- [ ] **Step 1: Write the failing tests**

Add to `tests/test_greet.py`, after `FillTest`, and add `import random` to its imports:

```python
def profile(name="Shannen", quotes=(), mix=None, warm=(), cheeky=()):
    return {"name": name, "greet": {"break_minutes": 30, "quotes": list(quotes), "warm": list(warm),
                                    "cheeky": list(cheeky), "mix": mix or {"warm": 70, "cheeky": 20, "quote": 10}}}


def kinds(p, now, draws=2000, away=3600):
    rng, found = random.Random(7), {"warm": 0, "cheeky": 0, "quote": 0}
    cheeky = set(greet.CHEEKY + greet.NIGHT + p["greet"]["cheeky"])
    for _ in range(draws):
        lines, key = greet.choose(p, now, away, False, [], rng)
        found["quote" if len(lines) == 2 else "cheeky" if key in cheeky else "warm"] += 1
    return {k: v / draws for k, v in found.items()}


class ChooseTest(unittest.TestCase):
    def test_first_of_the_day_is_a_warm_hello(self):
        lines, key = greet.choose(profile(), AT, 5 * 3600, True, [], random.Random(1))
        self.assertIn(key, greet.FIRST)
        self.assertTrue(lines[0].startswith("Good afternoon, Shannen."))

    def test_first_of_the_day_before_five_counts_as_night(self):
        late = datetime.datetime(2026, 12, 28, 2, 0)
        _, key = greet.choose(profile(), late, 2 * 3600, True, [], random.Random(1))
        self.assertNotIn(key, greet.FIRST)

    def test_long_break_is_welcome_back(self):
        lines, key = greet.choose(profile(), AT, 4 * 3600, False, [], random.Random(1))
        self.assertIn(key, greet.WELCOME)
        self.assertIn("4 hours", lines[0])

    def test_mix_is_followed(self):
        share = kinds(profile(quotes=["Q"]), AT)
        self.assertAlmostEqual(share["warm"], 0.7, delta=0.05)
        self.assertAlmostEqual(share["cheeky"], 0.2, delta=0.05)
        self.assertAlmostEqual(share["quote"], 0.1, delta=0.05)

    def test_night_favours_cheeky_night_lines(self):
        share = kinds(profile(), datetime.datetime(2026, 12, 28, 2, 0))
        self.assertGreater(share["cheeky"], 0.45)  # 80 against 70

    def test_no_quotes_means_never_a_quote(self):
        self.assertEqual(kinds(profile(quotes=[]), AT)["quote"], 0)

    def test_quote_comes_under_a_short_hello(self):
        lines, key = greet.choose(profile(quotes=["Més que un club."], mix={"quote": 1}), AT, 3600, False, [],
                                  random.Random(1))
        self.assertEqual(len(lines), 2)
        self.assertEqual(lines[1], "Més que un club.")
        self.assertEqual(key, "Més que un club.")

    def test_all_weights_zero_falls_back_to_warm(self):
        _, key = greet.choose(profile(mix={"warm": 0, "cheeky": 0, "quote": 0}), AT, 3600, False, [],
                              random.Random(1))
        self.assertIn(key, greet.WARM)

    def test_own_lines_are_used(self):
        p = profile(warm=["Hola, {name}!"], mix={"warm": 1})
        keys = {greet.choose(p, AT, 3600, False, [], random.Random(seed))[1] for seed in range(200)}
        self.assertIn("Hola, {name}!", keys)

    def test_recent_lines_are_not_repeated(self):
        p = profile(mix={"warm": 1})
        recent = greet.WARM[:-1]
        for seed in range(20):
            self.assertEqual(greet.choose(p, AT, 3600, False, recent, random.Random(seed))[1], greet.WARM[-1])

    def test_everything_recent_still_gives_a_line(self):
        lines, _ = greet.choose(profile(mix={"warm": 1}), AT, 3600, False, list(greet.WARM), random.Random(1))
        self.assertEqual(len(lines), 1)

    def test_event_lines_win(self):
        lines, key = greet.choose(profile(), AT, 3600, True, [], random.Random(1), events=["Chelsea in 2 hours."])
        self.assertEqual((lines, key), (["Chelsea in 2 hours."], "Chelsea in 2 hours."))
```

- [ ] **Step 2: Run the tests to see them fail**

Run: `PYTHONPYCACHEPREFIX=~/.cache/rice/python /opt/homebrew/bin/python3 -m unittest discover -s tests -v`
Expected: the 12 new tests ERROR with `AttributeError: module 'rice.greet' has no attribute 'choose'`.

- [ ] **Step 3: Write the implementation**

Append to `rice/greet.py`:

```python
def choose(profile, now, away_seconds, first_today, recent, rng, events=()):
    """Returns (lines, key): one or two lines to show, and what to remember so it is not repeated."""
    if events:
        return [events[0]], events[0]
    name, own = profile["name"], profile["greet"]
    night = now.hour < NIGHT_UNTIL
    if first_today and not night:
        pool = FIRST
    elif away_seconds > WELCOME_AFTER:
        pool = WELCOME
    else:
        mix = own["mix"]
        weights = {"warm": mix.get("warm", 0), "cheeky": mix.get("cheeky", 0),
                   "quote": mix.get("quote", 0) if own["quotes"] else 0}
        if night:
            weights["cheeky"] *= NIGHT_CHEEKY
        kinds = [kind for kind, weight in weights.items() if weight > 0] or ["warm"]
        kind = rng.choices(kinds, weights=[weights[k] or 1 for k in kinds])[0]
        if kind == "quote":
            quote = _fresh(own["quotes"], recent, rng)
            return [fill(rng.choice(QUOTE_HELLO), name, now, away_seconds), quote], quote
        pool = WARM + own["warm"] if kind == "warm" else (NIGHT if night else CHEEKY) + own["cheeky"]
    template = _fresh(pool, recent, rng)
    return [fill(template, name, now, away_seconds)], template


def _fresh(pool, recent, rng):
    return rng.choice([line for line in pool if line not in recent] or pool)
```

- [ ] **Step 4: Run the tests to see them pass**

Run: `PYTHONPYCACHEPREFIX=~/.cache/rice/python /opt/homebrew/bin/python3 -m unittest discover -s tests -v`
Expected: 24 tests, `OK`.

- [ ] **Step 5: Commit**

```bash
git add rice/greet.py tests/test_greet.py
git commit -m "Choose a greeting: warm, cheeky at night, quotes, no repeats"
```

---

### Task 4: The `greet` command

**Files:**
- Create: `bin/greet` (executable)

- [ ] **Step 1: Write the command**

`bin/greet`:

```python
#!/opt/homebrew/bin/python3
"""A short hello when you come back to the terminal.

  greet                     a line now, to try it
  greet --check             says whether ~/.config/rice/me.toml is all right

Used by zsh/greet.zsh:
  greet --away SECONDS [--first-today]
"""
import datetime
import json
import os
import random
import sys

sys.pycache_prefix = os.path.expanduser("~/.cache/rice/python")  # keeps compiled files out of the repo
sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), ".."))
from rice import greet, me  # noqa: E402

STATE = os.path.join(os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state"), "rice")
RECENT = os.path.join(STATE, "greet.json")  # the last lines shown, newest first
BREAK = os.path.join(STATE, "greet-break")  # break_minutes in seconds, for zsh to read cheaply
GRAY, PINK, END = "\033[90m", "\033[35m", "\033[0m"


def paint(line, name):
    if os.environ.get("NO_COLOR"):
        return line
    return GRAY + (line.replace(name, PINK + name + GRAY) if name else line) + END


def write(path, text):
    os.makedirs(STATE, exist_ok=True)
    with open(path + ".new", "w") as handle:
        handle.write(text)
    os.replace(path + ".new", path)


def read_recent():
    try:
        with open(RECENT) as handle:
            lines = json.load(handle)
        return [line for line in lines if isinstance(line, str)] if isinstance(lines, list) else []
    except (OSError, ValueError):
        return []


def main(args):
    if args[:1] in (["-h"], ["--help"], ["help"]):
        print(__doc__.strip())
        return 0
    profile, problems = me.load()
    write(BREAK, str(profile["greet"]["break_minutes"] * 60))
    if args == ["--check"]:
        for problem in problems:
            print("greet: " + problem)
        if not problems:
            print(f"greet: {me.PATH} is all right")
        return 1 if problems else 0
    away, first_today = 0, "--first-today" in args
    rest = [arg for arg in args if arg != "--first-today"]
    if rest[:1] == ["--away"] and len(rest) == 2 and rest[1].isdigit():
        away = int(rest[1])
    elif rest:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    recent = read_recent()
    lines, key = greet.choose(profile, datetime.datetime.now(), away, first_today, recent, random.Random())
    print("\n".join(paint(line, profile["name"]) for line in lines))
    write(RECENT, json.dumps(([key] + [line for line in recent if line != key])[:greet.REMEMBER]))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (KeyboardInterrupt, BrokenPipeError):
        os._exit(0)
```

Then: `chmod +x bin/greet`

- [ ] **Step 2: Try it**

Run each and compare:

```bash
bin/greet                         # one gray line, e.g. "Hello again."
bin/greet --away 14400            # "Welcome back. You were away 4 hours." (or another welcome line)
bin/greet --check; echo $?        # "greet: ... does not exist, so the defaults are used", then 1
bin/greet --nonsense; echo $?     # the usage text, then 2
cat ~/.local/state/rice/greet-break   # 1800
cat ~/.local/state/rice/greet.json    # a JSON list with the last templates
```

- [ ] **Step 3: Commit**

```bash
git add bin/greet
git commit -m "Add the greet command"
```

---

### Task 5: Greeting in the shell

**Files:**
- Create: `zsh/greet.zsh`
- Modify: `zsh/rice.zsh` (after the line `source ${${(%):-%x}:A:h}/prompt.zsh`)

- [ ] **Step 1: Write `zsh/greet.zsh`**

```zsh
# A short hello above the prompt when you come back after a break; bin/greet picks it.
# Every prompt writes the time to ~/.local/state/rice/seen, which all terminals share.
# A new shell compares it with now, using builtins only, and starts Python only when
# you were away long enough. RICE_GREET=0 in ~/.zshrc turns it off.
zmodload zsh/datetime zsh/system zsh/sched
autoload -Uz add-zsh-hook
typeset -g _greet_dir=${XDG_STATE_HOME:-$HOME/.local/state}/rice
typeset -g _greet_bin=${${(%):-%x}:A:h:h}/bin/greet
typeset -g _greet_fd= _greet_checked=0
typeset -gi _greet_pid=0
[[ -d $_greet_dir ]] || mkdir -p $_greet_dir

_greet_stop() {
  [[ -n $_greet_fd ]] || return 0
  zle -F $_greet_fd 2>/dev/null
  exec {_greet_fd}<&-
  _greet_fd=
  (( _greet_pid )) && kill $_greet_pid 2>/dev/null
  _greet_pid=0
}

# bin/greet has answered: print its lines above the prompt, which zle then draws again.
_greet_done() {
  local line text=
  while IFS= read -r -u $1 line; do text+=$line$'\n'; done
  _greet_stop
  [[ -n $text ]] || return 0
  zle -I
  print -rn -- $text
}

_greet_start() {
  local -i now=$EPOCHSECONDS last=0 pause=1800
  local value today then
  if [[ -r $_greet_dir/seen ]]; then value=$(<$_greet_dir/seen); [[ $value == <-> ]] && last=$value; fi
  if [[ -r $_greet_dir/greet-break ]]; then value=$(<$_greet_dir/greet-break); [[ $value == <-> ]] && pause=$value; fi
  (( now - last >= pause )) || return 0
  [[ -n $TMUX && $(tmux display-message -p '#S' 2>/dev/null) == dash ]] && return 0
  local -a args
  if (( last == 0 )); then
    args=(--away 0 --first-today)     # never seen before
  else
    args=(--away $(( now - last )))
    strftime -s today %F $now
    strftime -s then %F $last
    [[ $today != $then ]] && args+=(--first-today)
  fi
  exec {_greet_fd}< <(exec $_greet_bin $args 2>/dev/null)
  _greet_pid=${sysparams[procsubstpid]:-0}
  zle -F $_greet_fd _greet_done
  sched +1 _greet_stop   # no greeting rather than a late one
}

_greet_precmd() {
  if (( ! _greet_checked )); then
    _greet_checked=1
    [[ $RICE_GREET == 0 || -n $NVIM || -n $SSH_CONNECTION || ! -t 1 ]] || _greet_start
  fi
  print -r -- $EPOCHSECONDS >| $_greet_dir/seen 2>/dev/null
}
add-zsh-hook precmd _greet_precmd
```

- [ ] **Step 2: Source it from `zsh/rice.zsh`**

Change:

```zsh
# ---- Prompt ----
source ${${(%):-%x}:A:h}/prompt.zsh
```

to:

```zsh
# ---- Prompt ----
source ${${(%):-%x}:A:h}/prompt.zsh
source ${${(%):-%x}:A:h}/greet.zsh
```

- [ ] **Step 3: Check that it loads without errors**

Run: `zsh -n zsh/greet.zsh && echo syntax-ok`
Expected: `syntax-ok`

- [ ] **Step 4: Try it by hand in Ghostty**

1. `print $(( EPOCHSECONDS - 7200 )) > ~/.local/state/rice/seen`, then open a new Ghostty window. Expected: a "welcome back"-style or warm line above the prompt, appearing a moment after the prompt.
2. Open another window right away. Expected: no greeting.
3. Set `seen` back 2 hours again, open a window and start typing at once. Expected: the line appears above, and what you typed stays on the prompt line.
4. In Neovim, `:terminal`. Expected: no greeting (`$NVIM` is set).
5. `RICE_GREET=0 zsh` after setting `seen` back. Expected: no greeting.

- [ ] **Step 5: Check startup time is unchanged**

In Ghostty, with a `seen` from just now, compare with the time before this task (`git stash` to measure the old one):

```bash
for i in 1 2 3 4 5; do /usr/bin/time -p zsh -i -c exit 2>&1 | grep real; done
```

Expected: within 5 ms of before.

- [ ] **Step 6: Commit**

```bash
git add zsh/greet.zsh zsh/rice.zsh
git commit -m "Greet above the prompt after a break, without slowing the shell"
```

---

### Task 6: Example profile, your profile and README

**Files:**
- Create: `me.example.toml`
- Create (outside the repo): `~/.config/rice/me.toml`
- Modify: `README.md`

- [ ] **Step 1: Write `me.example.toml`**

```toml
# Your profile. Copy it to ~/.config/rice/me.toml, which stays out of the repository.
# Everything is optional. "greet --check" says whether the file is all right.

name = "Shannen"
birthday = "MM-DD"            # for later

[greet]
break_minutes = 30            # away this long from every terminal, and you are greeted again
mix = { warm = 70, cheeky = 20, quote = 10 }   # how often each kind comes
quotes = [
  "Més que un club.",
  "Play the board, not the player.",
]
# Your own lines, added to the built-in ones. You can use
# {name} {hello} {part_of_day} {weekday} {away} {clock}.
warm = []
cheeky = []

[football]                    # for the football scores, coming later
clubs = ["Barcelona", "Chelsea", "Manchester City"]
leagues = ["La Liga", "Premier League", "Champions League"]

[chess]                       # for the chess broadcasts, coming later
players = []
```

- [ ] **Step 2: Make your own profile**

```bash
mkdir -p ~/.config/rice && cp me.example.toml ~/.config/rice/me.toml
sed -i '' 's/^birthday = "MM-DD".*$/# birthday = "MM-DD"/' ~/.config/rice/me.toml
bin/greet --check
```

Expected: `greet: /Users/shannensaikia/.config/rice/me.toml is all right`

- [ ] **Step 3: Update `README.md`**

In the **Contents** line, after `[Projects and dashboard](#projects-and-dashboard) ·`, add `[Greetings](#greetings) ·`.

Insert this section before `## Logo`:

```markdown
## Greetings

When you come back after 30 minutes away from every terminal, a short line greets you above
the prompt: mostly warm, gently cheeky late at night, and now and then one of your own quotes.

| | |
|---|---|
| First terminal of the day | "Good morning, Shannen." |
| Away more than 3 hours | "Welcome back, Shannen. You were away 4 hours." |
| Between midnight and 5 | "2 a.m. again, Shannen? Bold." |

The prompt never waits for it: a new shell only compares two times, and the line is chosen in
the background. Nothing is shown in Neovim's terminal, over SSH or in the dashboard.

Your name, how long a break is, how often each kind comes, your quotes and your own lines are
in `~/.config/rice/me.toml`; copy `me.example.toml` to start. `greet` shows a line now, and
`greet --check` says whether the file is all right.
```

In **Change it or turn it off**, add after the `Clear animations` row:

```markdown
| Greetings | Put `RICE_GREET=0` in `~/.zshrc`, or change `~/.config/rice/me.toml` |
```

In **Files**, change the `bin/` row's list to include `greet`, and add a row:

```markdown
| `rice/` | Your profile and the greetings (Python, nothing to install) |
```

- [ ] **Step 4: Run all tests once more**

Run: `PYTHONPYCACHEPREFIX=~/.cache/rice/python /opt/homebrew/bin/python3 -m unittest discover -s tests -v`
Expected: 24 tests, `OK`.

- [ ] **Step 5: Commit**

```bash
git add me.example.toml README.md
git commit -m "Document greetings and add an example profile"
```
