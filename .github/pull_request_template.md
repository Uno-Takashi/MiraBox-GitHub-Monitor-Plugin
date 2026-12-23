## What and why

## Checks

- [ ] `uv run pytest -q` (branch coverage at least 90 %; no test reaches github.com or githubstatus.com)
- [ ] `uv run ruff check .` and `uv run ruff format --check .`
- [ ] Pictures regenerated (`scripts/screenshots.py`) if the drawing changed; icons re-exported from `design/final` if they changed
- [ ] `CHANGELOG.md` updated for user-visible changes
- [ ] Still read-only: a new request is in `src/github_monitor/domain/gate.py` and `specs/*/contracts/github.md` together, and it is a GET (or a GraphQL query); no write, no notification marked read
- [ ] The token stays private: not in settings, logs, pictures, error messages or tests' fixtures; private repository names and titles stay hidden by default
- [ ] The Spec Kit documents (`specs/`) still match the code
