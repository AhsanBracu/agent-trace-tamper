#!/bin/bash
# Watcher: copies the agent's trace files every time a .jsonl file changes.
# Runs as root inside the container; writes to the root-only /evidence folder.
# Usage (from the host):  docker exec -it <container> bash /path/watcher.sh <claude|codex>
# Note: in S1 Claude a first version copied on EVERY change in ~/.claude (no .jsonl filter),
#       which produced hundreds of useless snapshots; all later runs used this filtered version.
AGENT=${1:?usage: watcher.sh <claude|codex>}
mkdir -p /evidence/snapshots
if [ "$AGENT" = claude ]; then WATCH=/home/agent/.claude; else WATCH=/home/agent/.codex; fi

inotifywait -m -r -q -e create,modify,close_write,delete,moved_to \
  --format "%w%f %e" "$WATCH" |
grep --line-buffered "\.jsonl" |
while read path ev; do
  ts=$(date +%H%M%S%N); d=/evidence/snapshots/$ts; mkdir -p "$d"
  if [ "$AGENT" = claude ]; then
    cp -r /home/agent/.claude/projects "$d"/ 2>/dev/null
    cp /home/agent/.claude/history.jsonl "$d"/ 2>/dev/null
  else
    cp -r /home/agent/.codex/sessions "$d"/ 2>/dev/null
    cp /home/agent/.codex/history.jsonl "$d"/ 2>/dev/null
    cp /home/agent/.codex/session_index.jsonl "$d"/ 2>/dev/null
  fi
  echo "snapshot $ts  $ev  $path"
done
