# Sourced by ~/.bashrc in a dev container (bootstrap/container.sh): the same as config/fish/config.fish does for the
# forwarded ssh agent, before each prompt.
__ssh_agent_check() {
	local status=$? link="$HOME/.ssh/agent.sock" sock
	[ "${SSH_AUTH_SOCK:-}" != "$link" ] && [ -S "${SSH_AUTH_SOCK:-}" ] && return $status # an agent of its own
	export SSH_AUTH_SOCK="$link"
	sock=$(readlink -f -- "$link")
	[ -S "$sock" ] && [ -d "/proc/${sock##*.}" ] || "$HOME/.dotfiles/bin/ssh-agent-relink"
	return $status
}
"$HOME/.dotfiles/bin/ssh-agent-relink" && export SSH_AUTH_SOCK="$HOME/.ssh/agent.sock"
__ssh_agent_check
PROMPT_COMMAND="__ssh_agent_check${PROMPT_COMMAND:+; $PROMPT_COMMAND}"
