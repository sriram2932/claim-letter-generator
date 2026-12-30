"""Command line interface.

Commands:
  progress   draft a progress claim letter
  variation  draft a variation order letter
  check      check the figures without drafting anything
  summary    print the totals as JSON

Exit codes: 0 clean, 1 warnings only, 2 errors or bad input. A letter
is never generated when the figures carry an error.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .calculations import summarise_progress, summarise_variations
from .letters import progress_claim_letter, sgd, variation_letter
from .load import load_claim_items, load_project, load_variations


def _add_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--project", required=True, help="project JSON file")
    parser.add_argument(
        "--type", choices=["progress", "variation"], default="progress",
        help="which letter the figures belong to (default progress)",
    )
    parser.add_argument("--items", help="progress claim items CSV")
    parser.add_argument("--variations", help="variations CSV")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="claim-letter-generator",
        description="Draft progress claim and variation order letters "
        "from CSV figures, after checking the arithmetic.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    for name in ("progress", "variation"):
        cmd = sub.add_parser(name, help=f"draft a {name} letter")
        cmd.add_argument("--project", required=True, help="project JSON file")
        cmd.add_argument(
            "--items" if name == "progress" else "--variations",
            required=True,
            help="figures CSV",
        )
        cmd.add_argument(
            "--format", choices=["markdown", "text"], default="markdown",
            help="letter format (default markdown)",
        )
        cmd.add_argument("--out", help="write the letter to this file")

    check = sub.add_parser("check", help="check figures, draft nothing")
    _add_common(check)

    summary = sub.add_parser("summary", help="print totals as JSON")
    _add_common(summary)
    return parser


def _load(args):
    """Load whichever figures the command needs. Returns (project, data, summary)."""
    project = load_project(args.project)
    kind = getattr(args, "type", None) or args.command
    if kind == "progress":
        if not getattr(args, "items", None):
            raise ValueError("progress figures need --items")
        items = load_claim_items(args.items)
        return project, items, summarise_progress(project, items)
    if not getattr(args, "variations", None):
        raise ValueError("variation figures need --variations")
    variations = load_variations(args.variations)
    return project, variations, summarise_variations(project, variations)


def _report_issues(summary) -> int:
    for issue in summary.issues:
        print(str(issue), file=sys.stderr)
    if summary.has_errors:
        return 2
    return 1 if summary.issues else 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        project, data, summary = _load(args)
    except (ValueError, FileNotFoundError, json.JSONDecodeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    if args.command == "check":
        code = _report_issues(summary)
        if code == 0:
            print("Figures check out. No errors, no warnings.")
        return code

    if args.command == "summary":
        kind = args.type
        if kind == "progress":
            payload = {
                "type": "progress",
                "claim_no": project.claim_no,
                "contract_total": str(summary.contract_total),
                "previous_certified": str(summary.previous_total),
                "cumulative_certified": str(summary.cumulative_total),
                "current_period": str(summary.current_total),
                "retention_held": str(summary.retention_held),
                "retention_this_period": str(summary.retention_this_period),
                "amount_due_before_gst": str(summary.amount_due_before_gst),
                "gst_amount": str(summary.gst_amount),
                "amount_payable": str(summary.amount_payable),
                "percent_complete": str(summary.percent_complete),
                "issues": [str(i) for i in summary.issues],
            }
        else:
            payload = {
                "type": "variation",
                "approved_total": str(summary.approved_total),
                "proposed_total": str(summary.proposed_total),
                "rejected_total": str(summary.rejected_total),
                "revised_contract_sum": str(summary.revised_contract_sum),
                "sum_if_proposed_approved": str(summary.sum_if_proposed_approved),
                "issues": [str(i) for i in summary.issues],
            }
        print(json.dumps(payload, indent=2))
        return _report_issues(summary)

    # Letter commands. Errors stop the letter; warnings are printed and
    # the letter still goes out, because a person may know the reason.
    if summary.has_errors:
        _report_issues(summary)
        print(
            "No letter generated. Fix the errors above and run it again.",
            file=sys.stderr,
        )
        return 2

    markdown = args.format == "markdown"
    if args.command == "progress":
        letter = progress_claim_letter(project, data, summary, markdown=markdown)
        headline = (
            f"Progress claim no. {project.claim_no}: "
            f"{sgd(summary.amount_payable)} payable, "
            f"{summary.percent_complete} percent complete."
        )
    else:
        letter = variation_letter(project, data, summary, markdown=markdown)
        headline = (
            f"Variations: approved {sgd(summary.approved_total)}, "
            f"proposed {sgd(summary.proposed_total)}, revised contract "
            f"sum {sgd(summary.revised_contract_sum)}."
        )

    if args.out:
        Path(args.out).write_text(letter, encoding="utf-8")
        print(f"Wrote {args.out}")
        print(headline)
    else:
        print(letter, end="")
    return _report_issues(summary)


if __name__ == "__main__":
    raise SystemExit(main())
