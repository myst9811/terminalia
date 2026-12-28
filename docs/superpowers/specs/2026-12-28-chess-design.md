# Chess, part 3a: the app: design

Date: 2026-12-28. Status: approved in brainstorming. Branch `chess`, started from `football`
(reuses its patterns; needs `rice/me.py`). Part 3b, later: ribbon pill, dashboard panel,
hotkeys, greeting lines.

## Goal

`chess` in any terminal follows top-level chess from Lichess's official broadcasts: a list of
elite and major events, each event's current round as a grid of live boards, standings and
the schedule, and any game full size with evaluation, clocks and moves. Players in
`[chess] players` of `~/.config/rice/me.toml` come first.

## Approach

A package `chessboard/` (not `chess/`, which would clash with the python-chess library if it
were ever installed); the command is still `chess`. Same shape as `football/`: feed, views,
screen, small, plus `board.py` to replay moves and `players.py` for names. Draws with
`cricket.canvas`; none of Yash's files change. Updates by asking every 5 seconds (no stream).

## Data: `chessboard/feed.py`

Lichess public API, `User-Agent: chess-cli/1.0`, cached as JSON (PGN as text) in
`~/.cache/rice/chess/`, cache used when a request fails, footer says "offline, N min old".

| Need | Path | Refresh |
|---|---|---|
| Events | `api/broadcast/top` (`active`, `upcoming`, `past.currentPageResults`); keep `tour.tier` ≥ 4 | 5 min |
| An event | `api/broadcast/{tourId}`: rounds (`name`, `startsAt`, `ongoing`, `finished`), `group.tours` (its parts), `defaultRoundId` | 5 min, 1 min while a round is on |
| Boards | `api/broadcast/-/-/{roundId}`: games with `fen`, `lastMove`, `status`, players (`name`, `title`, `rating`, `fed`, `clock` in centiseconds) | 5 s while ongoing |
| Moves | `api/study/{roundId}/{gameId}.pgn`: SAN moves with `[%eval x]` and `[%clk h:mm:ss]` | 5 s while ongoing |
| Standings | `broadcast/{tourId}/players`: `rank`, `name`, `title`, `rating`, `fed`, `score`, `played`, `performances.*.rating` | 2 min while ongoing |

Events with parts (Lichess groups, for example "Rapid | Open | Boards 1–30", "Women") are
listed once by group name; opening one offers its parts, the first part preselected.
Finished events show "ended" and the date; Lichess gives no winner.

## Board: `chessboard/board.py`

Reads FEN; plays SAN moves including captures, castling, en passant, promotion and check
signs, picking the right piece when two could move (by file, rank or both). It does not test
legality beyond what is needed to tell pieces apart (pinned pieces are handled by trying the
move and seeing whether the own king is attacked). It returns every position of a game and
the squares of each move. A move it cannot read ends the list there; it never shows a guess.

## Players: `chessboard/players.py`

`[chess] players` are matched against Lichess names ignoring case, accents, commas and word
order, also by any single word of four letters or more ("Pragg" finds "Praggnanandhaa R" as a
prefix, "Carlsen" finds "Carlsen, Magnus").

## Screens

1. **Events:** Live (round, how many games are on, or when the round starts), Upcoming
   (start date), Recent (end date). `enter` opens; events with parts offer them first.
2. **An event**, tabs: **Boards** (current round as mini boards: squares 2 wide, players
   with title, rating, flag, clocks with the side to move in pink, horizontal eval bar, result;
   your players' games first; `[` `]` other rounds), **Standings** (rank, name, flag, rating,
   points, played, performance; yours highlighted), **Rounds** (name, start in local time,
   state, decided games).
3. **A game:** large board (squares 4 wide, 2 tall), vertical eval bar with number (`+0.8`,
   `#3`), players and clocks above and below, the side to move counting down between
   updates, moves in two columns with the current one marked, an evaluation graph over the
   game. `←` `→` step, `home` `end`, `f` flips, `o` opens on Lichess.

Squares in two theme blues, last move tinted pink, white pieces bright, black pieces dark.
Pieces are the Unicode chess symbols with U+FE0E after them if the font shows emoji.

Keys: `esc` or `backspace` back one level, `q` quits, `?` help, `r` reload, `enter` or click
opens, `↑` `↓` / wheel move and scroll.

## Moments: `chessboard/moments.py`

Pure: compares two looks at a round. Only what is new since the app opened counts; at most
three in a row; any key skips; none in easy mode.

| Event | Moment |
|---|---|
| A game of a player you follow ends | banner in pink and blue: "Pragg beats Caruana" / "Gukesh and Carlsen draw" |
| Another game on the open round ends | plain banner: "Board 4: Bu 1–0 Ahmad" |
| Evaluation moves 2 pawns or more in one move, or a mate appears | small banner: "Big swing on board 3, move 31: +0.3 → −2.4" |

## Command: `bin/chess`

`chess` (events), `chess candidates` (first live or upcoming elite event matching),
`chess now` (plain text, also when piped), `chess --check` (profile players against the
current events).

## Testing

No network: samples shaped like Lichess's answers. Board: FEN round trip, every move kind,
disambiguation, a pinned piece, a real game replayed to Lichess's final FEN, a bad move
stopping. Feed: tiers, groups, rounds, games, PGN evals and clocks, standings. Players: name
forms. Moments: results, swings, first look. Views: boards and grid at 80, 120, 160 columns,
lines never wider than their room. By hand: the live World Rapid & Blitz (until 31 Dec).

## Out of scope (part 3b or later)

Ribbon pill, dashboard panel, hotkeys, greeting lines, streaming, Chess.com events, own games.
