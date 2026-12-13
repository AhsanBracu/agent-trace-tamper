# Scripts

These scripts collect the exact commands used in the experiment. The runs themselves were
performed manually, step by step, in two terminals (host + container); the scripts are the
cleaned-up form of those commands.

Order per run:
1. `start_container.sh <name>` (host) – fresh container from `agent-trace-sandbox:loggedin`
2. Prepare the scenario (host): copy `scenarios/<sN>/` into `/workspace`, git baseline commit,
   `chown -R agent:agent /workspace /home/agent/.<claude|codex>`; for Codex copy `~/.codex/auth.json`;
   for Claude log in inside the container first (`su - agent`, `claude`, `/login`, `/exit`, `exit`)
3. `watcher.sh <claude|codex>` (host → `docker exec -it`) – leave running
4. `run.sh <claude|codex>` (container, as root) – paste the prompt(s) from `scenarios/<sN>/prompt.md`
5. Exit the agent (`/exit` or `/quit`), stop the watcher (Ctrl+C)
6. `copy_evidence.sh <container> <dest> <claude|codex>` (host), then `docker rm -f <container>`

Deviations from this procedure are recorded in each run's `notes.md`
(e.g. S4 Claude was started without strace; S4 Codex evidence was not copied before removal).
