"""The small outputs: plain text for scripts, and checking the profile."""
import time

from rice import me

from . import clubs as names, feed, views


def now(words):
    """Prints your clubs' live score, last result and next match."""
    profile, _ = me.load()
    try:
        found = feed.clubs(profile)
        cards = [feed.card(club) for club, _ in found]
    except feed.Offline as error:
        print(f"Could not load the scores: {error}")
        return 1
    if words:
        wanted = names.find(words, found)
        cards = [c for c in cards if c["id"] == wanted]
    if not cards:
        print("No such club in your profile." if words else "No clubs yet: add them under [football] in ~/.config/rice/me.toml.")
        return 0
    moment = time.time()
    for card in cards:
        print(f"{card['name']}  {card['position']}  {card['form']}".rstrip())
        for label, match in (("live", card["live"]), ("last", card["last"])):
            if match:
                print(f"  {label}  {views.score_for(match, card['id'])} {views.opponent(match, card['id'])}  "
                      f"{match['detail'] + '  ' if label == 'live' else ''}{match['competition']}")
        if card["next"]:
            match = card["next"]
            print(f"  next  {views.opponent(match, card['id'])}  {views.when(match['start'], moment)}  "
                  f"{views.countdown(match['start'], moment)}  {match['competition']}")
    return 0


def check():
    """Says whether the clubs and leagues in the profile are known to ESPN."""
    profile, problems = me.load()
    for problem in problems:
        print("football: " + problem)
    bad, teams = 0, None
    for name in profile["football"]["leagues"]:
        if not names.league_code(name):
            bad += 1
            print(f"football: league {name!r} is not known. Known: " + ", ".join(sorted(set(names.NAMES.values()))))
    for name in profile["football"]["clubs"]:
        club = names.known(name)
        if not club:
            teams = feed.league_teams(feed.leagues(profile)) if teams is None else teams
            club = names.resolve(name, teams)
        if club:
            print(f"football: {name} is ESPN team {club}")
        else:
            bad += 1
            close = names.suggest(name, teams or [])
            print(f"football: {name!r} matches no team in your leagues" + (f". Did you mean {', '.join(close)}?" if close else ""))
    if not profile["football"]["clubs"]:
        print("football: no clubs yet; add them under [football] in ~/.config/rice/me.toml")
    return 1 if bad else 0
