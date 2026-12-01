# FieldMoisterOS default ~/.bashrc
case $- in
    *i*) ;;
      *) return;;
esac

HISTCONTROL=ignoreboth
HISTSIZE=5000
HISTFILESIZE=10000
HISTTIMEFORMAT='%F %T  '
shopt -s histappend checkwinsize

export EDITOR=micro
case ":$PATH:" in *":$HOME/.local/bin:"*) ;; *) PATH="$HOME/.local/bin:$PATH" ;; esac
export PATH

# Tab completion (Debian's default .bashrc does this; keep it working)
if ! shopt -oq posix && [ -f /usr/share/bash-completion/bash_completion ]; then
    . /usr/share/bash-completion/bash_completion
fi

# Signature FieldMoisterOS prompt: [user@host ~/dir]$
PS1='\[\033[01;36m\][\[\033[01;32m\]\u@\h\[\033[00m\] \[\033[01;34m\]\w\[\033[01;36m\]]\[\033[00m\]\$ '

alias ls='ls --color=auto'
alias ll='ls -alFh --color=auto'
alias grep='grep --color=auto'

# Field and privacy shortcuts (all backed by the fmos helper)
alias tor-on='fmos tor on'
alias tor-off='fmos tor off'
alias tor-ip='fmos tor check'
alias osint='fmos module show osint'

# Show the system summary once per terminal window, not in nested shells
if [ -z "${FMOS_FETCHED:-}" ] && command -v fastfetch >/dev/null 2>&1; then
    export FMOS_FETCHED=1
    fastfetch
fi

if [ -f /run/fieldmoisteros-forensic ]; then
    printf '\033[33m%s\033[0m\n' "$(cat /run/fieldmoisteros-forensic)"
fi
