#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"

echo "[agent-relink]"
if [ ! -d /proc/self ] || ! command -v ssh-agent >/dev/null; then
	echo "SKIP: needs Linux /proc and ssh-agent"
	exit 0
fi
# Throwaway agents and keys with a HOME of their own: never the link or the key of who runs this.
t="$(mktemp -d /tmp/relink.XXXXXX)"
pids=()
trap 'kill -CONT "${pids[@]}" 2>/dev/null; kill "${pids[@]}" 2>/dev/null; rm -rf "$t"' EXIT
export HOME="$t/home" SSH_AGENT_RELINK_TMP="$t/tmp" XDG_CONFIG_HOME="$t/home/.config" XDG_DATA_HOME="$t/home/.local/share"
unset SSH_AUTH_SOCK SSH_CONNECTION SSH_TTY PROMPT_COMMAND
mkdir -p "$HOME/.ssh" "$HOME/.config" "$t/tmp"
ln -s "$ROOT_DIR" "$HOME/.dotfiles"
cp -r config/fish "$HOME/.config/fish" # fish writes its variables there
link="$HOME/.ssh/agent.sock"
ssh-keygen -q -t ed25519 -N "" -f "$t/key"
cp "$(command -v sleep)" "$t/sshd" # a process of that name stands for the login

login() { # login <name> [nokey|nosshd]: a login with a forwarded agent; its socket goes to $sock, its agent to $agent
	local owner
	if [ "${2:-}" = nosshd ]; then sleep 600 & else "$t/sshd" 600 & fi
	owner=$!
	mkdir "$t/tmp/ssh-$1"
	sock="$t/tmp/ssh-$1/agent.$owner"
	login_pid=$owner
	ssh-agent -D -a "$sock" >/dev/null &
	agent=$!
	pids+=("$owner" "$agent")
	for _ in $(seq 50); do [ -S "$sock" ] && break; sleep 0.1; done
	[ "${2:-}" = nokey ] || SSH_AUTH_SOCK=$sock ssh-add -q "$t/key"
	sleep 0.02 # the next socket is newer
}
end() { kill "$1"; wait "$1" 2>/dev/null || true; rm -f "$2"; } # sshd removes the socket of a login that ends
leads() { [ "$(readlink "$link")" = "$1" ] || { echo "FAIL: $2: the link leads to $(readlink "$link"), not $1"; exit 1; }; echo "  ok: $2"; }
relink() { bin/ssh-agent-relink || return 1; }

login older; older=$sock; older_agent=$agent
login newer; newer=$sock; newer_agent=$agent
ln -sfn "$newer" "$link"
relink; leads "$newer" "both logins open: the link stays"

end "$newer_agent" "$newer"
[ ! -S "$link" ] || { echo "FAIL: the link should be dead here"; exit 1; }
relink; leads "$older" "the newest login ended, an older one is open"
SSH_AUTH_SOCK=$link ssh-add -l >/dev/null

login cut; kill "$login_pid" "$agent"; wait "$login_pid" "$agent" 2>/dev/null || true
[ -S "$sock" ] || python3 -c 'import socket, sys; socket.socket(socket.AF_UNIX).bind(sys.argv[1])' "$sock"
cut=$sock # a socket nobody listens on
ln -sfn "$cut" "$link"
relink; leads "$older" "the newest login was cut off and left its socket"

login stuck; kill -STOP "$agent"
ln -sfn "$sock" "$link"
relink; leads "$older" "the link's socket is there and does not answer"

login nokey nokey
ln -sfn "$sock" "$link"
relink; leads "$older" "the link's agent holds no key"

login local nosshd; local_agent=$agent; local_sock=$sock
end "$older_agent" "$older"
rm -rf "$t/tmp/ssh-stuck" "$t/tmp/ssh-nokey"
ln -sfn "$older" "$link"
if relink; then echo "FAIL: found a login where none is open"; exit 1; fi
leads "$older" "no login open: the link stays, and an agent started here is not taken"
end "$local_agent" "$local_sock"

# Shells that were open before the login, as an Orca terminal is.
bash_run() { bash --norc --noprofile -ic ". config/bash/ssh-agent.sh; $1" 2>/dev/null; }
bash_run 'false; eval "$PROMPT_COMMAND"; [ $? = 1 ]' || { echo "FAIL: bash: the prompt loses the exit status"; exit 1; }
login third; third=$sock
bash_run 'ssh-add -l >/dev/null' || { echo "FAIL: bash: no key at the start"; exit 1; }
leads "$third" "bash finds the login when it starts"
ln -sfn "$older" "$link"
bash_run 'ln -sfn '"$older $link"'; ! ssh-add -l >/dev/null 2>&1; eval "$PROMPT_COMMAND"; ssh-add -l >/dev/null' ||
	{ echo "FAIL: bash: no key after the prompt"; exit 1; }
leads "$third" "an open bash finds it before its next prompt"
ln -sfn "$older" "$link"
bash_run 'ln -sfn '"$cut $link"'; eval "$PROMPT_COMMAND"; ssh-add -l >/dev/null' ||
	{ echo "FAIL: bash: a socket left behind is taken for a login"; exit 1; }
leads "$third" "an open bash is not held by a socket left behind"
if command -v fish >/dev/null && [ -d /opt/personal ]; then
	ln -sfn "$older" "$link"
	fish -ic 'ssh-add -l >/dev/null; or exit 1
		ln -sfn '"$older $link"'; ssh-add -l >/dev/null 2>&1; and exit 2
		emit fish_preexec x; ssh-add -l >/dev/null; or exit 3
		ln -sfn '"$cut $link"'; emit fish_preexec x; ssh-add -l >/dev/null; or exit 4' </dev/null >/dev/null 2>&1 ||
		{ echo "FAIL: fish: step $?"; exit 1; }
	leads "$third" "fish: at its start, and in an open one before the next command"
else
	echo "SKIP: fish part, needs fish in a dev container"
fi

echo "PASS agent-relink"
