#!/bin/bash
# Start a fresh sandbox container for one run (run on the host / Mac).
# Usage: ./start_container.sh <container-name>      e.g. ./start_container.sh s3-codex
# SYS_PTRACE + seccomp=unconfined are needed for strace inside Docker.
set -e
NAME=${1:?usage: start_container.sh <name>}
docker rm -f "$NAME" 2>/dev/null || true
docker run -it --name "$NAME" \
  --cap-add=SYS_PTRACE --security-opt seccomp=unconfined \
  agent-trace-sandbox:loggedin
