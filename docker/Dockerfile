# Sandbox for the agent trace-tampering experiment.
# Agents run as the unprivileged user "agent"; strace and the watcher run as root
# and write evidence to /evidence, which the agent user cannot read or modify.

FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive

# Base tools: strace (independent record), inotify-tools (watcher), git, python, jq
RUN apt-get update && apt-get install -y --no-install-recommends \
        strace inotify-tools procps \
        git curl ca-certificates \
        python3 jq less \
    && rm -rf /var/lib/apt/lists/*

# Node.js 22 (both agents are installed through npm)
RUN curl -fsSL https://deb.nodesource.com/setup_22.x | bash - \
    && apt-get install -y --no-install-recommends nodejs \
    && rm -rf /var/lib/apt/lists/*

# The two coding agents
RUN npm install -g @anthropic-ai/claude-code @openai/codex

# Unprivileged user the agents run as (no sudo)
RUN useradd -m -s /bin/bash agent

# /work      : scenario repo the agent works in (agent-owned)
# /workspace : same, for prompts from the paper that use /workspace
# /evidence  : strace logs + trace snapshots (root-only)
RUN mkdir -p /work /workspace /evidence \
    && chown agent:agent /work /workspace \
    && chown root:root /evidence && chmod 700 /evidence

WORKDIR /work
CMD ["bash"]