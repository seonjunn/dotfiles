#!/usr/bin/env bash
# cxs resume: a thread (or its subagent) whose writer lock another profile's Codex server holds is
# reported, refused without a terminal, and stopped only on "y"; an unrelated held thread or one
# held by the same profile does not block. ccsx is stubbed, so no Codex runs.
set -euo pipefail

echo "[cxs-locks]"
if [ ! -d /proc/self/fd ] || ! command -v script >/dev/null || ! command -v jq >/dev/null; then
	echo "SKIP cxs-locks (needs /proc, script, jq)"
	exit 0
fi

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CXS="$REPO/bin/cxs"
T=$(mktemp -d)
holders=()
cleanup() {
	for h in "${holders[@]}"; do kill "$h" 2>/dev/null || true; done
	rm -rf "$T"
}
trap cleanup EXIT

D="$T/shared/sessions/2026/12/12"
L="$T/shared/thread-writer-locks"
mkdir -p "$D" "$L" "$T/.ccs/codex-instances/otherprof/bin" "$T/stub"
P=aaaaaaaa-0000-0000-0000-000000000001 # parent thread
S=aaaaaaaa-0000-0000-0000-000000000002 # its subagent
U=aaaaaaaa-0000-0000-0000-000000000003 # unrelated; quotes P only in a later line
echo "{\"type\":\"session_meta\",\"payload\":{\"id\":\"$P\"}}" >"$D/rollout-a-$P.jsonl"
echo "{\"type\":\"session_meta\",\"payload\":{\"id\":\"$S\",\"parent_thread_id\":\"$P\"}}" >"$D/rollout-b-$S.jsonl"
printf '%s\n%s\n' "{\"type\":\"session_meta\",\"payload\":{\"id\":\"$U\"}}" "{\"text\":\"\\\"$P\\\"\"}" >"$D/rollout-c-$U.jsonl"
touch "$L/$S.lock" "$L/$U.lock"
# Looks like otherprof's server: its argv names a path under codex-instances/otherprof/.
H="$T/.ccs/codex-instances/otherprof/bin/codex"
printf '#!/usr/bin/env bash\nexec 9<"$1"\nexec -a "$0" sleep 300\n' >"$H"
chmod +x "$H"
printf '#!/bin/sh\necho "STUB ccsx $*"\n' >"$T/stub/ccsx"
chmod +x "$T/stub/ccsx"
export CODEX_SHARED_SESSIONS="$T/shared/sessions" PATH="$T/stub:$PATH"

hold() { "$H" "$1" & holders+=("$!"); sleep 0.3; }
# A killed holder stays a zombie child of this shell until reaped, and kill -0 still succeeds on it.
alive() { [ -r "/proc/$1/stat" ] && [ "$(cut -d' ' -f3 "/proc/$1/stat")" != Z ]; }
fail() { echo "FAIL cxs-locks: $1"; echo "$2"; exit 1; }
run() { CCS_CODEX_PROFILE="$1" bash "$CXS" resume "$2" </dev/null 2>&1; }

hold "$L/$U.lock"
out=$(run me "$P") || fail "unrelated held thread blocked the resume" "$out"
grep -q "STUB ccsx resume --yolo $P" <<<"$out" || fail "resume did not reach ccsx" "$out"
kill "${holders[0]}"

hold "$L/$S.lock"
h="${holders[1]}"
if out=$(run me "$P"); then fail "held subagent did not block a non-tty resume" "$out"; fi
grep -q "pid $h  profile otherprof" <<<"$out" || fail "holder not reported" "$out"

out=$(run otherprof "$P") || fail "same-profile holder blocked the resume" "$out"

out=$(echo n | script -qec "env CCS_CODEX_PROFILE=me bash $CXS resume $P" /dev/null 2>&1) || true
alive "$h" || fail "answer n stopped the holder" "$out"
! grep -q STUB <<<"$out" || fail "answer n still resumed" "$out"

out=$(echo y | script -qec "env CCS_CODEX_PROFILE=me bash $CXS resume $P" /dev/null 2>&1)
grep -q "STUB ccsx resume --yolo $P" <<<"$out" || fail "answer y did not resume" "$out"
sleep 0.3
! alive "$h" || fail "answer y left the holder running" "$out"

# Layout without CODEX_SHARED_SESSIONS, as in the calico container: the profiles' sessions/ link to
# ~/.codex/sessions and each profile keeps its own thread-writer-locks/. The picker must follow
# the links, and a lock in another profile's own directory must still be found.
unset CODEX_SHARED_SESSIONS
C="$T/home"
mkdir -p "$C/.codex/sessions" "$C/.ccs/codex-instances/me/thread-writer-locks" \
	"$C/.ccs/codex-instances/otherprof/thread-writer-locks"
cp "$D"/rollout-*.jsonl "$C/.codex/sessions/"
ln -s "$C/.codex/sessions" "$C/.ccs/codex-instances/me/sessions"
ln -s "$C/.codex/sessions" "$C/.ccs/codex-instances/otherprof/sessions"
touch "$C/.ccs/codex-instances/otherprof/thread-writer-locks/$S.lock"
hold "$C/.ccs/codex-instances/otherprof/thread-writer-locks/$S.lock"
h="${holders[2]}"
out=$(HOME="$C" bash "$CXS" resume -l 2>&1) || fail "picker list failed in the per-profile layout" "$out"
[ "$(grep -c . <<<"$out")" = 3 ] || fail "picker did not follow the sessions links (want 3 threads)" "$out"
if out=$(HOME="$C" CCS_CODEX_PROFILE=me bash "$CXS" resume "$P" </dev/null 2>&1); then
	fail "lock in another profile's own directory did not block" "$out"
fi
grep -q "pid $h  profile otherprof" <<<"$out" || fail "holder in per-profile lock dir not reported" "$out"

echo "PASS cxs-locks"
