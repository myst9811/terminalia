"""Player names: whether a name in the profile means a player, and a short form for small spaces.

Lichess writes names as FIDE does, "Carlsen, Magnus", or as given, "Praggnanandhaa R".
"""
import re
import unicodedata


def norm(text):
    text = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z0-9 ]+", " ", text).split())


def matches(want, name):
    """All words, in any order, or one word of four letters or more that starts a part of the name."""
    wanted, parts = norm(want).split(), norm(name).split()
    if not wanted:
        return False
    if set(wanted) <= set(parts):
        return True
    return len(wanted) == 1 and len(wanted[0]) >= 4 and any(part.startswith(wanted[0]) for part in parts)


def followed(name, wanted):
    return any(matches(want, name) for want in wanted)


def short(name):
    """The family name, as boards and banners show it."""
    name = str(name).strip()
    if "," in name:
        return name.split(",")[0].strip()
    return name.split()[0] if name.split() else name
