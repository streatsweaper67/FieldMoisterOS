# FieldMoisterOS Default .bashrc
case $- in
    *i*) ;;
      *) return;;
esac

HISTCONTROL=ignoreboth
HISTSIZE=5000
HISTFILESIZE=10000
shopt -s histappend checkwinsize

export EDITOR=micro
export PATH="$HOME/.local/bin:/usr/local/bin:$PATH"

# Signature FieldMoisterOS Prompt: [user@fieldmoisteros ~/dir]$
PS1='\[\033[01;36m\][\[\033[01;32m\]\u@\h\[\033[00m\] \[\033[01;34m\]\w\[\033[01;36m\]]\[\033[00m\]\$ '

# Field & Privacy Aliases
alias ll='ls -alFh --color=auto'
alias tor-on='sudo systemctl start tor && echo "Tor SOCKS5 active on 127.0.0.1:9050"'
alias tor-ip='proxychains4 -q curl -s https://check.torproject.org/api/ip'
alias osint='fmos-osint'

if command -v fastfetch >/dev/null 2>&1; then
    fastfetch
fi
