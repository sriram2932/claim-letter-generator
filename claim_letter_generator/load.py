"""Loading project details and CSV figures.

The loaders are strict on purpose. A missing column, a duplicated
reference or an amount nobody can parse stops the run with the row
number named, instead of quietly producing a wrong letter.
"""

from __future__ import annotations

import csv
import json
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .models import ClaimItem, Project, Variation, money

VARIATION_STATUSES = ("approved", "proposed", "rejected")


def parse_money(raw: str, where: str) -> Decimal:
    """Parse an amount written the way spreadsheets write amounts.

    Accepts 1234.50, 1,234.50, $1,234.50, SGD 1,234.50, -1,234.50 and
    the accounting form (1,234.50) for a negative.
    """
    text = str(raw).strip()
    if not text:
        raise ValueError(f"{where}: amount is blank")
    negative = False
    if text.startswith("(") and text.endswith(")"):
        negative = True
        text = text[1:-1].strip()
    for prefix in ("SGD", "S$", "$"):
        if text.upper().startswith(prefix):
            text = text[len(prefix):].strip()
            break
    text = text.replace(",", "").replace(" ", "")
    try:
        value = Decimal(text)
    except InvalidOperation:
        raise ValueError(f"{where}: cannot read amount {raw!r}") from None
    if negative:
        value = -value
    return money(value)


def _parse_date(raw: str, where: str) -> date:
    try:
        return date.fromisoformat(str(raw).strip())
    except ValueError:
        raise ValueError(f"{where}: date {raw!r} is not YYYY-MM-DD") from None


def load_project(path: str | Path) -> Project:
    """Load the contract details from a JSON file."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("project file must hold one JSON object")

    required = [
        "project_name", "contract_ref", "contract_sum", "employer",
        "contractor", "sender_name", "sender_title", "sender_company",
        "recipient_name", "recipient_title", "recipient_company",
        "letter_date",
    ]
    missing = [key for key in required if key not in data]
    if missing:
        raise ValueError(f"project file is missing: {', '.join(missing)}")

    def amount(key: str, default: str = "0") -> Decimal:
        return parse_money(str(data.get(key, default)), f"project field {key}")

    period_end = data.get("period_end")
    return Project(
        project_name=str(data["project_name"]),
        contract_ref=str(data["contract_ref"]),
        contract_sum=amount("contract_sum"),
        employer=str(data["employer"]),
        contractor=str(data["contractor"]),
        sender_name=str(data["sender_name"]),
        sender_title=str(data["sender_title"]),
        sender_company=str(data["sender_company"]),
        recipient_name=str(data["recipient_name"]),
        recipient_title=str(data["recipient_title"]),
        recipient_company=str(data["recipient_company"]),
        letter_date=_parse_date(str(data["letter_date"]), "project field letter_date"),
        claim_no=int(data.get("claim_no", 1)),
        period_end=_parse_date(str(period_end), "project field period_end") if period_end else None,
        approved_variations=amount("approved_variations"),
        retention_percent=Decimal(str(data.get("retention_percent", "5"))),
        retention_cap_percent=Decimal(str(data.get("retention_cap_percent", "5"))),
        previous_retention_held=amount("previous_retention_held"),
        advance_recovery_this_period=amount("advance_recovery_this_period"),
        other_deductions_this_period=amount("other_deductions_this_period"),
        other_deductions_note=str(data.get("other_deductions_note", "")),
        gst_percent=Decimal(str(data.get("gst_percent", "9"))),
        payment_terms_days=int(data.get("payment_terms_days", 30)),
        contract_clause=str(data.get("contract_clause", "")),
    )


def _read_rows(path: str | Path, required: list[str]) -> list[tuple[int, dict]]:
    with Path(path).open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise ValueError(f"{path}: file is empty")
        headers = [name.strip().lower() for name in reader.fieldnames if name]
        missing = [name for name in required if name not in headers]
        if missing:
            raise ValueError(f"{path}: missing columns: {', '.join(missing)}")
        rows = []
        for line_no, raw_row in enumerate(reader, start=2):
            row = {
                (key or "").strip().lower(): (value or "").strip()
                for key, value in raw_row.items()
                if key
            }
            if not any(row.values()):
                continue
            rows.append((line_no, row))
    if not rows:
        raise ValueError(f"{path}: no data rows")
    return rows


def load_claim_items(path: str | Path) -> list[ClaimItem]:
    """Load progress claim items from CSV.

    Columns: ref, description, contract_amount, previous_certified,
    cumulative_certified.
    """
    rows = _read_rows(
        path,
        ["ref", "description", "contract_amount",
         "previous_certified", "cumulative_certified"],
    )
    items: list[ClaimItem] = []
    seen: set[str] = set()
    for line_no, row in rows:
        where = f"{path} row {line_no}"
        ref = row["ref"]
        if not ref:
            raise ValueError(f"{where}: ref is blank")
        if ref in seen:
            raise ValueError(f"{where}: ref {ref!r} appears twice")
        seen.add(ref)
        if not row["description"]:
            raise ValueError(f"{where}: description is blank")
        items.append(
            ClaimItem(
                ref=ref,
                description=row["description"],
                contract_amount=parse_money(row["contract_amount"], where),
                previous_certified=parse_money(row["previous_certified"], where),
                cumulative_certified=parse_money(row["cumulative_certified"], where),
            )
        )
    return items


def load_variations(path: str | Path) -> list[Variation]:
    """Load variation orders from CSV.

    Columns: ref, description, amount, status. Optional:
    instruction_ref, date_instructed. Status is approved, proposed or
    rejected. A negative amount is an omission.
    """
    rows = _read_rows(path, ["ref", "description", "amount", "status"])
    variations: list[Variation] = []
    seen: set[str] = set()
    for line_no, row in rows:
        where = f"{path} row {line_no}"
        ref = row["ref"]
        if not ref:
            raise ValueError(f"{where}: ref is blank")
        if ref in seen:
            raise ValueError(f"{where}: ref {ref!r} appears twice")
        seen.add(ref)
        status = row["status"].lower()
        if status not in VARIATION_STATUSES:
            raise ValueError(
                f"{where}: status {row['status']!r} is not one of "
                f"{', '.join(VARIATION_STATUSES)}"
            )
        instructed = row.get("date_instructed", "")
        variations.append(
            Variation(
                ref=ref,
                description=row["description"],
                amount=parse_money(row["amount"], where),
                status=status,
                instruction_ref=row.get("instruction_ref", ""),
                date_instructed=_parse_date(instructed, where) if instructed else None,
            )
        )
    return variations
