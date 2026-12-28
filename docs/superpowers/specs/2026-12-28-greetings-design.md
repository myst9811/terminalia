# Profile and greetings: design

Date: 2026-12-28. Status: approved in brainstorming, waiting for final review.

## Where this fits

This fork (github.com/myst9811/terminalia, upstream JuxtaRYCT/ghostty-flies) is being made
personal in seven sub-projects. Each gets its own spec, plan and build.

| # | Sub-project | Notes |
|---|---|---|
| 0 | Fork and run | Install tools, link `~/dotfiles`, replace `/Users/juxtar`, logo, hotkeys, project roots |
| 1 | **Profile and greetings** | This document. `rice/me.py` is the base the rest read |
| 2 | Football | Separate app `football`, like `cricket`: ESPN public feed. Clubs in priority order: FC Barcelona, Chelsea, Manchester City. Leagues: La Liga, Premier League, Champions League, plus domestic cups when one of the clubs is in them |
| 3 | Chess | Separate app `chess`: top-level events from the Lichess broadcast API (`/api/broadcast/top`, round PGN and its stream, cloud eval). Chess.com has no public events API, so it is not used |
| 4 | Mood presets | `vibe <name>`, built like `bin/easy` |
| 5 | Stats | Coding stats from history and git |
| 6 | Small surprises | Uses everything above |

Cricket stays. The three sports are separate apps, each with its own key, ribbon pill (only
while something of yours is live) and dashboard panel.

## Goal

When you come back to the terminal after a break, a short line greets you above the first
prompt: mostly warm, sometimes gently cheeky, now and then a quote of your own. The shell must
still start in about 30 ms, and nothing may slow down or break the prompt.

## 1. Profile: `~/.config/rice/me.toml`

Outside the repository, so it stays private. The repository has `me.example.toml` to copy.

```toml
name = "Shannen"
birthday = "MM-DD"            # read later by surprises

[greet]
break_minutes = 30            # away this long from every terminal: greet again
mix = { warm = 70, cheeky = 20, quote = 10 }   # weights, need not add up to 100
quotes = ["Més que un club.", "Play the board, not the player."]
warm = []                     # your own lines, added to the built-in ones
cheeky = []

[football]                    # filled in by sub-project 2
clubs = ["Barcelona", "Chelsea", "Manchester City"]
leagues = ["La Liga", "Premier League", "Champions League"]

[chess]                       # filled in by sub-project 3
players = []
```

`rice/me.py` reads it with `tomllib` (Homebrew Python 3.11 or later, standard library only)
and returns plain values with a default for every key. A missing file gives neutral defaults:
no name, so lines read "Good morning". A broken file also gives the defaults; the error is
reported only by `greet --check`, never in the shell. Unknown keys are ignored, so later
sub-projects can add sections freely.

## 2. Choosing a line: `rice/greet.py`

A pure function: `choose(profile, now, away_seconds, first_today, recent, rng) -> list[str]`
returns one line, or for the quote kind two: a short hello, then the quote. Clock and random generator come in as arguments so tests are exact.

1. **Kind.** Weights from `mix`, changed by context:
   - First greeting of the day: always warm, with the part of the day.
   - Between 00:00 and 05:00: cheeky weight times 4.
   - Away more than 3 hours: a warm "welcome back" line.
   - A kind with no lines (for example no quotes) gets weight 0.
2. **Fill.** Lines are templates with `{name}`, `{part_of_day}` (morning 05–12, afternoon
   12–17, evening 17–22, night 22–05), `{weekday}` and `{away}` ("2 hours", "40 minutes").
   Without a name, `, {name}` and `{name}` drop out cleanly.
3. **No repeats.** The last 10 lines shown are kept in `~/.local/state/rice/greet.json` and
   are skipped unless nothing else is left.
4. **Hooks for later.** `choose` takes an optional list of event lines (football, chess,
   birthday). When there is one, it is used instead of a random line. Sub-project 1 passes an
   empty list.

Cheeky lines tease gently ("2 a.m. again? Bold."), never anything mean.

Output: dim gray text, the name in the pink accent (`magenta` in the Blue Hour theme).

## 3. Noticing a break: `zsh/greet.zsh`

- In `precmd`, write `$EPOCHSECONDS` to `~/.local/state/rice/seen` with `print >`: a builtin,
  no new process. All terminals share the file, so a break means away from all of them.
- In a new shell, read the file with `$(<file)` (also builtin). If the gap is under
  `break_minutes`, stop: no Python is started. zsh cannot read TOML cheaply, so every run of
  `bin/greet` writes the value in seconds to `~/.local/state/rice/greet-break`, and zsh reads
  that file the same builtin way (1800 when it does not exist yet).
- Skip when: `RICE_GREET=0`, `$NVIM` is set, `$SSH_CONNECTION` is set, the shell is the
  dashboard's (`tmux` session `dash`), or stdout is not a terminal.
- `first_today`: the date of `seen` is not today.

## 4. Showing it

- When due, `greet.zsh` starts `bin/greet --away <seconds> [--first-today]` in the background
  through a file descriptor and `zle -F`, the pattern of the git status in `zsh/prompt.zsh`.
  The prompt is drawn at once.
- When the text arrives, the handler runs `zle -I`, prints the lines above the prompt, and the
  prompt is redrawn with whatever was typed kept.
- If `bin/greet` fails, prints nothing, or takes more than 1 second (the handler kills it),
  nothing is shown.
- `greet` with no arguments prints a line now (for trying it); `greet --check` validates the
  profile and says what is wrong.

## Files

| File | Purpose |
|---|---|
| `bin/greet` | Command line entry; runs with `/opt/homebrew/bin/python3` |
| `rice/__init__.py`, `rice/me.py` | Shared profile reader |
| `rice/greet.py` | Built-in lines and `choose` |
| `zsh/greet.zsh` | Break detection and display; sourced from `zsh/rice.zsh` after `prompt.zsh` |
| `me.example.toml` | Example profile |
| `tests/test_greet.py`, `tests/test_me.py` | `python3 -m unittest` |
| `README.md` | A "Greetings" section and a row in "Change it or turn it off" |

## Testing

- `choose`: first of the day is warm with the right part of day; 02:00 favours cheeky;
  4 hours away gives welcome back; no quotes means never a quote; no repeats of the last 10;
  no name gives clean text; event lines win.
- `me.py`: missing file, broken TOML, missing keys and unknown keys all give defaults.
- Shell: with a recent `seen`, a new interactive zsh starts no Python and stays near 30 ms
  (`time zsh -i -c exit`, compared with the time before the change).
- By hand: set `seen` back 2 hours, open a terminal, see the line above the prompt; type
  quickly while it arrives and nothing typed is lost.

## Out of scope

Weather, calendar, sports lines (they come through the hooks in later sub-projects), and
greetings on the dashboard or the Neovim start screen.
