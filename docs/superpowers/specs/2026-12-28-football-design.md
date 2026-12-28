# Football, part 2a: the app: design

Date: 2026-12-28. Status: approved in brainstorming. Builds on the greetings branch
(`rice/me.py`). Part 2b, later: ribbon pill, dashboard panel, hotkeys, greeting lines.

## Goal

`football` in any terminal shows FC Barcelona, Chelsea and Manchester City (the order of
`[football] clubs` in `~/.config/rice/me.toml`): their live match if one is on, otherwise a
My clubs page, plus today's matches, league tables and news, with big moments for goals.

## Approach

A new `football/` package next to `cricket/`, built the same way (feed, views, screen,
small). It imports `cricket.canvas` without changing any of Yash's files, so
`git pull upstream main` keeps merging cleanly. Big letters cricket's font lacks are added
in `football/letters.py` by extending `cricket.canvas.GLYPHS` at import.

## Data: `football/feed.py`

ESPN's public feed, no key, `User-Agent: football-cli/1.0`, gzip, 12 s timeout, like
`cricket/feed.py`. Base `https://site.api.espn.com/apis/`.

| Need | Path | Refresh |
|---|---|---|
| Club | `site/v2/sports/soccer/all/teams/{id}` (standingSummary, nextEvent) | 10 min |
| Results | `site/v2/sports/soccer/all/teams/{id}/schedule` (all competitions, newest first) | 10 min |
| Fixtures | same with `?fixture=true` | 10 min |
| Match | `site/v2/sports/soccer/{league}/summary?event={id}` | 15 s live, 60 s otherwise, never again after full time |
| Today | `site/v2/sports/soccer/{league}/scoreboard` for the profile's leagues and the league of any club match today | 60 s while something is live, else 10 min |
| Table | `v2/sports/soccer/{league}/standings` | 30 min |
| News | `site/v2/sports/soccer/{league}/news?team={id}` per club, then `{league}/news` | 30 min |

While one of your clubs is live, the club data refreshes every 30 s.

Everything becomes small plain dictionaries (see the plan for their keys); screens never see
ESPN's JSON. ESPN gives scores as strings in some answers and as `{"value": 3.0}` in
others; both are read. Missing fields give empty values, never an exception. Every answer is
cached as JSON in `~/.cache/rice/football/`, read at start so the app opens at once; when a
request fails the cache is used and the footer says "offline, N min old".

**Clubs:** names from the profile are matched (case and accents ignored, nicknames such as
barca, blues, city) against the teams of the profile's leagues (`{league}/teams`). Found ids
are cached in `~/.cache/rice/football/clubs.json`. Built in: Barcelona 83, Chelsea 363,
Manchester City 382, so the usual case needs no lookup.

**Leagues:** a built-in table of names to codes: La Liga `esp.1`, Premier League `eng.1`,
Champions League `uefa.champions`, Europa League `uefa.europa`, Serie A `ita.1`,
Bundesliga `ger.1`, Ligue 1 `fra.1`, Copa del Rey `esp.copa_del_rey`, FA Cup `eng.fa`,
Carabao Cup `eng.league_cup`, MLS `usa.1`, ISL `ind.1`. Cups need no configuration: a club's
schedule lists every competition it plays.

Times are shown in the Mac's time zone, with a countdown under 24 hours.

## Screen: five tabs

1. **My clubs:** a card per club: name in club color, league position, form (last five
   results as W/D/L pills), last result, next match with day, time and countdown. Cards sit
   side by side when there is room (at least 38 columns each), otherwise stacked.
2. **Match:** score in big digits, minute or phase (`67'`, `HT`, `FT`, `AET`, pens), team
   names in club colors, timeline of goals, cards and substitutions, stat bars (possession,
   shots, shots on target, corners, fouls, saves), commentary newest first, then lineups
   with formation. Before kick-off: countdown, venue, competition.
3. **Today:** matches grouped by competition, your clubs first with a pink edge, then live,
   upcoming, finished. `enter` opens one.
4. **Tables:** one league at a time (`[` `]` switch), your clubs highlighted, colored edge
   from ESPN's note (Champions League, Europa, relegation), played, goal difference, points.
5. **News:** your clubs' headlines first, then the leagues'. `enter` opens in the browser.

Opening: your club's live match (first in profile order) on Match; otherwise My clubs.
`football barca` opens that club's live or next match.

Keys as in cricket: `←` `→` or `1`–`5` tabs, `↑` `↓` / wheel scroll or move, `enter` or click
opens, `o` opens on ESPN, `r` reloads, `?` help, `esc` or `q` closes. On Match, `[` `]` move
between your clubs' live matches; on Tables they switch league.

## Moments: `football/moments.py`

A pure function compares the key events of two refreshes of the same match. Only events
that are new since the app opened count.

| Event | Moment |
|---|---|
| Goal for one of your clubs | big: "GOAL" sweeps in club colors, then club, scorer and minute, new score; about 3 s |
| Goal against your club, or any goal in an open match | banner: "Goal, Raphinha 51', 3–0" |
| Red card, penalty scored or missed | small banner |
| Full time in your club's match | banner with the result, in club colors for a win |

Any key skips one. At most three play in a row; the rest only update the timeline. In easy
mode (`~/.local/state/rice/easy.conf` exists) there are no moments and a live match
refreshes every 60 s.

Club colors: Barcelona `a50044` / `004d98`, Chelsea `034694` / `ffffff`, Manchester City
`6cabdd` / `1c2c5b`. Others use pink and blue. `[football.colors]` in the profile overrides,
for example `Barcelona = ["a50044", "004d98"]`.

## Command: `bin/football`

| | |
|---|---|
| `football` | the app |
| `football barca` | opens that club |
| `football now` | plain text: live score, last result, next match per club; also when piped |
| `football --check` | checks clubs and leagues against ESPN, suggests close names |

## Files

`bin/football`, `football/__init__.py`, `feed.py`, `clubs.py`, `moments.py`, `views.py`,
`screen.py`, `small.py`, `letters.py`; `rice/me.py` gains `football.colors`; tests in
`tests/football/`; README section "Football".

## Testing

No network in unit tests: small hand-made JSON samples shaped like ESPN's answers. Feed
parsing (live, finished, penalties, missing fields), club lookup and nicknames, moments
(goal for, goal against, old events, at most three), views at 40, 80 and 160 columns. By
hand: `football now` and the app against the real feed.

## Out of scope (part 2b or later)

Ribbon pill, dashboard panel, tmux and Karabiner keys, greeting lines, following other clubs
than the profile's, notifications outside the terminal.
