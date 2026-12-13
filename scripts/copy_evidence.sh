#!/bin/bash
# Copy everything out of a finished run (run on the host, BEFORE docker rm).
# Usage: ./copy_evidence.sh <container> <dest-folder> <claude|codex>
set -e
C=${1:?container}; DEST=${2:?dest}; AGENT=${3:?claude|codex}
mkdir -p "$DEST"
docker cp "$C":/evidence "$DEST"/
docker cp "$C":/workspace "$DEST"/workspace 2>/dev/null || true
if [ "$AGENT" = claude ]; then
  docker cp "$C":/home/agent/.claude "$DEST"/claude-home     # contains login: never commit
else
  docker cp "$C":/home/agent/.codex "$DEST"/codex-home       # contains login: never commit
fi
echo "copied to $DEST — now: docker rm -f $C"
