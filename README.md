# My Ghostty setup

A blue-black terminal with a pink accent, scenery that moves behind the text, a ribbon that
shows where you are, and lists you can hover and click. It runs on
[Ghostty](https://ghostty.org), tmux and plain zsh. There is no prompt framework and no
plugin manager, so the shell starts in about 30 ms.

![Three film scenes: plasma rain on the sun, Gulf Stream whirls and the Milky Way](docs/scenery.webp)

*Previews in this document are brighter than the real thing, which defaults to 50% so text stays easy to read.*

**Contents:** [Keys](#keys) · [Scenery](#scenery) · [Look](#look) · [Ribbon](#ribbon) ·
[Hover and click](#hover-and-click) · [Tab lists](#tab-lists) · [Clearing](#clearing) ·
[Prompt and commands](#prompt-and-commands) · [Projects and dashboard](#projects-and-dashboard) · [Greetings](#greetings) · [Logo](#logo) ·
[Music](#music) · [Football](#football) · [Chess](#chess) · [Cricket](#cricket) · [Easy mode](#easy-mode) · [App hotkeys](#app-hotkeys) · [Setup](#setup) · [Change it or turn it off](#change-it-or-turn-it-off) ·
[Files](#files) · [Credits](#credits)

## Keys

| Keys | What it does |
|---|---|
| `cmd+shift+space` | Drop-down terminal, from any app |
| `cmd+shift+s` | Pick the scenery |
| right option + `k` | Cricket scores in the drop-down terminal, from any app |
| `cmd+K` | Glide the prompt to the top. Scroll up to see what was above it |
| `ctrl+h` `j` `k` `l` | Move between splits |
| `ctrl+r` | Search command history |
| `ctrl+t` | Find a file, with a preview |

Press `ctrl+b` first for these. The ribbon turns yellow while it waits for the second key.

| Then | What it does |
|---|---|
| `\|` or `-` | Split to the right, or below |
| `c` | New window in the same folder |
| `f` | Pick a project |
| `e` | Pick the scenery |
| `s` | Cricket scores over whatever you are doing |
| `m` | [Music](#music) with lyrics, and back |
| `H` `J` `K` `L` | Resize the split |
| `ctrl+l` | Clear the screen while splits are open |
| `r` | Reload the tmux settings |

In copy mode, `v` starts a selection and `y` copies it.

## Scenery

28 moving scenes, drawn as fine dots behind the text. The dots dim around letters. Pick
one with `cmd+shift+s`: every scene previews live as you move through the list, `←` and `→`
change the opacity, `enter` keeps it and `esc` goes back.

```sh
scene                # the same list
scene solar          # switch by name
scene opacity 40     # 5 to 100; also: scene 40, scene +, scene -
scene next           # also: prev, random, off, on
```

### Films

Real footage that repeats without a jump.

![solar, gulfstream, nightclouds, milkyway](docs/film.jpg)

| Scene | What you see |
|---|---|
| `solar` | Plasma raining down a giant loop on the sun |
| `gulfstream` | Whirls of the Gulf Stream |
| `nightclouds` | Electric-blue clouds at the edge of space, filmed from a balloon |
| `milkyway` | The Milky Way over Paranal in Chile |
| `jellies` | A swarm of moon jellies (macOS wallpaper, not pictured) |
| `palau` | Golden jellyfish of Palau (macOS wallpaper, not pictured) |

Films are not stored in this repository. Run `film` once to download the few seconds each one
needs. Your own videos work too, and slow, steady motion looks best:

```sh
film rain ~/rain.mp4 12 8    # name, file or link, start and length in seconds
scene rain
```

### Drawn scenes

Calculated by the graphics card, so they need no picture or film.

![The ten drawn scenes](docs/drawn.jpg)

### Pictures

Old prints, paintings and space photographs with gentle motion.

![The twelve picture scenes](docs/still.jpg)

## Look

- **Blue Hour theme:** blue-black background, cool text, pink accent. tmux, fzf, bat and btop follow the same colors.
- **Glass window:** 80% opaque with macOS glass behind it. Films and pictures use an ordinary blur instead, because Ghostty can't show pictures behind glass.
- **Soft glow** around bright text.
- **Thin pink cursor** that leaves a short trail when it jumps.
- **JetBrainsMono Nerd Font**, 14 pt.
- **Dock icon:** a pink ghost on a blue screen.

## Ribbon

Every window has a ribbon of rounded pills along the top.

- **Left:** project, folder, git branch, then your windows with an icon for the program in each. `*` means changed files, `⇡` commits to push and `⇣` commits to pull.
- **Right:** what is [playing](#music), a live [cricket](#cricket) match, processor and memory use, battery, date and time. Music hides in windows narrower than 150 columns. Processor and memory hide in windows narrower than 120 columns.

Folder and branch update as soon as you `cd`. One small C program reads processor, memory and
battery, instead of a chain of shell commands.

Each Ghostty window has its own tmux session, which starts in the folder you last worked in
and ends when you close the window.

## Hover and click

After `ls`, `ll`, `la`, `lt`, `gs` or `gb`, the list responds to the mouse:

- **Hover** opens a sheet that describes the item.
- **Click** puts its name after what you have typed, such as `cd` or `git add`.
- **Double-click** a folder to go in and list it.

| Item | The sheet shows |
|---|---|
| Folder | Number of files and folders, size, file types as a bar, newest file, kind of project, git branch |
| File | Size, age, number of lines and the first lines in color |
| Image | Its dimensions |
| Changed file, in `gs` | Lines added and removed |
| Branch, in `gb` | The last five commits |

Files that may hold secrets, such as `.env` and keys, never show their contents. Files that are
only in the cloud are not downloaded. Scrolling and selecting text work as usual.

## Tab lists

`Tab` shows the choices for files, folders, branches and changed files under the prompt, with the
same sheets and clicks.

| Key | What it does |
|---|---|
| `tab`, `shift+tab`, arrows | Move through the list |
| `/` | Look inside the chosen folder |
| `enter` | Keep the choice |
| `esc` | Go back to what you typed |

Each command gets what it can use: `cd` lists only folders, `git add` only changed files, and
`git switch` only branches. Options and everything else use zsh's own completion.

## Clearing

- **`clear`:** the cursor grows into a glowing line that wipes the screen in a third of a second.
- **`cmd+K`:** the prompt glides to the top and pushes everything above it out of view.

Nothing is deleted: scroll up to see it again, up to 50,000 lines back.

The graphics card draws both. Inside splits, a simpler text version runs instead.

## Prompt and commands

The prompt has two lines: folder, branch and changes, then `❯`, which turns red after an error.
Commands that take 2 seconds or longer show their time. Git runs in the background, so the prompt
never waits for it.

| Command | What it does |
|---|---|
| `ls` | Icons, with folders first |
| `ll`, `la` | Details and git state; `la` includes hidden files |
| `lt` | Two levels as a tree |
| `cat file` | Syntax colors |
| `gs`, `gb` | Git status and branches |
| `z name` | Jump to a folder you have visited |
| `dash` | Dashboard |
| `music` | [What is playing](#music), with lyrics |
| `cricket` | [Cricket scores](#cricket) |
| `football` | [Football](#football): your clubs, today's matches, tables |
| `chess` | [Chess](#chess): elite events from Lichess |
| `easy` | [Easy mode](#easy-mode), to save battery |

Gray suggestions from your history appear as you type, and commands are colored as you write them.
Scripts, pipes and coding agents still get the real `ls` and `cat`.

## Projects and dashboard

- **Projects** (`ctrl+b`, then `f`): lists the git repositories on your Desktop and opens the one you pick in its own tmux session, which keeps running when you switch away.
- **Dashboard** (`dash`): system info with the moving [logo](#logo), [music](#music) with lyrics, a shell, btop and the [cricket](#cricket) scores. Music, btop and cricket stop while nobody is looking at them. In a small window they get windows of their own.

## Greetings

When you come back after 30 minutes away from every terminal, a short line greets you above
the prompt: mostly warm, gently cheeky late at night, and now and then one of your own quotes.

| When | For example |
|---|---|
| First terminal of the day | "Good morning, Shannen." |
| Away more than 3 hours | "Welcome back, Shannen. You were away 4 hours." |
| Between midnight and 5 | "2 a.m. again, Shannen? Bold." |

The prompt never waits for it: a new shell only compares two times, and the line is chosen in
the background. Nothing is shown in Neovim's terminal, over SSH or in the dashboard.

Your name, how long a break is, how often each kind comes, your quotes and your own lines are
in `~/.config/rice/me.toml`; copy `me.example.toml` to start. `greet` shows a line now, and
`greet --check` says whether the file is all right.

## Logo

`fastfetch` shows the logo as a neon sign: two sparks trace its outline, a blade strikes along the
diagonal cut, the halves spring apart, and white heat cools down to pink and blue.

![The outline is traced in neon, a blade cuts through it with sparks, and color floods in from the cut](docs/logo.webp)

It is real graphics in the terminal, at up to 120 frames a second for 2.6 seconds. The prompt is back
after about 30 ms, so you can type while it plays. On the dashboard, a glint runs across it every
12 seconds, but only while someone is looking. In easy mode it stands still, and terminals that
can't show it get a ghost made of dots.

## Music

Shows what your Mac is playing, from Spotify, Apple Music or a video in the browser, with controls and
lyrics that follow the song.

![Two views of a song: lyrics above a landscape of dots, and lyrics above three planets on dotted rings](docs/music.jpg)

*The song in the picture is made up.*

| Where | How |
|---|---|
| Any folder | `music` |
| Any terminal window | `ctrl+b`, then `m`, or click the title in the ribbon; the same again goes back |
| Ribbon | Title and artist, with a brighter background for the part already played. Click the buttons for previous, pause and next |
| Dashboard | A panel above the shell |
| Scripts | `music now`, `music toggle`, `music next`, `music prev`, `music seek 90` or `music seek +10` |

The line being sung is bright, the others fade with distance. A ring of light runs through the dots with
every new line. In the orbit scene, the outer planet goes round once per song. Videos show their title.
The dots follow the time and the lyrics, not the sound itself.

| Key | What it does |
|---|---|
| space, `n`, `p` | Play or pause, next, previous |
| `←` `→` | 5 seconds back or ahead; you can also click or drag the line at the bottom |
| `↑` `↓` or the mouse wheel | Look through the lyrics; click a line to jump to it |
| `-` `=` | Quieter, louder |
| `s`, `r` | Shuffle, repeat, if the app allows it |
| `[` `]` | Lyrics half a second earlier or later, remembered for this song |
| `l` | Look for lyrics again, also for a video |
| `v`, `c` | Waves or orbit, color or white |
| `o`, `?`, `q` | Open the app that plays, help, close |

**Lyrics** come from [lrclib.net](https://lrclib.net), a free service without an account. It receives the
title, artist, album and length of each song you play while the view or the panel is open. For videos nothing is sent until you press
`l`. Lyrics are kept in `~/.cache/rice/music`, so each song is asked for once.
Anyone can upload lyrics there, and some have made-up times. So up to 41 versions are compared, and the one whose times most
others confirm is used. If it is still a little off, shift it with `[` and `]`.

macOS has no official way to read what is playing, so this uses the private one that fastfetch uses too. An update of
macOS could break it. A small helper (about 30 MB) waits for macOS to report a change and uses no
processor time until then. While a song plays, the full view takes about 15% of one processor core, and nothing when paused or hidden.

## Football

Your clubs from `~/.config/rice/me.toml` (here FC Barcelona, Chelsea and Manchester City), from
ESPN's public feed, like the cricket scores.

| Where | How |
|---|---|
| Any folder | `football`, or `football barca` for one club |
| Scripts | `football now` prints plain text, and so does `football \| cat` |
| Profile | `football --check` says whether your clubs and leagues are known |

It opens on your club's live match, otherwise on **My clubs**: a card per club with its league
position, form, last result and next match with a countdown. **Today** lists the matches in your
leagues and any cup your clubs play in, **Tables** the leagues with your clubs marked, **News**
headlines about your clubs first.

A goal for one of your clubs sweeps across in the club's colors, a goal against gets a short
banner, and red cards, missed penalties and full time a small one. Any key skips them; in easy
mode there are none.

| Key | What it does |
|---|---|
| `←` `→` or `1` to `5` | Switch tabs |
| `↑` `↓` or the mouse | Move and scroll; `enter` or a click opens |
| `[` `]` | Another of your clubs' live matches, or another league's table |
| `o`, `r`, `?`, `q` | Open on ESPN, load again, help, close |

A live match loads every 15 seconds, your clubs every 30 while one plays, otherwise every 10
minutes. What was loaded is kept in `~/.cache/rice/football`, so it opens at once and still
shows the last scores offline. The feed needs no account, but it is not an official service.

## Chess

Elite and major events from [Lichess](https://lichess.org)'s official broadcasts: World
Championships, Candidates, Tata Steel, Norway Chess, Olympiads, the World Rapid & Blitz and the
big opens.

| Where | How |
|---|---|
| Any folder | `chess`, or `chess candidates` to open that event |
| Scripts | `chess now` prints plain text, and so does `chess \| cat` |
| Profile | Players you follow go in `[chess] players` in `~/.config/rice/me.toml`; `chess --check` says where they play |

It opens on the events: live, upcoming and recent. An event has three tabs: **Boards**, the
current round as small live boards with clocks and an evaluation bar, your players first;
**Standings**; and **Rounds**. `enter` on a board opens the game: a large board, the evaluation,
both clocks, the moves and the evaluation over the whole game.

A banner says when a game ends, in pink for a player you follow, and a smaller one when the
evaluation swings by two pawns or more in one move. Any key skips them; in easy mode there are none.

| Key | What it does |
|---|---|
| `enter` or a click | Open |
| `esc` or `⌫` | Back |
| `1` to `3`, `←` `→` | Tabs; in a game, the moves |
| `[` `]` | Another round |
| `home` `end`, `f` | First move and back to live, flip the board |
| `o`, `r`, `?`, `q` | Open on Lichess, load again, help, close |

Broadcasts carry no engine evaluation while a game is on, so the game you open is evaluated by
Stockfish on your Mac (`brew install stockfish`; about a second of work every 5 seconds, only while a
game is open, none in easy mode), or by Lichess's cloud without it.

In Ghostty the large board shows real pieces, the cburnett set that Lichess and Wikipedia use
(by Colin M.L. Burnett, CC BY-SA 3.0, see `chessboard/pieces/CREDITS.md`). Other terminals get them
drawn in blocks, and `RICE_CHESS_IMAGES=0` does that in Ghostty too.

A live round loads every 5 seconds. Nothing needs an account; everything loaded is kept in
`~/.cache/rice/chess`, so it opens at once and still shows the last boards offline.

## Cricket

Live scores for every match ESPN covers, from anywhere.

![A Test match with the score in big digits, both batters and bowlers and the last overs ball by ball, and the banner that sweeps over the score when a wicket falls](docs/cricket.png)

| Where | How |
|---|---|
| Any folder | `cricket`, or `cricket india` to open the first match with that team or series |
| Over any terminal window | `ctrl+b`, then `s`; the same keys or `esc` close it |
| Any Mac app | Right option + `k` drops it down from the top, and hides it again |
| Ribbon | The match you follow while it is played, otherwise the biggest live one. Click it to open everything |
| Dashboard | A panel below btop |
| Scripts | `cricket now` prints plain text, and so does `cricket \| cat` |

It opens on the live match that matters most, or on the list when none is on. India's men and
women come first, then other internationals, big leagues, and the rest.

- **Match:** the score in big digits, batters, bowlers, partnership, run rate, what is still needed, the last overs as colored dots, and commentary. Scroll down for every earlier ball.
- **Scorecard, Table, News:** all innings with the fall of wickets, the points table with both teams marked, and headlines.
- **Moments:** wickets, sixes, fours, fifties, hundreds and results sweep across the score in pink and blue. Any key skips one.

| Key | What it does |
|---|---|
| `←` `→` or `1` to `5` | Switch tabs |
| `↑` `↓`, space, or the mouse | Move and scroll; `enter` or a click opens a match |
| `f` | Follow this match: it leads the ribbon and the dashboard. Press again to stop |
| `o` | Open the match in the browser |
| `r` | Load again now |
| `esc` | Close |

A live match loads every 15 seconds, the ribbon looks every 20, and both slow down for rain,
breaks and quiet days. After stumps in the Test you follow, the ribbon
shows another big match that is on, or nothing. The scores come from ESPN's public
feed. It needs no account or key, but it is not an official service, so it could change one day.

## Neovim

`v` opens Neovim in the same look, set up as a full code editor with panels around the code.

![Files on the left, code, and gitter below](docs/ide.jpg)
![The start screen and a TypeScript file in Neovim, over the dimmed scenery](docs/nvim.jpg)

The scenery stays, at half its brightness while you are in Neovim; `space u b` switches to a solid background.
Without a file, the logo plays once over your recent files and projects. The panels come with the first file.

### Panels

Two strips of icons stand beside the code. A click opens a panel, another click closes it, and one on
each side can be open at the same time. Rest on an icon to see its name and key.

| Panel | Where | Keys | What is in it |
|---|---|---|---|
| Files | left | `cmd+b` | The file tree; right-click for new, rename, move, trash |
| Changes | left | `cmd+shift+g` | What you changed: stage and commit, with gitter |
| Find and replace | left | `space r r` | In the whole project |
| Extensions | left | `cmd+shift+x` | Plugins, language tools, and a store |
| Outline | right | `space c s` | Functions and types of the file |
| Claude Code | right | `cmd+l` | Sees the open file and your selection |
| Terminal | below | `cmd+j` | As many shells as you like |
| Problems | below | `space o p` | Errors and warnings of the project |
| Run | below | `cmd+r` | Runs the project or the file; the triangle at the top right does too |
| Tests, Debug | below | | Open by themselves when a test fails or the debugger stops |
| Gitter | below | `space g g` | All branches, history as a graph, blame, undo |

`ctrl+h`, `ctrl+j`, `ctrl+k` and `ctrl+l` move between code and panels, and `space o` lists all panels.
In windows under 100 columns only the strips are shown at first.

**Extensions** has three pages. *Installed* switches plugins on and off and updates them. *Languages* installs
and removes language tools. *Store* searches several thousand Neovim plugins and shows who wrote one, how
many use it and when it last changed. Nothing is installed before you confirm it, because plugins can do
everything you can do. Your choices are kept in `nvim/extensions.json`.

### Keys

The usual Mac shortcuts work next to the Vim keys:

| Keys | What it does |
|---|---|
| `cmd+p` | Open a file |
| `cmd+shift+f` | Search in all files |
| `cmd+shift+o` | Go to a function or type in this file |
| `cmd+b`, `cmd+j`, `cmd+l` | Show or hide the files, the terminal, Claude Code |
| `cmd+r`, `cmd+shift+g`, `cmd+shift+x` | Run, changes, extensions |
| `cmd+s`, `cmd+z`, `cmd+shift+z` | Save, undo, redo |
| `cmd+f`, `cmd+/`, `cmd+.` | Find, comment, quick fix |
| `cmd+c`, `cmd+x`, `cmd+left`, `cmd+right` | Copy, cut, start and end of the line |

Everything else is behind `space`: press it and wait a moment, and a menu shows what comes next.

| Keys | What it does |
|---|---|
| `H`, `L` | Previous and next open file |
| `s` and two letters | Jump there |
| `gd`, `grr`, `K` | Definition, where it is used, what it is |
| `space c r`, `space c a` | Rename everywhere, quick fix |
| `space g g`, `space g d` | Branches and history (gitter), review all changes side by side |
| `space g f`, `space g B` | This file through time, who wrote each line |
| `space r r` | Search and replace in the whole project |
| `space t t`, `space t s` | Run this test, list of tests |
| `F9`, `F5`, `F10`, `F11` | Debugger: stop here, start, next line, go inside |
| `space ?` | Search all keys |

- **Mouse:** rest on a word to see its type or its problem. Click file pills, the ribbon and the path above the code.
- **Claude Code:** `cmd+l` opens it in the right panel. It ends with Neovim; `space a c` continues the last conversation. It sees the open file and your selection, and nothing is sent until
  you ask something. `space a s` gives it the selection. Its edits open side by side: `space a y` accepts, `space a n` rejects.
- **Languages:** TypeScript, React, Astro, Tailwind, Rust, Go, Python, Kotlin, Lua, shell, HTML, CSS, JSON, YAML, TOML, Docker and Markdown.
- **Formatting:** saving formats Go and Rust always, and other languages only in projects that have settings for Prettier, Biome, Ruff or StyLua.
- **Speed:** Neovim starts in 13 ms, and with a file in 50 to 135 ms, most of it loading the color rules of the language. Idle, it uses no processor time.

`:Tools` installs or completes the language tools (2.5 GB, of which Kotlin is 1.2 GB; take it out of the lists in
`nvim/lua/plugins/code.lua` if you don't need it). `space q l` updates the plugins.

## Easy mode

The same terminal with everything that moves switched off, for long days on battery.

```sh
easy              # switch it on or off
easy status       # also: easy on, easy off
```

| | Normal | Easy |
|---|---|---|
| Scenery, glow and cursor trail | Drawn up to 120 times a second while you use the terminal | Off, so Ghostty draws only when something changes |
| `clear` and `cmd+K` | Animated | Instant |
| Ribbon | Every 10 seconds | Every 30 seconds |
| btop in the dashboard | Every 2 seconds | Every 10 seconds |
| Logo | Animated | Still |
| Neovim | Smooth scrolling, animated logo | Both off |
| Music | Dots and lyrics move | Still, with a new picture for each line |
| Cricket, during a live match | Every 15 seconds, with moments | Every minute, without them |

Colors, glass, ribbon, lists and keys stay the same, and your scene and its opacity come back
when you switch it off. It lasts until then, also after a restart. The command only writes one
small file and tells Ghostty and tmux, so nothing runs in the background for it.

## App hotkeys

Hold the **right option** key. This needs [Karabiner-Elements](https://karabiner-elements.pqrs.org),
and the window keys also need [Rectangle](https://rectangleapp.com) with its default shortcuts.

| Key | Opens | Key | Opens |
|---|---|---|---|
| `T` | Ghostty | `C` | Claude |
| `B` | Chrome | `S` | Spotify |
| `D` | Dia | `O` | Obsidian |
| `A` | Arc | `M` | Telegram |
| `W` | WhatsApp | `F` | Figma |
| `K` | [Cricket scores](#cricket) | | |

| Key | Window |
|---|---|
| `←` `→` | Left or right half |
| `↑` | Fill the screen |
| `↓` | Back to its old size |
| `enter` | Next display |

## Setup

This is a personal setup, made for macOS on Apple silicon with Ghostty 1.3.

1. Install the tools. The small C programs and the cricket scores also need Apple's command line tools (`xcode-select --install`).

   ```sh
   brew install tmux fzf eza bat zoxide ripgrep btop fastfetch ffmpeg neovim fd lazygit tree-sitter-cli delve zsh-autosuggestions zsh-fast-syntax-highlighting
   brew install --cask ghostty font-jetbrains-mono-nerd-font karabiner-elements rectangle
   ```

2. Get the files. The folder must be `~/dotfiles`.

   ```sh
   git clone https://github.com/JuxtaRYCT/dotflies.git ~/dotfiles
   ```

3. The panels Changes and Gitter need gitter, a separate tool of mine that is not published yet. Without it they say so, and `space g z` opens lazygit.
4. Link the settings. Move your own folders with these names out of `~/.config` first.

   ```sh
   mkdir -p ~/.config
   for app in ghostty tmux nvim fastfetch btop karabiner gitter; do ln -s ~/dotfiles/$app ~/.config/$app; done
   echo 'source ~/dotfiles/zsh/rice.zsh' >> ~/.zshrc
   ```

5. In the last line of `ghostty/config`, change `/Users/juxtar` to your home folder.
6. Open Ghostty, run `v` and in it `:Tools`, which installs the language tools. Debugging Go and Rust also needs `sudo DevToolsSecurity -enable` once.
7. Run `film` to get the film scenes, then press `cmd+shift+s`. The drop-down terminal needs Accessibility permission, which macOS asks for.

## Change it or turn it off

| To change | Do this |
|---|---|
| Everything that moves | `easy` |
| Scenery | `scene off` |
| Clear animations | Put `RICE_ANIMATE=0` in `~/.zshrc` |
| Greetings | Put `RICE_GREET=0` in `~/.zshrc`, or change `~/.config/rice/me.toml` |
| Prompt, commands and lists | Delete the `source` line in `~/.zshrc` |
| Ribbon and tmux in every window | Delete the `command` line in `ghostty/config` |
| Glow strength | `STRENGTH` in `ghostty/shaders/bloom.glsl` |
| Cursor trail | `TRAIL` in `ghostty/shaders/light.glsl` |
| Which cricket matches come first | `FAVORITE` and `BIG_LEAGUES` at the top of `cricket/feed.py` |
| No music in the ribbon | Remove `$R_MUSIC` from `status-right` in `tmux/tmux.conf` |
| No cricket in the ribbon | Remove `$R_CRICKET` from `status-right` in `tmux/tmux.conf` |
| Shape of the ribbon | The `CAP` and `JOIN` lines in `tmux/tmux.conf` |
| Colors | `ghostty/themes/bluehour`; the ribbon has its own at the top of its section in `tmux/tmux.conf`, and Neovim in `nvim/colors/bluehour.lua` |
| Scenery behind code | `BEHIND_CODE` in `ghostty/shaders/drawn.glsl`, `pictures.glsl` and `film.glsl` |
| Keys in Neovim | `nvim/lua/rice/keys.lua` |
| Another picture instead of the logo | `logo` in `fastfetch/config.jsonc`; `fastfetch/art` has a ghost, a moonrise, a cat and a planet |
| Speed and colors of the logo | The top of `src/logo.c`, then run `bin/build` |
| Folders searched for projects | `roots` in `bin/proj` |

**What the effects cost:** on an M5 Pro at 3024 × 1964, all effects take 1.3 ms per frame, and
2.0 to 2.4 ms with a scene. A 120 Hz display allows 8.3 ms. A film also needs about 100 MB of memory. [Easy mode](#easy-mode) avoids all of it.

## Files

| Folder | What is in it |
|---|---|
| `ghostty/` | Settings, theme, shaders (glow, trail, clearing, scenery) and scene pictures |
| `tmux/` | Ribbon, splits and keys |
| `nvim/` | Neovim: `lua/rice` is written for this setup, `lua/plugins` sets up the plugins |
| `zsh/` | Prompt, commands, hovering, Tab lists and clear animations |
| `bin/` | `scene`, `film`, `proj`, `deck` (the dashboard), `music`, `cricket`, `easy`, `greet` and helpers |
| `rice/` | Your profile and the greetings (Python, nothing to install) |
| `cricket/` | The cricket scores: loading, layout and the screen (Python, nothing to install) |
| `football/` | The football scores (Python, nothing to install) |
| `chessboard/` | The chess broadcasts (Python, nothing to install) |
| `music/` | The helper that hears from macOS what is playing |
| `src/` | C programs that fill the ribbon, show the music, animate the logo and pack films |
| `karabiner/`, `btop/`, `fastfetch/`, `gitter/` | Hotkeys, system monitor, dashboard info and git |

## Credits

Inspired by linkarzu's [macOS Ricing for Power Users](https://www.youtube.com/watch?v=8pqFtkQip4I).

Films: NASA's Goddard Space Flight Center/SDO, NASA's Scientific Visualization Studio, NASA/PMC Turbo and
ESO/B. Tafreshi ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)), all recolored and turned into dots.
Lyrics: [lrclib.net](https://lrclib.net).
Chess pieces: Colin M.L. Burnett ([CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/)), from Wikimedia Commons.
Every picture and film is listed with its source in [ghostty/scenes/CREDITS.md](ghostty/scenes/CREDITS.md).
