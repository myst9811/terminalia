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
