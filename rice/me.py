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
    "football": {"clubs": [], "leagues": [], "colors": {}},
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
