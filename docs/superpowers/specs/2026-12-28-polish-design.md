# Polish football and chess like cricket: design

Date: 2026-12-28. Status: approved. Branch `polish`, from `chess`.

## Goal

Football and chess look and feel like Yash's cricket screen, with easier navigation: a clear
pointer on the selected row, the mouse moving it, live things that catch the eye, and
friendly empty screens.

## Approach

A shared module `rice/ui.py` with the visual pieces; `football/` and `chessboard/` use it, so
the two apps always match. Cricket is not touched.

## `rice/ui.py`

| Piece | Look |
|---|---|
| `tabs(canvas, y, names, active, spots)` | as cricket: words in `SOFT`, the active one a pink pill; number keys still work |
| `badge(text, kind)` | pill: `live` pink on ink, `break` yellow, `done` soft on line colour, `soon` blue |
| `headline(canvas, y, title, details, badge)` | bold title, soft details, badge pinned right |
| `rule(canvas, y)` | full width `─` in `LINE` |
| `section(name, room, note)` | parts: `name ──── note ────` in violet and line colour |
| `scrollbar(canvas, top, room, total, scroll)` | `▐` at the right edge, as cricket |
| `footer(canvas, keys, note)` | keys pink, words dim; a yellow note on the right |
| `pointer(canvas, y)` | `▌` and `❯` in pink in columns 0 and 1, a `DARK` band across the row where cells have no colour of their own, row text bold |
| `pointer_block(canvas, x, top, height, wide)` | the same down a card: edge bar on every line, chevron on the first |
| `LIVE`, `pulse(canvas, now)` | live dots are drawn in the colour `LIVE`; `pulse` recolours those cells along a 1.6 s cycle between pink and a dim pink. Not in easy mode |
| `empty(canvas, top, bottom, title, detail)` | a centred bold title and a soft detail line |
| `parse_keys(data)` | keys and mouse events as the screens use them, including movement without a button (SGR code 35) |

Lists draw their lines from column 3, so columns 0 to 2 hold the pointer.

## Football

Tabs as cricket. Match: headline (teams bold; competition and venue soft; badge `LIVE 67'`,
`HALF TIME`, `FULL TIME`, `KICK-OFF 9:00 PM`), the big score in pink, violet and blue, a rule,
then the body. Today: `section` per competition with the number of matches, `●` pulsing for live
matches. My clubs: `pointer_block` on the chosen card. Today and News: `pointer`. Scrollbar,
footer, empty screens (no clubs, nothing today with your next match, offline).

## Chess

Row 0: headline (event bold, part soft, badge `LIVE` or `ROUND 13` or the result in a game).
Row 1: tabs. Events: `section` Live / Upcoming / Recent with counts, `●` pulsing for live
events. Boards: `pointer_block` on the chosen mini board. Events, parts, rounds: `pointer`.
Scrollbar, footer, empty screens.

## Both

Mouse movement (`\033[?1003h`) moves the pointer to the row or card under it; a click opens.
The screen keeps the last drawing; between other updates a timer redraws only the pulse,
about eight times a second, and only while a live dot is on screen.

## Testing

Unit tests draw each piece on a small canvas: pointer cells, band and bold; badge colours;
section width; scrollbar position; pulse colour at two moments and only on `LIVE` cells;
empty centring; parse_keys for keys, clicks, wheel and movement. Existing view tests change
where empty screens move to targets. By hand: both apps in a throwaway tmux at 146×41, and a
look in Ghostty.
