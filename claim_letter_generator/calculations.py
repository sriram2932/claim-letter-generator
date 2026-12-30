"""The arithmetic behind the letters, and the checks on it.

Everything here is plain and auditable. If a figure in the letter looks
wrong, this file is where it came from.
"""

from __future__ import annotations

from decimal import Decimal

from .models import (
    ClaimItem,
    Issue,
    ProgressSummary,
    Project,
    Variation,
    VariationSummary,
    money,
)

ZERO = Decimal("0.00")


def summarise_progress(project: Project, items: list[ClaimItem]) -> ProgressSummary:
    """Total a progress claim and work out the amount payable.

    Retention is held on the cumulative certified value, capped at the
    cap percent of the contract sum. Only the movement in retention
    this period is deducted, because last period already deducted its
    share. GST is charged on the amount due after deductions.
    """
    issues: list[Issue] = []

    for item in items:
        if item.contract_amount < 0:
            issues.append(Issue("error", f"{item.ref}: contract amount is negative"))
        if item.previous_certified < 0 or item.cumulative_certified < 0:
            issues.append(Issue("error", f"{item.ref}: certified value is negative"))
        if item.cumulative_certified < item.previous_certified:
            issues.append(
                Issue(
                    "error",
                    f"{item.ref}: cumulative certified is less than previous "
                    "certified, so this period would be negative. If work was "
                    "remeasured downwards, say so in the letter instead of "
                    "letting it slip through.",
                )
            )
        if item.cumulative_certified > item.contract_amount:
            issues.append(
                Issue(
                    "warning",
                    f"{item.ref}: certified value is over the contract amount "
                    f"for this section ({item.percent_complete} percent). "
                    "Check for a variation that has not been added.",
                )
            )

    contract_total = money(sum((i.contract_amount for i in items), ZERO))
    previous_total = money(sum((i.previous_certified for i in items), ZERO))
    cumulative_total = money(sum((i.cumulative_certified for i in items), ZERO))
    current_total = money(cumulative_total - previous_total)

    if contract_total != project.contract_sum:
        issues.append(
            Issue(
                "warning",
                "the bill sections add up to a different figure from the "
                "contract sum in the project file. The letter uses the "
                "project file for the contract sum and the CSV for the "
                "certified values.",
            )
        )

    retention_held = min(
        money(cumulative_total * project.retention_percent / Decimal("100")),
        project.retention_cap,
    )
    retention_this_period = money(retention_held - project.previous_retention_held)
    if retention_this_period < 0:
        issues.append(
            Issue(
                "warning",
                "retention held has gone down since last period, so this "
                "period releases retention. That is right at the cap or "
                "after a release date, and wrong almost everywhere else.",
            )
        )

    amount_due = money(
        current_total
        - retention_this_period
        - project.advance_recovery_this_period
        - project.other_deductions_this_period
    )
    if amount_due < 0:
        issues.append(
            Issue(
                "warning",
                "deductions are bigger than the value of work this period, "
                "so the amount due is negative.",
            )
        )
    gst_amount = money(amount_due * project.gst_percent / Decimal("100"))
    amount_payable = money(amount_due + gst_amount)

    revised = project.revised_contract_sum
    percent_complete = (
        (cumulative_total / revised * Decimal("100")).quantize(Decimal("0.01"))
        if revised
        else Decimal("0")
    )

    return ProgressSummary(
        contract_total=contract_total,
        previous_total=previous_total,
        cumulative_total=cumulative_total,
        current_total=current_total,
        retention_held=retention_held,
        retention_this_period=retention_this_period,
        amount_due_before_gst=amount_due,
        gst_amount=gst_amount,
        amount_payable=amount_payable,
        percent_complete=percent_complete,
        issues=issues,
    )


def summarise_variations(
    project: Project, variations: list[Variation]
) -> VariationSummary:
    """Total variations by status and work out the revised contract sum.

    Only approved variations change the contract sum. Proposed ones are
    shown so the reader can see what approval would do to the sum.
    Rejected ones are listed for the record and change nothing.
    """
    issues: list[Issue] = []

    def total(status: str) -> Decimal:
        return money(sum((v.amount for v in variations if v.status == status), ZERO))

    approved_total = total("approved")
    proposed_total = total("proposed")
    rejected_total = total("rejected")

    if project.approved_variations and approved_total != project.approved_variations:
        issues.append(
            Issue(
                "warning",
                "approved variations in the CSV do not match the approved "
                "variations figure in the project file. The letter uses "
                "the CSV, because it lists each variation by name.",
            )
        )
    for variation in variations:
        if variation.status == "approved" and not variation.instruction_ref:
            issues.append(
                Issue(
                    "warning",
                    f"{variation.ref}: approved but no instruction reference. "
                    "An approved variation with nothing to point at is hard "
                    "to defend at final account.",
                )
            )
        if variation.amount == 0:
            issues.append(
                Issue("warning", f"{variation.ref}: amount is zero")
            )

    revised = money(project.contract_sum + approved_total)
    return VariationSummary(
        approved_total=approved_total,
        proposed_total=proposed_total,
        rejected_total=rejected_total,
        revised_contract_sum=revised,
        sum_if_proposed_approved=money(revised + proposed_total),
        approved_count=sum(1 for v in variations if v.status == "approved"),
        proposed_count=sum(1 for v in variations if v.status == "proposed"),
        rejected_count=sum(1 for v in variations if v.status == "rejected"),
        issues=issues,
    )
