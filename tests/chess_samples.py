"""Small answers shaped like Lichess's, for the chess tests."""


def entry(tid, name, tier, group=None, rid="R1", rname="Round 1", ongoing=None, starts=60000, finished=None):
    found = {"tour": {"id": tid, "name": name, "tier": tier, "url": f"https://lichess.org/broadcast/x/{tid}",
                      "dates": [60000, 120000], "info": {"location": "Istanbul, Türkiye", "tc": "15 min + 10 sec / move"}},
             "round": {"id": rid, "name": rname, "ongoing": ongoing, "startsAt": starts, "finished": finished}}
    if group:
        found["group"] = group
    return found


TOP = {
    "active": [entry("A1", "Rapid | Open | Boards 1-30", 5, "World Rapid 2026", "R11", "Round 11", True),
               entry("A2", "Rapid | Women", 5, "World Rapid 2026", "R12", "Round 11", True),
               entry("C1", "Cracovia 2026 | Group A", 4, None, "C6", "Round 6", None, 7200000),
               entry("L1", "Local Open", 3)],
    "upcoming": [entry("T1", "Tata Steel Masters 2027", 4)],
    "past": {"currentPageResults": [entry("P1", "London Classic 2026", 4, finished=True), entry("P2", "Club league", 3)]},
}

TOUR = {"tour": {"id": "A1", "name": "Rapid | Open | Boards 1-30", "url": "https://lichess.org/broadcast/x/A1"},
        "rounds": [{"id": "R10", "name": "Round 10", "startsAt": 1000, "finished": True},
                   {"id": "R11", "name": "Round 11", "startsAt": 2000, "ongoing": True},
                   {"id": "R12", "name": "Round 12", "startsAt": 3000}],
        "group": {"name": "World Rapid 2026", "tours": [{"id": "A1", "name": "Rapid | Open | Boards 1-30"},
                                                        {"id": "A2", "name": "Rapid | Women"}]},
        "defaultRoundId": "R11"}


def player(name, title, rating, fed, clock):
    return {"name": name, "title": title, "rating": rating, "fed": fed, "clock": clock}


ROUND = {"round": {"id": "R11", "name": "Round 11", "ongoing": True, "startsAt": 2000, "url": "https://lichess.org/broadcast/x/r/R11"},
         "games": [
             {"id": "g1", "name": "Carlsen, Magnus - Xiong, Jeffery", "fen": "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2",
              "lastMove": "e7e5", "status": "*", "thinkTime": 4,
              "players": [player("Carlsen, Magnus", "GM", 2792, "NOR", 90500), player("Xiong, Jeffery", "GM", 2694, "USA", 89900)]},
             {"id": "g2", "name": "Praggnanandhaa R - Caruana, Fabiano", "fen": "6k1/2p2pp1/1p5p/8/8/P6P/1P1r1PP1/4RK2 w - - 6 31",
              "lastMove": "d1d2", "status": "½-½",
              "players": [player("Praggnanandhaa R", "GM", 2728, "IND", 45800), player("Caruana, Fabiano", "GM", 2701, "USA", 30100)]},
         ]}

PGN = """[Event "WRBC 2026 Rapid Open"]
[White "Carlsen, Magnus"]
[Black "Xiong, Jeffery"]
[Result "*"]
[ECO "C20"]
[Opening "King's Pawn Game"]
[GameURL "https://lichess.org/broadcast/x/round-11/R11/g1"]

1. e4 { [%eval 0.3] [%clk 0:15:05] } 1... e5 { [%eval 0.25] [%clk 0:14:59] } *


[Event "WRBC 2026 Rapid Open"]
[White "Praggnanandhaa R"]
[Black "Caruana, Fabiano"]
[Result "1/2-1/2"]
[GameURL "https://lichess.org/broadcast/x/round-11/R11/g2"]

1. d4 { [%eval 0.2] [%clk 0:15:10] } 1... Nf6 { [%eval #-3] } 2. c4?! { [%clk 1:02:03.5] } 1/2-1/2
"""

STANDINGS = [
    {"name": "Erigaisi Arjun", "title": "GM", "rating": 2741, "fed": "IND", "played": 10, "score": 7.5,
     "performances": {"rapid": {"rating": 2790}}, "rank": 2},
    {"name": "Ahmad, Khagan", "title": "IM", "rating": 2437, "fed": "AZE", "played": 10, "score": 7.5,
     "performances": {"rapid": {"rating": 2811}}, "rank": 1},
]
