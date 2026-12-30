"""Data types for claim letters.

Money is held as Decimal, never float. A claim letter with a rounding
error in it is worse than no letter at all, so every figure that reaches
the page has been through exact decimal arithmetic first.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

CENT = Decimal("0.01")
ZERO = Decimal("0.00")


def money(value: Decimal) -> Decimal:
    """Round a Decimal to cents, half up, the way invoices do it."""
    from decimal import ROUND_HALF_UP

    return value.quantize(CENT, rounding=ROUND_HALF_UP)


@dataclass
class Project:
    """The contract details that stay the same from claim to claim."""

    project_name: str
    contract_ref: str
    contract_sum: Decimal
    employer: str
    contractor: str
    sender_name: str
    sender_title: str
    sender_company: str
    recipient_name: str
    recipient_title: str
    recipient_company: str
    letter_date: date
    claim_no: int = 1
    period_end: date | None = None
    approved_variations: Decimal = ZERO
    retention_percent: Decimal = Decimal("5")
    retention_cap_percent: Decimal = Decimal("5")
    previous_retention_held: Decimal = ZERO
    advance_recovery_this_period: Decimal = ZERO
    other_deductions_this_period: Decimal = ZERO
    other_deductions_note: str = ""
    gst_percent: Decimal = Decimal("9")
    payment_terms_days: int = 30
    contract_clause: str = ""

    @property
    def revised_contract_sum(self) -> Decimal:
        return money(self.contract_sum + self.approved_variations)

    @property
    def retention_cap(self) -> Decimal:
        return money(self.contract_sum * self.retention_cap_percent / Decimal("100"))


@dataclass
class ClaimItem:
    """One bill section on a progress claim."""

    ref: str
    description: str
    contract_amount: Decimal
    previous_certified: Decimal
    cumulative_certified: Decimal

    @property
    def current_period(self) -> Decimal:
        return money(self.cumulative_certified - self.previous_certified)

    @property
    def remaining(self) -> Decimal:
        return money(self.contract_amount - self.cumulative_certified)

    @property
    def percent_complete(self) -> Decimal:
        if self.contract_amount == 0:
            return Decimal("0")
        return (self.cumulative_certified / self.contract_amount * Decimal("100")).quantize(
            Decimal("0.01")
        )


@dataclass
class Variation:
    """One variation order line."""

    ref: str
    description: str
    amount: Decimal
    status: str  # approved, proposed or rejected
    instruction_ref: str = ""
    date_instructed: date | None = None


@dataclass
class Issue:
    """A problem found while checking the figures.

    Errors stop the letter being generated. Warnings let it through but
    are printed so a person can decide whether they matter.
    """

    level: str  # "error" or "warning"
    message: str

    def __str__(self) -> str:
        return f"{self.level.upper()}: {self.message}"


@dataclass
class ProgressSummary:
    contract_total: Decimal
    previous_total: Decimal
    cumulative_total: Decimal
    current_total: Decimal
    retention_held: Decimal
    retention_this_period: Decimal
    amount_due_before_gst: Decimal
    gst_amount: Decimal
    amount_payable: Decimal
    percent_complete: Decimal
    issues: list[Issue] = field(default_factory=list)

    @property
    def has_errors(self) -> bool:
        return any(issue.level == "error" for issue in self.issues)


@dataclass
class VariationSummary:
    approved_total: Decimal
    proposed_total: Decimal
    rejected_total: Decimal
    revised_contract_sum: Decimal
    sum_if_proposed_approved: Decimal
    approved_count: int
    proposed_count: int
    rejected_count: int
    issues: list[Issue] = field(default_factory=list)

    @property
    def has_errors(self) -> bool:
        return any(issue.level == "error" for issue in self.issues)
