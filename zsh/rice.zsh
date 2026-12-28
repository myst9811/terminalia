# Loaded from ~/.zshrc. Parts: history, completion, tools, commands, prompt, plugins.
[[ -o interactive ]] || return
bindkey -e # zsh would switch to Vim keys by itself, because EDITOR is nvim

_rice_cache=${XDG_CACHE_HOME:-$HOME/.cache}/zsh
[[ -d $_rice_cache ]] || mkdir -p $_rice_cache

# ---- History ----
HISTFILE=${HISTFILE:-$HOME/.zsh_history}
HISTSIZE=50000
SAVEHIST=50000
setopt hist_ignore_all_dups hist_ignore_space hist_reduce_blanks inc_append_history

# ---- Completion (full rebuild at most once a day) ----
autoload -Uz compinit
_rice_dump=($_rice_cache/zcompdump(N.mh-24))
if (( $#_rice_dump )); then
  compinit -C -d $_rice_cache/zcompdump
else
  compinit -i -d $_rice_cache/zcompdump && touch $_rice_cache/zcompdump && zcompile $_rice_cache/zcompdump
fi
unset _rice_dump
zstyle ':completion:*' menu select
zstyle ':completion:*' matcher-list 'm:{a-z}={A-Z}'
# Every type gets a readable color; zsh's own defaults include blue on green.
zstyle ':completion:*' list-colors 'di=34' 'tw=34' 'ow=34' 'st=34' 'ln=36' 'or=31' 'ex=32' 'su=32' 'sg=32' \
  'so=35' 'pi=33' 'bd=33' 'cd=33' 'ma=30;45'

# ---- Tools ----
# Save each tool's init script, so starting a shell doesn't run the tool.
_rice_init() {
  local bin=$commands[$1] file=$_rice_cache/$1.zsh
  [[ -n $bin ]] || return
  [[ -s $file && $file -nt ${bin:A} ]] || "$@" > $file
  source $file
}
export FZF_DEFAULT_COMMAND='rg --files --hidden --glob "!.git"'
export FZF_CTRL_T_COMMAND=$FZF_DEFAULT_COMMAND
export FZF_CTRL_T_OPTS='--preview "bat --color=always --style=plain --line-range=:200 {}"'
export FZF_DEFAULT_OPTS='--height=45% --layout=reverse --border=rounded --pointer=❯
  --color=16,fg:7,fg+:15,bg+:0,hl:5,hl+:13,border:8,prompt:5,pointer:5,marker:6,spinner:6,info:8,header:4'
[[ -t 0 ]] && _rice_init fzf --zsh
_rice_init zoxide init zsh
export BAT_THEME=ansi   # follow the terminal palette

# ---- Commands ----
# Pretty versions only when printing to the screen. Scripts, pipes and coding
# agents still get the real ls and cat.
_rice_icons=never
[[ $TERM_PROGRAM == (ghostty|tmux) ]] && _rice_icons=auto

# Runs eza. In Ghostty and tmux the list can also be hovered and clicked.
_rice_eza() { # style, eza arguments...
  local style=$1; shift
  if [[ -t 1 ]] && (( $+functions[_hover_run] )); then
    _hover_run $style eza --hyperlink --color=always --icons=always --group-directories-first "$@"
  else
    # Without a keyboard attached eza waits for names on stdin, so name the folder.
    [[ -t 0 || -n ${(M)@:#[^-]*} ]] || set -- "$@" .
    eza --icons=$_rice_icons --group-directories-first "$@"
  fi
}
function ls {
  # eza has no "sort by time" -t flag, so ls -lt and friends use the real ls.
  if [[ -t 1 ]] && (( ! ${@[(I)-(|[^-]*)t*]} )); then
    _rice_eza ${${${@[(r)-[^-]#l*]}:+rows}:-grid} "$@"
  else
    command ls "$@"
  fi
}
function cat {
  if [[ -t 1 && $# -gt 0 && $1 != -* ]]; then
    bat --paging=never --style=plain "$@"
  else
    command cat "$@"
  fi
}
function ll { _rice_eza rows -l --git "$@" }
function la { _rice_eza rows -la --git "$@" }
function lt { _rice_eza rows --tree --level=2 --git-ignore "$@" }

# ---- Dashboard and projects ----
typeset -U path
path+=(~/dotfiles/bin)
# "dash" alone opens the dashboard. With arguments it is still the system shell.
function dash { if (( $# )); then command dash "$@"; else deck; fi }

# ---- Neovim ----
export EDITOR=nvim VISUAL=nvim
alias v=nvim vim=nvim

# Without a keyboard attached (editors and agents running commands), stop here.
[[ -t 0 ]] || return 0

# ---- Prompt ----
source ${${(%):-%x}:A:h}/prompt.zsh
source ${${(%):-%x}:A:h}/greet.zsh

# ---- Animations and list hovering ----
if [[ $TERM_PROGRAM == (ghostty|tmux) ]]; then
  source ${${(%):-%x}:A:h}/screen.zsh
  source ${${(%):-%x}:A:h}/animate.zsh
  source ${${(%):-%x}:A:h}/hover.zsh
  source ${${(%):-%x}:A:h}/tab.zsh
  # Same commands as the aliases they replace, with hover and click added.
  unalias gs gb 2>/dev/null
  function gs { if [[ -t 1 ]]; then _hover_run git git -c color.status=always -c core.quotepath=false status "$@"; else git status "$@"; fi }
  function gb { if [[ -t 1 ]]; then _hover_run branches git -c color.branch=always branch "$@"; else git branch "$@"; fi }
fi

# ---- Plugins (syntax colors must load last) ----
ZSH_AUTOSUGGEST_MANUAL_REBIND=1
ZSH_AUTOSUGGEST_BUFFER_MAX_SIZE=200
ZSH_AUTOSUGGEST_HIGHLIGHT_STYLE='fg=8'
for _rice_plugin in \
  /opt/homebrew/share/zsh-autosuggestions/zsh-autosuggestions.zsh \
  /opt/homebrew/opt/zsh-fast-syntax-highlighting/share/zsh-fast-syntax-highlighting/fast-syntax-highlighting.plugin.zsh
do
  [[ -r $_rice_plugin ]] && source $_rice_plugin
done
unset _rice_plugin
