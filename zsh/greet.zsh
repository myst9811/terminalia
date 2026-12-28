# A short hello above the prompt when you come back after a break; bin/greet picks it.
# Every prompt writes the time to ~/.local/state/rice/seen, which all terminals share.
# A new shell compares it with now, using builtins only, and starts Python only when
# you were away long enough. RICE_GREET=0 in ~/.zshrc turns it off.
zmodload zsh/datetime zsh/system zsh/sched
autoload -Uz add-zsh-hook
typeset -g _greet_dir=${XDG_STATE_HOME:-$HOME/.local/state}/rice
typeset -g _greet_bin=${${(%):-%x}:A:h:h}/bin/greet
typeset -g _greet_fd= _greet_checked=0 _greet_prompt=
typeset -gi _greet_pid=0
[[ -d $_greet_dir ]] || mkdir -p $_greet_dir

_greet_stop() {
  [[ -n $_greet_fd ]] || return 0
  zle -F $_greet_fd 2>/dev/null
  exec {_greet_fd}<&-
  _greet_fd=
  (( _greet_pid )) && kill $_greet_pid 2>/dev/null
  _greet_pid=0
}

# bin/greet has answered. The prompt is already drawn, so the lines go on top of it for this
# one command and zle draws it again in place; the next prompt is the usual one.
_greet_done() {
  setopt localoptions extendedglob
  local line text=
  while IFS= read -r -u $1 line; do text+=$line$'\n'; done
  _greet_stop
  [[ -n $text ]] || return 0
  text=${text//\%/%%}                              # literal % in a prompt
  text=${text//(#m)$'\e'\[[0-9;]#m/%{$MATCH%}}     # colors take no room
  _greet_prompt=$PROMPT
  PROMPT=$'\n'$text$PROMPT
  zle reset-prompt
}

_greet_start() {
  local -i now=$EPOCHSECONDS last=0 pause=1800
  local value today then
  if [[ -r $_greet_dir/seen ]]; then value=$(<$_greet_dir/seen); [[ $value == <-> ]] && last=$value; fi
  if [[ -r $_greet_dir/greet-break ]]; then value=$(<$_greet_dir/greet-break); [[ $value == <-> ]] && pause=$value; fi
  (( now - last >= pause )) || return 0
  [[ -n $TMUX && $(tmux display-message -p '#S' 2>/dev/null) == dash ]] && return 0
  local -a args
  if (( last == 0 )); then
    args=(--away 0 --first-today)     # never seen before
  else
    args=(--away $(( now - last )))
    strftime -s today %F $now
    strftime -s then %F $last
    [[ $today != $then ]] && args+=(--first-today)
  fi
  exec {_greet_fd}< <(exec $_greet_bin $args 2>/dev/null)
  _greet_pid=${sysparams[procsubstpid]:-0}
  zle -F $_greet_fd _greet_done
  sched +1 _greet_stop   # no greeting rather than a late one
}

_greet_precmd() {
  [[ -n $_greet_prompt ]] && { PROMPT=$_greet_prompt; _greet_prompt= }
  if (( ! _greet_checked )); then
    _greet_checked=1
    [[ $RICE_GREET == 0 || -n $NVIM || -n $SSH_CONNECTION || ! -t 1 ]] || _greet_start
  fi
  print -r -- $EPOCHSECONDS >| $_greet_dir/seen 2>/dev/null
}
add-zsh-hook precmd _greet_precmd
