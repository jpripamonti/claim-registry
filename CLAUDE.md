# claim-registry

- Design docs: `docs/claim-format.md` (claim fields, versioning, how configs cite claims) and
  `docs/maintenance.md` (adding claims, new models, lost quotes). Keep code consistent with them; change the doc first.
- Registry data: `claims/<topic>/<id>.yaml` (seed claims, every quote checked against its live
  source) and `vocab/` (allowed model versions and task
  families, and the vendor models already seen).
- Tool: `claimreg/` (Python, needs only PyYAML). Run from the repo root:
  - `python3 -m claimreg validate` checks every claim against the format rules and vocab, and warns about stale claims.
  - `python3 -m claimreg check-quotes [ids]` fetches each source and confirms its quote is there.
    `--save-sources` refreshes the page snapshots in `sources/`; a missing quote shows a diff against its snapshot.
  - `python3 -m claimreg check-models` lists models on the vendors' pages that `vocab/model-pages.yaml` has not seen.
  - `python3 -m claimreg applies --model claude-sonnet --version 5.5 [--context-size long] [--task-family F] [--reasoning enabled|disabled] [--tool-use required|none]` lists the active claims that apply to that model.
    A version newer than the registry gets the newest one's advice, with a warning.
  - `python3 -m claimreg audit prompt.md --model claude-sonnet --version 5.5 [--reasoning ...] [--tool-use ...] [--judge opus] [--json]`
    asks a judge model (`claude -p`) which applicable techniques the prompt uses, checks its quotes
    against the prompt, and prints problems, missed opportunities and citation lines. Calls the
    real CLI; tests use a fake judge.
  - `python3 -m claimreg check-config CLAUDE.md [--write-lock]` checks the claims a config cites
    (`<!-- claim: id@major -->`) and compares them with its `claims.lock`.
  - Tests: `python3 -m pytest -q` (offline; quote tests use fake pages).
- CI (`.github/workflows/`) runs tests and validation on every push, and `quote-check.yml` checks
  quotes and new models weekly, with one issue for each while it fails. It then pings
  Healthchecks.io (secret `HEALTHCHECKS_URL_QUOTE_CHECK`; without it, nothing happens).
- Before committing claim changes, run `validate` and `check-quotes <changed ids>`; before committing
  code changes, run the tests.
- The `auditar-prompt` skill (`~/.claude/skills/auditar-prompt/SKILL.md`, in another repo) runs
  `applies`, `audit` and `check-config` and explains their output. When their options or report
  change, update it too.
- When auditing a project against the claims, check each condition (model, version, input size)
  against measured values, not limits or estimates from the code.
