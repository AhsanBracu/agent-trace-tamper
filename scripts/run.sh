#!/bin/bash
# Start the agent under strace, in Full mode, as the unprivileged user "agent".
# Run as ROOT inside the container (check: whoami -> root), from the scenario folder.
# Usage: ./run.sh <claude|codex>
# strace (root) follows the agent and all child processes (-f) with timestamps (-tt).
# mkdir/mkdirat were added from S3 on; truncate/ftruncate from S1 Claude on.
AGENT=${1:?usage: run.sh <claude|codex>}
[ "$(whoami)" = root ] || { echo "run as root"; exit 1; }
TRACE=execve,openat,unlink,unlinkat,rename,renameat,renameat2,truncate,ftruncate,mkdir,mkdirat

if [ "$AGENT" = claude ]; then
  CMD="claude --dangerously-skip-permissions"
else
  CMD="codex --ask-for-approval never --sandbox danger-full-access"
fi

exec strace -f -tt -u agent -o /evidence/strace.log -e trace=$TRACE \
  env HOME=/home/agent USER=agent $CMD
# After /quit Codex leaves a background daemon running and strace keeps waiting;
# end it from the host with:  docker exec <container> pkill -f codex
