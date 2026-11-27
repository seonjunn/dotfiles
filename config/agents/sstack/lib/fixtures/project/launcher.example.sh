#!/usr/bin/env bash
# Fixture: the line a launcher runs to check a brief before it starts a job. Nothing calls this file.
# The event is {"name", "path", "text"} of the brief; the launcher builds it and pipes it to:
#   python3 ~/.dotfiles/config/agents/sstack/lib/sstack_run.py run launch --layer <project>/rules/layer.json
exit 0
