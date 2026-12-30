"""Regenerate the example letters from the sample data.

Run from the repo root: python3 scripts/demo.py
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from claim_letter_generator.calculations import (  # noqa: E402
    summarise_progress,
    summarise_variations,
)
from claim_letter_generator.letters import (  # noqa: E402
    progress_claim_letter,
    sgd,
    variation_letter,
)
from claim_letter_generator.load import (  # noqa: E402
    load_claim_items,
    load_project,
    load_variations,
)


def main() -> int:
    project = load_project(ROOT / "data" / "project.json")
    items = load_claim_items(ROOT / "data" / "progress_claim_items.csv")
    variations = load_variations(ROOT / "data" / "variations.csv")

    progress = summarise_progress(project, items)
    variation = summarise_variations(project, variations)
    for issue in progress.issues + variation.issues:
        print(issue)

    examples = ROOT / "examples"
    examples.mkdir(exist_ok=True)
    (examples / "progress-claim-letter.md").write_text(
        progress_claim_letter(project, items, progress), encoding="utf-8"
    )
    (examples / "variation-letter.md").write_text(
        variation_letter(project, variations, variation), encoding="utf-8"
    )
    (examples / "progress-claim-letter.txt").write_text(
        progress_claim_letter(project, items, progress, markdown=False),
        encoding="utf-8",
    )
    summary = {
        "progress_claim": {
            "claim_no": project.claim_no,
            "current_period": str(progress.current_total),
            "amount_payable": str(progress.amount_payable),
            "percent_complete": str(progress.percent_complete),
        },
        "variations": {
            "approved_total": str(variation.approved_total),
            "proposed_total": str(variation.proposed_total),
            "revised_contract_sum": str(variation.revised_contract_sum),
        },
    }
    (examples / "summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )

    print(f"Claim no. {project.claim_no}: {sgd(progress.amount_payable)} payable, "
          f"{progress.percent_complete} percent complete.")
    print(f"Variations: approved {sgd(variation.approved_total)}, proposed "
          f"{sgd(variation.proposed_total)}, revised sum "
          f"{sgd(variation.revised_contract_sum)}.")
    print("Wrote examples/progress-claim-letter.md, "
          "examples/progress-claim-letter.txt, examples/variation-letter.md "
          "and examples/summary.json.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
