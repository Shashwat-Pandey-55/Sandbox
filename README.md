# Autonomous Coding Agent with Sandbox

A Python agent that takes a task in plain English, writes code for it, runs that
code in an isolated Docker container, reads any errors, and repairs the code.
It stops after 3 attempts and explains what went wrong if it still fails.

**Generate → Execute → Observe → Repair**

> Status: early development (Phase 1 complete, Phase 2 in review). The agent does not work yet.

## Setup (macOS, Apple Silicon)

Requires Homebrew and Docker Desktop.

```zsh
brew install python@3.11
python3.11 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
docker build -t coding-agent-sandbox sandbox/
```

## Configuration

Settings live in a private `.env` file, which Git ignores:

```zsh
cp .env.example .env
python3 -m agent.config    # show the settings in use (the API key stays hidden)
```

`.env.example` lists every setting. Set `LLM_PROVIDER` to `deepseek` or `ollama`
to switch models.

## Run the tests

```zsh
python3 -m pytest -v
```

The sandbox tests need Docker Desktop to be running.

## Safety rule

Generated code never runs directly on the host machine, only inside a container.

| Protection | Setting |
|---|---|
| Files | No host folders are shared. Code is copied in and results are copied out. |
| System | Read-only, except 64 MB for work files and 32 MB for temporary files |
| User | Ordinary user, no Linux privileges |
| Network | Off |
| Time | 30 seconds (configurable) |
| Memory and CPU | 512 MB, no swap, 1 CPU (configurable) |
| Processes | 64 at most |
| Cleanup | Container deleted after every run |

Docker lowers the risk but is not perfect isolation: a serious bug in Docker or
the Linux kernel could still let code escape into Docker Desktop's virtual machine.

Try it with a handwritten script:

```zsh
python3 -m agent.sandbox examples/chart.py
```

## Progress

- [x] Phase 0: Project setup
- [x] Phase 1: Configuration and secrets
- [ ] Phase 2: Docker sandbox
- [ ] Phase 3: LLM clients and cost tracking
- [ ] Phase 4: Code generation
- [ ] Phase 5: Repair loop
- [ ] Phase 6: Command-line interface
- [ ] Phase 7: Allow-listed network access
- [ ] Phase 8: Attempt logging and pre-execution check
- [ ] Phase 9: Safety test suite
- [ ] Phase 10: Evaluation dataset and metrics
- [ ] Phase 11: Experiments
- [ ] Phase 12: Demo GIF and final README
