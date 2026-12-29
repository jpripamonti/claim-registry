# claim-registry

Prompting advice for language models, kept as small claims that say which model versions they hold
for and quote the source they come from. It is used to check the prompts my projects send to
models, mostly through the `auditar-prompt` skill.

## What a claim is

*Technique T, under conditions C (model, version, task, reasoning, tool use, input size), has effect
E, according to source S, as of date D.* When a technique stops working on newer models, the claim's
conditions change; claims that disagree are both kept, linked to each other.

Evidence is either **asserted** (the vendor's documentation says so) or **observed** (a study or a
practitioner reports it, with the setup used). Nothing here is measured by this project.

## What it does

- Lists the advice that applies to a model and version. A new version starts with the advice of the
  previous one, marked as not confirmed.
- Audits a prompt against that advice, with a model as judge.
- Warns a project when advice it relies on has changed.
- Every week, checks that each quote is still on its page and looks for new models, and opens an
  issue when something needs attention.

Commands are in [CLAUDE.md](CLAUDE.md), the format in [docs/claim-format.md](docs/claim-format.md),
and how to keep it current in [docs/maintenance.md](docs/maintenance.md).
