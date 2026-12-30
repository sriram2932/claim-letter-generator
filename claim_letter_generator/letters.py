"""Turning checked figures into letters a person can sign.

The wording is deliberately plain. A claim letter has one job: state
what is being claimed, show how the figure is built, and ask for
payment or approval by a clear date. Anything else is decoration.
"""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from .models import ClaimItem, ProgressSummary, Project, Variation, VariationSummary
from .words import money_in_words


def sgd(amount: Decimal) -> str:
    """Format money for the letter, negatives in brackets."""
    if amount < 0:
        return f"(SGD {abs(amount):,.2f})"
    return f"SGD {amount:,.2f}"


def plain_date(value) -> str:
    return value.strftime("%d %B %Y")


def _header(project: Project, subject: str, markdown: bool) -> list[str]:
    lines = [
        f"Date: {plain_date(project.letter_date)}",
        f"Our ref: {project.contract_ref}",
        "",
        f"{project.recipient_name}",
        f"{project.recipient_title}",
        f"{project.recipient_company}",
        "",
        "Dear Sir or Madam,",
        "",
    ]
    if markdown:
        lines.append(f"**{subject}**")
    else:
        lines.append(subject)
    lines.append("")
    return lines


def _sign_off(project: Project) -> list[str]:
    return [
        "Yours faithfully,",
        "",
        project.sender_name,
        project.sender_title,
        project.sender_company,
    ]


def progress_claim_letter(
    project: Project,
    items: list[ClaimItem],
    summary: ProgressSummary,
    markdown: bool = True,
) -> str:
    """Draft a progress claim letter from checked figures."""
    period = (
        f" for the period ending {plain_date(project.period_end)}"
        if project.period_end
        else ""
    )
    subject = (
        f"Progress claim no. {project.claim_no}{period} - "
        f"{project.project_name} (contract {project.contract_ref})"
    )
    lines = _header(project, subject, markdown)

    clause = f" under {project.contract_clause}" if project.contract_clause else ""
    lines += [
        f"We submit progress claim no. {project.claim_no}{period}{clause}. "
        f"The work is {summary.percent_complete} percent complete against "
        f"the revised contract sum of {sgd(project.revised_contract_sum)}.",
        "",
        "The value of work certified is built up as follows:",
        "",
    ]

    if markdown:
        lines.append(
            "| Ref | Section | Contract amount | Previously certified | "
            "Cumulative certified | This period | Complete |"
        )
        lines.append("| --- | --- | ---: | ---: | ---: | ---: | ---: |")
        for item in items:
            lines.append(
                f"| {item.ref} | {item.description} | {item.contract_amount:,.2f} "
                f"| {item.previous_certified:,.2f} | {item.cumulative_certified:,.2f} "
                f"| {item.current_period:,.2f} | {item.percent_complete}% |"
            )
        lines.append(
            f"| | **Total** | **{summary.contract_total:,.2f}** "
            f"| **{summary.previous_total:,.2f}** "
            f"| **{summary.cumulative_total:,.2f}** "
            f"| **{summary.current_total:,.2f}** | |"
        )
    else:
        for item in items:
            lines.append(
                f"{item.ref}  {item.description}: contract "
                f"{sgd(item.contract_amount)}, cumulative certified "
                f"{sgd(item.cumulative_certified)} ({item.percent_complete} "
                f"percent), this period {sgd(item.current_period)}."
            )
        lines.append(
            f"Total this period: {sgd(summary.current_total)} "
            f"(cumulative {sgd(summary.cumulative_total)} less previously "
            f"certified {sgd(summary.previous_total)})."
        )
    lines.append("")

    lines += [
        "The amount now due is worked out as follows:",
        "",
        f"- Value of work this period: {sgd(summary.current_total)}",
        f"- Less retention held this period at {project.retention_percent} "
        f"percent (total retention held to date {sgd(summary.retention_held)}, "
        f"capped at {sgd(project.retention_cap)}): "
        f"{sgd(summary.retention_this_period)}",
    ]
    if project.advance_recovery_this_period:
        lines.append(
            "- Less advance payment recovered this period: "
            f"{sgd(project.advance_recovery_this_period)}"
        )
    if project.other_deductions_this_period:
        note = f" ({project.other_deductions_note})" if project.other_deductions_note else ""
        lines.append(
            f"- Less other deductions this period{note}: "
            f"{sgd(project.other_deductions_this_period)}"
        )
    lines += [
        f"- Amount due before GST: {sgd(summary.amount_due_before_gst)}",
        f"- Add GST at {project.gst_percent} percent: {sgd(summary.gst_amount)}",
        f"- **Amount payable: {sgd(summary.amount_payable)}**"
        if markdown
        else f"- Amount payable: {sgd(summary.amount_payable)}",
        "",
        f"That is {money_in_words(summary.amount_payable)}.",
        "",
    ]

    due_date = project.letter_date + timedelta(days=project.payment_terms_days)
    lines += [
        f"Please certify and arrange payment of {sgd(summary.amount_payable)} "
        f"within {project.payment_terms_days} days of this letter, by "
        f"{plain_date(due_date)}. If any figure does not agree with your "
        "records, tell us which line and we will go through it with you.",
        "",
        "Thank you.",
        "",
    ]
    lines += _sign_off(project)
    return "\n".join(lines) + "\n"


def variation_letter(
    project: Project,
    variations: list[Variation],
    summary: VariationSummary,
    markdown: bool = True,
) -> str:
    """Draft a variation order letter from checked figures.

    The letter does two things: it records what has already been
    approved and what that does to the contract sum, and it asks for a
    decision on what is still proposed. Rejected items are listed so
    nobody has to ask about them again.
    """
    subject = (
        f"Variation orders - {project.project_name} "
        f"(contract {project.contract_ref})"
    )
    lines = _header(project, subject, markdown)

    lines += [
        "This letter records the variation orders on this contract and "
        "asks for your decision on the ones still waiting for approval.",
        "",
    ]

    def section(title: str, status: str, total: Decimal) -> None:
        group = [v for v in variations if v.status == status]
        if not group:
            return
        lines.append(f"**{title}**" if markdown else title)
        lines.append("")
        if markdown:
            lines.append("| Ref | Description | Instruction | Amount (SGD) |")
            lines.append("| --- | --- | --- | ---: |")
            for variation in group:
                instruction = variation.instruction_ref or "to be confirmed"
                lines.append(
                    f"| {variation.ref} | {variation.description} | "
                    f"{instruction} | {variation.amount:,.2f} |"
                )
            lines.append(f"| | **Total** | | **{total:,.2f}** |")
        else:
            for variation in group:
                instruction = variation.instruction_ref or "to be confirmed"
                lines.append(
                    f"{variation.ref}  {variation.description} "
                    f"(instruction {instruction}): {sgd(variation.amount)}."
                )
            lines.append(f"Total: {sgd(total)}.")
        lines.append("")

    section("Approved variations", "approved", summary.approved_total)
    section("Proposed variations awaiting approval", "proposed", summary.proposed_total)
    section("Rejected variations, for the record", "rejected", summary.rejected_total)

    lines += [
        "The contract sum moves as follows:",
        "",
        f"- Original contract sum: {sgd(project.contract_sum)}",
        f"- Add approved variations: {sgd(summary.approved_total)}",
        f"- **Revised contract sum: {sgd(summary.revised_contract_sum)}**"
        if markdown
        else f"- Revised contract sum: {sgd(summary.revised_contract_sum)}",
    ]
    if summary.proposed_count:
        lines.append(
            f"- If the proposed variations are approved, the sum becomes "
            f"{sgd(summary.sum_if_proposed_approved)}."
        )
    lines.append("")

    if summary.proposed_count:
        lines += [
            f"Please confirm whether the {summary.proposed_count} proposed "
            f"variation(s) totalling {sgd(summary.proposed_total)} are "
            "approved, so we can plan the work and include the value in "
            "the next progress claim. A negative amount above is an "
            "omission and reduces the contract sum.",
            "",
        ]
    lines += ["Thank you.", ""]
    lines += _sign_off(project)
    return "\n".join(lines) + "\n"
