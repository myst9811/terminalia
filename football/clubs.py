"""Club names, nicknames, colors and league codes. Nothing here loads anything."""
import difflib
import re
import unicodedata

KNOWN = {"barcelona": "83", "chelsea": "363", "manchester city": "382"}  # ESPN's ids
NICKNAMES = {"barca": "barcelona", "fcb": "barcelona", "blaugrana": "barcelona", "blues": "chelsea", "cfc": "chelsea",
             "city": "manchester city", "man city": "manchester city", "mcfc": "manchester city"}
MENTIONED = {"barca", "blaugrana", "man city"}  # nicknames safe to look for in headlines
COLORS = {"83": ("a50044", "004d98"), "363": ("034694", "ffffff"), "382": ("6cabdd", "1c2c5b")}
DEFAULT_COLORS = ("ff6fb5", "6ea8ff")
BIG = {"83": "BARÇA", "363": "CHELSEA", "382": "CITY"}  # the name in big letters for a goal
LEAGUES = {"la liga": "esp.1", "laliga": "esp.1", "premier league": "eng.1", "champions league": "uefa.champions",
           "europa league": "uefa.europa", "serie a": "ita.1", "bundesliga": "ger.1", "ligue 1": "fra.1",
           "copa del rey": "esp.copa_del_rey", "fa cup": "eng.fa", "carabao cup": "eng.league_cup",
           "league cup": "eng.league_cup", "mls": "usa.1", "isl": "ind.1", "indian super league": "ind.1"}
NAMES = {"esp.1": "La Liga", "eng.1": "Premier League", "uefa.champions": "Champions League",
         "uefa.europa": "Europa League", "ita.1": "Serie A", "ger.1": "Bundesliga", "fra.1": "Ligue 1",
         "esp.copa_del_rey": "Copa del Rey", "eng.fa": "FA Cup", "eng.league_cup": "Carabao Cup", "usa.1": "MLS",
         "ind.1": "ISL", "esp.super_cup": "Supercopa", "club.friendly": "Friendly"}


def norm(text):
    """Lower case, no accents or punctuation, without FC and the like."""
    text = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode().lower()
    text = re.sub(r"[^a-z0-9 ]+", " ", text)
    text = re.sub(r"\b(fc|cf|afc)\b", " ", text)
    return " ".join(text.split())


def canonical(name):
    key = norm(name)
    return NICKNAMES.get(key, key)


def known(name):
    return KNOWN.get(canonical(name))


def resolve(name, teams):
    """The id of the team the name means, from [(id, name)], or None when none or several fit."""
    want = canonical(name)
    for club, team in teams:
        if norm(team) == want:
            return club
    hits = {club for club, team in teams if want and f" {want} " in f" {norm(team)} "}
    return hits.pop() if len(hits) == 1 else None


def suggest(name, teams):
    names = {norm(team): team for _, team in teams}
    return [names[n] for n in difflib.get_close_matches(canonical(name), list(names), n=3, cutoff=0.6)]


def find(words, clubs):
    """The club in [(id, name)] that the words name, or None."""
    want = canonical(" ".join(words))
    for club, name in clubs:
        if want and (canonical(name) == want or want in canonical(name).split()):
            return club
    return None


def mentions(text, names):
    words = f" {norm(text)} "
    for name in names:
        want = canonical(name)
        keys = {want} | {nick for nick, full in NICKNAMES.items() if full == want and nick in MENTIONED}
        if any(f" {key} " in words for key in keys):
            return True
    return False


def colors(club, name, profile):
    """Two colors for a club: your own from the profile, the built-in ones, or pink and blue."""
    own = (profile.get("football") or {}).get("colors") or {}
    for key, value in own.items():
        if canonical(key) == canonical(name) and isinstance(value, list) and len(value) == 2 \
                and all(re.fullmatch(r"#?[0-9a-fA-F]{6}", str(v)) for v in value):
            return tuple(str(v).lstrip("#").lower() for v in value)
    return COLORS.get(str(club), DEFAULT_COLORS)


def league_code(name):
    key = norm(name)
    if key in LEAGUES:
        return LEAGUES[key]
    return name if re.fullmatch(r"[a-z]+\.[a-z0-9_]+", str(name)) else None


def league_name(code, fallback=""):
    return NAMES.get(code) or fallback or code
