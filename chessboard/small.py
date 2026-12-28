"""The small outputs: plain text for scripts, and checking the profile."""
from rice import me

from . import feed, players as names, views


def now(words):
    """Prints the live elite events and their games, your players first."""
    wanted = me.load()[0]["chess"]["players"]
    try:
        events = feed.events()
    except feed.Offline as error:
        print(f"Could not load the events: {error}")
        return 1
    found = [feed.find_event(events, words)] if words else events["live"]
    found = [e for e in found if e]
    if not found:
        print("No such event right now." if words else "No elite events are live right now.")
        for upcoming in events["upcoming"][:3]:
            print(f"  next: {upcoming['name']}, from {views.day(upcoming['start'])}")
        return 0
    for event in found[:4]:
        current = event["round"]
        print(f"{event['name']}  {current['name']}{'  live' if current['ongoing'] else ''}")
        try:
            games = views.order(feed.round(current["id"] or feed.tour(event["id"])["default"]), wanted)
        except feed.Offline:
            continue
        for game in games[:10]:
            print("  " + views.game_text(game))
    return 0


def check():
    """Says where the players in the profile are playing right now."""
    wanted = me.load()[0]["chess"]["players"]
    if not wanted:
        print('chess: no players yet; add them under [chess] in ~/.config/rice/me.toml, such as players = ["Gukesh"]')
        return 0
    try:
        live = feed.events()["live"]
    except feed.Offline as error:
        print(f"chess: could not load the events: {error}")
        return 1
    for want in wanted:
        places = []
        for event in live:
            try:
                rows = feed.standings(event["id"])
            except feed.Offline:
                continue
            places += [f"{event['name']} ({views.points(r['score'])}/{r['played']}, {r['name']})"
                       for r in rows if names.matches(want, r["name"])]
        print(f"chess: {want}: " + ("; ".join(places) if places else "not in a live elite event right now"))
    return 0
