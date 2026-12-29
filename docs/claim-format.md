# Claim format

A claim states: *technique T, under conditions C, has effect E, supported by evidence of tier X, as
of date D.* This document defines how a claim is written down, how it is versioned, and how configs
cite it. How claims are added and kept current is in [maintenance.md](maintenance.md).

## Storage

The registry is a git repository. Each claim is one YAML file:

```
claims/<topic>/<id>.yaml
vocab/model-families.yaml
vocab/model-pages.yaml
vocab/task-families.yaml
```

`vocab/` holds the controlled lists that conditions may use. A value outside the vocabulary is a
validation error; adding a value is an ordinary change.

## Fields

The real claim `claims/long-context/long-context-query-at-end.yaml`, annotated:

```yaml
id: long-context-query-at-end     # stable, kebab-case, never reused, never renamed
version: 1.0.0                    # this claim's own version (see "Versioning")
title: Placing long documents first and the query last improves response quality on long inputs
status: active                    # active | superseded | withdrawn

technique:
  summary: >
    With large inputs (20k+ tokens), put the long documents near the top of the prompt, above the
    query, instructions and examples, so the query comes last.
  example: |                      # optional, a minimal concrete instance
    <documents>...</documents>
    Analyze the annual report and competitor analysis. Identify strategic advantages.

conditions:                       # where the claim holds; see "Conditions"
  model_family: [claude]
  model_versions: any             # any | unspecified | range | list | map (see "Conditions")
  task_family: [unspecified]      # values from vocab/task-families.yaml
  reasoning: unspecified          # enabled | disabled | any | unspecified  (thinking / reasoning models)
  tool_use: unspecified           # required | none | any | unspecified
  context_size: long              # short | long | any | unspecified  (long = over ~20k tokens)

effect:
  direction: helps                # helps | hurts | no_effect | mixed
  outcome: response quality, especially with complex multidocument inputs
  magnitude: up to 30 percent in Anthropic's tests   # free text, or null

evidence:                         # one or more items; see "Evidence"
  - tier: asserted
    source: https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices
    retrieved: 2026-10-25
    quote: >-                     # the exact sentence(s) the claim rests on
      Queries at the end can improve response quality by up to 30 percent in tests, ...

as_of: 2026-10-25                 # date the claim was last checked against its evidence
review_by: 2027-04-25             # after this date the claim shows as stale

relations:                        # links to other claims, by id
  contradicts: []                 # see "Contradictions"
  refines: []                     # this claim is a narrower case of the listed one
  superseded_by: null

history:                          # one line per version, newest first
  - 1.0.0 2026-10-25 created
```

### Derived fields

These are computed by the tooling, never written by hand:

- **tier** of the claim: observed if any of its evidence items is, otherwise asserted.
- **stale**: true when today is past `review_by`. `validate` warns about each stale claim
  (the exit code is unaffected) and `applies` ends the claim's line with `stale`.

## Conditions

Conditions are what make a claim precise. Rules:

- `any` means the claim is meant to hold everywhere in that dimension.
- `model_family` is either a vendor family (`claude`, `gpt`, `openai-o`, `gemini`, …) or one line
  within it (`claude-opus`, `claude-sonnet`, …) when the source names a specific line. Version
  numbers are shared across Claude lines, but not every line has every version (there is an Opus
  4.8 and no Sonnet 4.8), so a claim about "Claude Opus 4.5" uses `claude-opus`, not `claude`.
- `model_versions` is `any`, `unspecified`, a range such as `">=4.6"` or `"<4"`, or a list of exact
  versions such as `["4.5", "4.6"]`. Ranges compare against the ordered version list in
  `vocab/model-families.yaml` and match only versions listed there for that family or line.
  When `model_family` lists several families (typical for a study that tested many models),
  `model_versions` is a map from each family to its own value, e.g.
  `{claude-sonnet: ["3.5"], gpt: ["4o"]}`. A YAML comment names the exact models tested.
- Family `other` holds models outside the vocabulary; its versions are free text.
- `unspecified` means the source did not say. It is different from `any`: an asserted claim from a
  doc that never mentions task type gets `task_family: [unspecified]`, not `[any]`.
- A claim never becomes "deprecated". When a technique stops working on newer models, the existing
  claim's conditions are narrowed (e.g. `model_versions: "<4"`) and a new claim records the new
  behaviour (`direction: no_effect` or `hurts` for `">=4"`).

## Evidence

Every claim needs at least one evidence item. What each tier requires:

| Tier | Required fields | Meaning |
|---|---|---|
| asserted | `source`, `retrieved`, `quote` | A vendor's own documentation says so. |
| observed | `source`, `retrieved`, `reported_by`, `config`, `model`, `outcome`, `quote` | A practitioner or study reports it, showing the setup they used and what happened. |

An observed item without a config is not accepted: "it works for me" with nothing to reproduce is
not evidence.

### Source snapshots

`sources/` holds a plain-text snapshot of every page an evidence item cites, one file per URL,
named from its host and path (`https://example.com/docs/a` becomes `example.com_docs_a.txt`). The
first lines give the URL and the date the text was captured. The text is the page with tags
replaced by spaces and whitespace collapsed, split into one sentence per line and wrapped at 100
characters, so a re-save of an unchanged page gives an identical file.

`python3 -m claimreg check-quotes --save-sources` writes the snapshot of every page it fetched; an
unchanged page keeps its file and date. Without the flag nothing under `sources/` is written. When
a quote is missing and its page has a snapshot, `check-quotes` prints a unified diff between the
snapshot and the current page, so you see whether the advice changed or the sentence only
moved; without a snapshot it says so.

## Contradictions

Contradictory claims coexist. If source A says a technique helps and source B says it does not, the
registry holds two claims, each with its own evidence, linked by `contradicts`. Tools that cite one
of them always show the other.

Two claims contradict when they describe the same technique and outcome, at least one model
version falls under both (same family or line, and an overlapping version), and they give
different effect directions. Otherwise they are separate claims with separate conditions:

- Results on different versions of the same family are not a contradiction. A study finding no
  effect on GPT-4o does not contradict one finding an effect on GPT-4; the technique may have
  stopped working.
- Different vendors giving opposite advice for their own models (Google: always use examples;
  OpenAI: try reasoning models without examples first) is not a contradiction either.
- When one source states a rule and an exception to it ("this helps, except on model X"), the
  exception is its own claim with `refines` pointing at the general one. Where both match a
  setup, the narrower claim applies.

## Versioning

Each claim has its own semantic version. The kind of change decides the bump:

| Change | Bump | Notifies pinned configs? |
|---|---|---|
| Effect `direction` changes | major | yes, as breaking |
| Conditions narrowed (a setup that matched before no longer matches) | major | yes, as breaking |
| Tier goes down (evidence removed) | major | yes, as breaking |
| Status becomes `superseded` or `withdrawn` | major | yes, as breaking |
| New evidence at the same or a higher tier | minor | yes, informational |
| Conditions widened | minor | yes, informational |
| A new claim links to this one as `contradicts` or `refines` | minor | yes, informational |
| `magnitude` refined without changing direction | minor | yes, informational |
| Wording, typos, fixed links, `as_of` / `review_by` dates | patch | no |

The bump is chosen by hand; no tool checks it.

## Citing claims from a config

A config (CLAUDE.md, AGENTS.md, a system prompt) cites a claim with an HTML comment on the line it
depends on, pinned to a major version:

```markdown
Put the documents first and the question last. <!-- claim: long-context-query-at-end@1 -->
```

A lock file next to the config, `claims.lock`, records what the config was built against:

```yaml
registry: 2026-10-25
claims:
  long-context-query-at-end: 1.0.0
```

A config is up to date when every cited claim's current version has the same major number as its
pin and is not withdrawn. A minor or major change produces an update notice explaining what changed,
with the evidence. Major changes are flagged as breaking.

### Tooling

`python3 -m claimreg check-config <config> [--lock PATH] [--write-lock] [-v]` reads every
`<!-- claim: <id>@<major> -->` comment in the config and prints one line per citation, with its
file and line:

- `unknown`: no claim has that id. A problem.
- `major mismatch`: the claim's current major differs from the pin. The line gives the current
  version, followed by the `history` lines since the pinned major. A problem.
- `withdrawn`, or `superseded by <id>`: the claim is no longer followed. A problem.
- `stale`: the claim is past `review_by`. A warning only, as in `validate`.
- `contradicted by <id>`: an active claim lists this one in `contradicts`. Shown for information.
- `ok`: none of the above; printed only with `-v`.

`--write-lock` writes `claims.lock` next to the config (or at `--lock`), with every cited claim at
its current version. `registry` is the day
the lock was written, unless the registry has date tags. Without the flag, an existing lock is
compared with the registry: each cited claim whose version moved prints `changed <id> <old> ->
<new>` and the `history` lines since the locked version. A major change is a problem; a minor or
patch change is informational, as is a claim in the lock but no longer cited, or cited but not in
the lock. The command exits 1 when any problem is found.

## Finding the claims that apply to a model

`python3 -m claimreg applies --model <family or line> --version <v> [--context-size short|long] [--reasoning enabled|disabled] [--tool-use required|none]`
lists the claims that apply to one model, sorted by id, with each claim's effect direction and the
conditions the user still has to check (task family, reasoning, tool use and input size, each
unless its option is given). A claim applies when:

- its status is `active` (superseded and withdrawn claims are no longer followed);
- one of its `model_family` entries is the given family or line, or the parent family of the given
  line (a claim on `claude` covers `claude-sonnet`; a claim on `claude-opus` covers only Opus);
- the version, or an earlier one whose advice carries over to it (see "Advice for new versions"),
  falls within that entry's `model_versions` (`any` and `unspecified` match every
  version; `unspecified` is shown as a condition to check);
- with `--context-size`, its `context_size` is that size, `any` or `unspecified`;
- with `--task-family` (repeatable), its `task_family` includes `any`, `unspecified` or one of
  the given families. Task family is then no longer shown as a condition to check;
- with `--reasoning enabled|disabled`, its `reasoning` is that value, `any` or `unspecified`
  (`enabled` means extended or adaptive thinking is on, `disabled` that it is off);
- with `--tool-use required|none`, its `tool_use` is that value, `any` or `unspecified`
  (`required` means the prompt gives the model tools, `none` that it gives none).
  Each of these two options also removes its condition from the ones to check.

The family must be in `vocab/model-families.yaml`, the version must be listed there or be newer
than every listed one, and each task family must be in `vocab/task-families.yaml` (other than `any`
and `unspecified`); anything else is an error.

### Advice for new versions

A new model version starts with the advice of the one before it, instead of with none. A claim that
covers only the earlier version is listed with `carried-over-from=<that version>`: nobody has stated
it for the newer model.

- **Version not in the vocabulary yet:** when it is newer than every listed version, it gets the
  advice of the newest one, and `applies` and `audit` print a warning.
- **Version in the vocabulary:** its family's `inherits` entry names the earlier version and, under
  `except`, the claims that the new model's own guide makes wrong or replaces. Without an entry,
  only the claims that cover the version apply.

A claim confirmed for the new version gets it added to `model_versions` and loses the mark.

## Finding new models

`python3 -m claimreg check-models` reads the vendors' model pages in `vocab/model-pages.yaml` and
prints every model name that file does not list as seen. It exits 1 when it finds one, or when a
page cannot be read or has no model names. The weekly workflow runs it and opens an issue.

## Auditing a prompt

`python3 -m claimreg audit <prompt-file> --model <family or line> --version <v>
[--context-size short|long] [--task-family F ...] [--reasoning enabled|disabled]
[--tool-use required|none] [--judge opus] [--json]` checks one prompt
against the claims that apply to the model (selected as in `applies`). It is the way a prompt
gets its first citations: the tool proposes them, rather than the author writing them by hand.

A judge model reads the prompt and, for each claim, answers one question: does the prompt use
the technique? The answer is `uses` (with a verbatim quote from the prompt), `does_not_use` or
`not_relevant`, plus a short reason. The judge sees each claim's technique summary and example,
not its title or effect, and does not say whether using it is good or bad; the tool derives
that from `effect.direction`:

| direction | uses | does_not_use |
|---|---|---|
| `helps` | follows | missed opportunity |
| `hurts` | problem | follows (avoids it) |
| `no_effect`, `mixed` | informational | nothing to report |

The verdicts are a model's judgment, not a measurement: they are advice, and the command exits 0
whenever the audit ran, whatever it found. Each quote the judge gives is checked against the
prompt file with the same normalization `check-quotes` uses; a `uses` verdict whose quote is not
in the prompt (or is under 8 characters) is reported as unverified, not as a finding. A claim the
judge left out is reported as unjudged.

The output lists problems, missed opportunities, what the prompt follows and informational
findings, each with the claim's id, title, the judge's reason, the quote, and the conditions
still to check (as in `applies`). Then come the counts of not relevant, unverified and unjudged
claims, the citation lines (`<!-- claim: id@major -->`) for every claim the prompt verifiably
uses and that helps, and a summary naming the model that answered. `--json` prints the same as
JSON.

The judge is `claude -p` (Claude Code in headless mode), called once for all claims with
`--model <judge>`, where `--judge` is a moving alias such as `opus`; a value that looks like a
pinned version (`claude-opus-5-5`) is an error. The summary names the model that answered. It
runs with no tools, in safe mode (no CLAUDE.md, skills, plugins, hooks or MCP servers), from an
empty temporary directory. The prompt under audit is passed inside `<audited_prompt>` tags and
the judge is told it is data, not instructions. If the CLI is missing, fails or answers with
something that cannot be parsed, the command exits 2.

## Examples in the registry

- **Scoped to one model line and version:** `claims/instructions/aggressive-tool-language-overtriggers.yaml`
  (emphatic tool instructions overtrigger on Claude Opus 4.5 and 4.6 only).
- **A rule and its exception:** `claims/reasoning/self-check-instruction-over-verifies-opus-5.yaml`
  refines `self-check-instruction-catches-errors.yaml` (verification instructions help, except on
  Claude Opus 5).
- **Many models from one study:** `claims/reasoning/cot-no-gain-non-symbolic-tasks.yaml` (map form
  of `model_versions`).
