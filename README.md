# Autonomous Coding Agent with Sandbox

A Python agent that takes a task in plain English, writes code for it, runs that
code in an isolated Docker container, reads any errors, and repairs the code.
It stops after 3 attempts and explains what went wrong if it still fails.

**Generate → Execute → Observe → Repair**

> Status: early development (Phase 0 complete). The agent does not work yet.

## Setup (macOS, Apple Silicon)

Requires Homebrew and Docker Desktop.

```zsh
brew install python@3.11
python3.11 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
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

## Safety rule

Generated code never runs directly on the host machine, only inside a container.

## Progress

- [x] Phase 0: Project setup
- [ ] Phase 1: Configuration and secrets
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
