"""claimreg command line: `python3 -m claimreg <command>`."""
import argparse
import json
import sys

import yaml
from pathlib import Path

from . import audit as audit_mod
from . import registry
from .applies import (CONTEXT_SIZES, REASONING, TOOL_USE, applicable,
                      carried_over_notice)
from .config_check import (check_citation, compare_lock, lock_text, parse_citations,
                           registry_date)
from .models import check_pages
from .quotes import check_quotes
from .snapshots import SOURCES_DIR, save_snapshot, snapshot_diff
from .validate import stale_claims, validate


def _rel(path, root):
    try:
        return Path(path).relative_to(root)
    except ValueError:
        return path


def cmd_validate(args):
    reg = registry.load(args.root)
    errors = validate(reg)
    for path, msg in errors:
        print(f"{_rel(path, reg.root)}: {msg}")
    stale = stale_claims(reg)
    for claim in stale:
        print(f"{_rel(claim.path, reg.root)}: stale since {claim.data['review_by']}")
    print(f"{len(reg.claims)} claims, {len(errors)} errors, {len(stale)} stale")
    return 1 if errors else 0


def cmd_check_quotes(args):
    reg = registry.load(args.root)
    pages, diffed, bad = {}, set(), 0
    for claim, n, url, status in check_quotes(reg, ids=set(args.ids) or None, pages=pages):
        if status != "ok":
            bad += 1
        if status != "ok" or args.verbose:
            print(f"{status.upper() if status in ('ok', 'missing') else status}  "
                  f"{claim.id} evidence[{n}]  {url}")
        if status == "missing":
            _print_diff(reg.root, url, pages[url], diffed)
    if args.save_sources:
        written = [url for url, page in pages.items()
                   if not isinstance(page, Exception) and save_snapshot(reg.root, url, page)]
        print(f"{len(written)} source snapshots written")
    print(f"{bad} quotes not found")
    return 1 if bad else 0


def _print_diff(root, url, page, diffed):
    """Show how the page changed since its snapshot, once per URL."""
    if url in diffed:
        print("    (page diff shown above)")
        return
    diffed.add(url)
    diff = snapshot_diff(root, url, page)
    if diff is None:
        print(f"    no snapshot of this page in {SOURCES_DIR}/; nothing to compare against")
    elif not diff:
        print("    page text unchanged since its snapshot")
    else:
        for line in diff:
            print("    " + line)


def cmd_applies(args):
    reg = registry.load(args.root)
    try:
        rows = applicable(reg, args.model, args.version, args.context_size, args.task_family,
                          reasoning=args.reasoning, tool_use=args.tool_use)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    width = max((len(c.id) for c, _ in rows), default=0)
    for claim, conds in rows:
        direction = (claim.data.get("effect") or {}).get("direction")
        line = f"{claim.id:<{width}}  {direction:<9}  {' '.join(conds)}"
        print(line.rstrip())
    notice = carried_over_notice(reg, args.model, args.version, rows)
    if notice:
        print(notice)
    given = [f"{args.context_size} context"] if args.context_size else []
    given += [f"reasoning {args.reasoning}"] if args.reasoning else []
    given += [f"tool use {args.tool_use}"] if args.tool_use else []
    print(f"{len(rows)} claims apply to {args.model} {args.version}"
          + "".join(f", {g}" for g in given))
    return 0


def cmd_audit(args):
    reg = registry.load(args.root)
    try:
        text = Path(args.prompt).read_text()
    except OSError as e:
        print(f"error: cannot read {args.prompt}: {e.strerror or e}", file=sys.stderr)
        return 2
    try:
        report = audit_mod.audit(reg, text, args.model, args.version,
                                 audit_mod.claude_judge(args.judge), args.context_size,
                                 args.task_family, reasoning=args.reasoning,
                                 tool_use=args.tool_use)
    except (ValueError, audit_mod.JudgeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    report["prompt"] = args.prompt
    report["judge"]["alias"] = args.judge
    print(json.dumps(report, indent=2, ensure_ascii=False) if args.json
          else "\n".join(audit_mod.format_text(report)))
    return 0


def cmd_check_models(args):
    pages = yaml.safe_load((Path(args.root) / "vocab/model-pages.yaml").read_text())
    new = errors = 0
    for url, ids, error in check_pages(pages):
        if error:
            errors += 1
            print(f"error: {error}  {url}")
        for model in ids:
            new += 1
            print(f"NEW  {model}  {url}")
    print(f"{new} models not in vocab/model-pages.yaml, {errors} pages not read")
    return 1 if new or errors else 0


def _model_args(p):
    p.add_argument("--model", required=True, help="family or line, e.g. claude-sonnet")
    p.add_argument("--version", required=True, help="e.g. 5.5; one newer than any listed gets the newest's advice")
    p.add_argument("--context-size", choices=CONTEXT_SIZES,
                   help="drop claims for the other input size (default: keep all, show the condition)")
    p.add_argument("--task-family", action="append",
                   help="keep only claims for this task family or none in particular (repeatable)")
    p.add_argument("--reasoning", choices=REASONING,
                   help="drop claims for the other setting: extended thinking on or off "
                        "(default: keep all, show the condition)")
    p.add_argument("--tool-use", choices=TOOL_USE,
                   help="drop claims for the other case: tools in use (required) or none "
                        "(default: keep all, show the condition)")


def cmd_check_config(args):
    reg = registry.load(args.root)
    config = Path(args.config)
    lock_path = Path(args.lock) if args.lock else config.parent / "claims.lock"
    citations = parse_citations(config.read_text())
    problems = warnings = 0
    for line, cid, major in citations:
        findings, details, problem = check_citation(reg, cid, major)
        problems += problem
        warnings += any(f.startswith("stale") for f in findings)
        if findings != ["ok"] or args.verbose:
            print(f"{config}:{line}: {cid}@{major}  {'; '.join(findings)}")
            for d in details:
                print("    " + d)
    cited = [cid for _, cid, _ in citations]
    if args.write_lock:
        versions = {cid: reg.claims[cid].data.get("version") for cid in cited if cid in reg.claims}
        date, tagged = registry_date(reg.root)
        lock_path.write_text(lock_text(date, versions, tagged))
        note = "" if tagged else " (registry untagged: dated today)"
        print(f"wrote {lock_path} with {len(versions)} claims{note}")
    elif lock_path.exists():
        for msg, details, problem in compare_lock(reg, yaml.safe_load(lock_path.read_text()), cited):
            problems += problem
            print(msg)
            for d in details:
                print("    " + d)
    print(f"{len(citations)} citations, {problems} problems, {warnings} stale")
    return 1 if problems else 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="claimreg", description="Claim registry tools.")
    p.add_argument("--root", default=".", help="registry checkout (default: current directory)")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("validate", help="check every claim against docs/claim-format.md") \
        .set_defaults(func=cmd_validate)
    q = sub.add_parser("check-quotes", help="fetch each source and confirm its quote is on the page")
    q.add_argument("ids", nargs="*", help="only these claim ids (default: all)")
    q.add_argument("-v", "--verbose", action="store_true", help="also list quotes that were found")
    q.add_argument("--save-sources", action="store_true",
                   help=f"write the plain-text snapshot of each fetched page to {SOURCES_DIR}/")
    q.set_defaults(func=cmd_check_quotes)
    sub.add_parser("check-models", help="list models on the vendors' pages that the registry "
                                        "has not seen").set_defaults(func=cmd_check_models)
    a = sub.add_parser("applies", help="list the active claims that apply to a model and version")
    _model_args(a)
    a.set_defaults(func=cmd_applies)
    u = sub.add_parser("audit", help="ask a judge model which applicable techniques a prompt uses")
    u.add_argument("prompt", help="the prompt or config file to audit")
    _model_args(u)
    u.add_argument("--judge", default=audit_mod.DEFAULT_JUDGE,
                   help="model alias for `claude -p --model` (default: %(default)s)")
    u.add_argument("--json", action="store_true", help="print the report as JSON")
    u.set_defaults(func=cmd_audit)
    k = sub.add_parser("check-config", help="check the claims a config cites, and its claims.lock")
    k.add_argument("config", help="config file citing claims as <!-- claim: id@major -->")
    k.add_argument("--lock", help="lock file (default: claims.lock next to the config)")
    k.add_argument("--write-lock", action="store_true",
                   help="write the lock with every cited claim at its current version")
    k.add_argument("-v", "--verbose", action="store_true", help="also list citations that are ok")
    k.set_defaults(func=cmd_check_config)
    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
