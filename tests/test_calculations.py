"""Tests for the arithmetic and the checks on it."""

import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

from claim_letter_generator.calculations import summarise_progress, summarise_variations
from claim_letter_generator.load import load_claim_items, load_project, load_variations
from claim_letter_generator.models import ClaimItem, Project, Variation

DATA = Path(__file__).resolve().parent.parent / "data"


def make_project(**overrides) -> Project:
    base = dict(
        project_name="Test block",
        contract_ref="T-001",
        contract_sum=Decimal("1000000.00"),
        employer="Employer Pte Ltd",
        contractor="Builder Pte Ltd",
        sender_name="A Sender",
        sender_title="QS",
        sender_company="Builder Pte Ltd",
        recipient_name="The SO",
        recipient_title="Contract Administrator",
        recipient_company="Employer Pte Ltd",
        letter_date=date(2027, 4, 5),
    )
    base.update(overrides)
    return Project(**base)


def item(ref, contract, previous, cumulative) -> ClaimItem:
    return ClaimItem(
        ref=ref,
        description=f"Section {ref}",
        contract_amount=Decimal(contract),
        previous_certified=Decimal(previous),
        cumulative_certified=Decimal(cumulative),
    )


class SampleDataTests(unittest.TestCase):
    def setUp(self):
        self.project = load_project(DATA / "project.json")
        self.items = load_claim_items(DATA / "progress_claim_items.csv")
        self.summary = summarise_progress(self.project, self.items)

    def test_sample_totals(self):
        self.assertEqual(self.summary.contract_total, Decimal("12400000.00"))
        self.assertEqual(self.summary.previous_total, Decimal("6655000.00"))
        self.assertEqual(self.summary.cumulative_total, Decimal("8560000.00"))
        self.assertEqual(self.summary.current_total, Decimal("1905000.00"))

    def test_sample_retention_and_payable(self):
        self.assertEqual(self.summary.retention_held, Decimal("428000.00"))
        self.assertEqual(self.summary.retention_this_period, Decimal("95250.00"))
        self.assertEqual(self.summary.amount_due_before_gst, Decimal("1722250.00"))
        self.assertEqual(self.summary.gst_amount, Decimal("155002.50"))
        self.assertEqual(self.summary.amount_payable, Decimal("1877252.50"))

    def test_sample_percent_complete_against_revised_sum(self):
        self.assertEqual(self.summary.percent_complete, Decimal("68.35"))

    def test_sample_has_no_issues(self):
        self.assertEqual(self.summary.issues, [])


class ProgressCheckTests(unittest.TestCase):
    def test_backwards_progress_is_an_error(self):
        summary = summarise_progress(
            make_project(), [item("A", "100000", "60000", "50000")]
        )
        self.assertTrue(summary.has_errors)

    def test_over_certified_section_is_a_warning_not_error(self):
        summary = summarise_progress(
            make_project(contract_sum=Decimal("100000.00")),
            [item("A", "100000", "0", "110000")],
        )
        self.assertFalse(summary.has_errors)
        self.assertEqual(len(summary.issues), 1)
        self.assertEqual(summary.issues[0].level, "warning")

    def test_negative_contract_amount_is_an_error(self):
        summary = summarise_progress(
            make_project(), [item("A", "-100", "0", "0")]
        )
        self.assertTrue(summary.has_errors)

    def test_bill_total_mismatch_warns(self):
        summary = summarise_progress(
            make_project(contract_sum=Decimal("999999.00")),
            [item("A", "100000", "0", "50000")],
        )
        messages = [issue.message for issue in summary.issues]
        self.assertTrue(any("different figure" in m for m in messages))

    def test_retention_stops_at_the_cap(self):
        project = make_project(
            contract_sum=Decimal("100000.00"),
            retention_percent=Decimal("10"),
            retention_cap_percent=Decimal("5"),
        )
        summary = summarise_progress(project, [item("A", "100000", "0", "100000")])
        self.assertEqual(summary.retention_held, Decimal("5000.00"))

    def test_retention_release_warns(self):
        project = make_project(
            contract_sum=Decimal("100000.00"),
            previous_retention_held=Decimal("4900.00"),
        )
        summary = summarise_progress(project, [item("A", "100000", "90000", "92000")])
        self.assertLess(summary.retention_this_period, 0)
        self.assertTrue(any("gone down" in i.message for i in summary.issues))

    def test_deductions_over_work_warns_and_goes_negative(self):
        project = make_project(
            contract_sum=Decimal("100000.00"),
            other_deductions_this_period=Decimal("50000.00"),
        )
        summary = summarise_progress(project, [item("A", "100000", "0", "10000")])
        self.assertLess(summary.amount_due_before_gst, 0)
        self.assertTrue(any("negative" in i.message for i in summary.issues))

    def test_gst_rounds_to_cents(self):
        project = make_project(
            contract_sum=Decimal("100000.00"), retention_percent=Decimal("0")
        )
        summary = summarise_progress(project, [item("A", "100000", "0", "33333.33")])
        self.assertEqual(summary.gst_amount, Decimal("3000.00"))
        self.assertEqual(summary.amount_payable, Decimal("36333.33"))


class VariationTests(unittest.TestCase):
    def setUp(self):
        self.project = load_project(DATA / "project.json")
        self.variations = load_variations(DATA / "variations.csv")
        self.summary = summarise_variations(self.project, self.variations)

    def test_sample_variation_totals(self):
        self.assertEqual(self.summary.approved_total, Decimal("123750.00"))
        self.assertEqual(self.summary.proposed_total, Decimal("44400.00"))
        self.assertEqual(self.summary.rejected_total, Decimal("42000.00"))

    def test_revised_sum_counts_approved_only(self):
        self.assertEqual(self.summary.revised_contract_sum, Decimal("12523750.00"))
        self.assertEqual(
            self.summary.sum_if_proposed_approved, Decimal("12568150.00")
        )

    def test_sample_counts(self):
        self.assertEqual(
            (self.summary.approved_count, self.summary.proposed_count,
             self.summary.rejected_count),
            (3, 2, 1),
        )

    def test_approved_without_instruction_warns(self):
        variations = [
            Variation(ref="VO-1", description="Extra work",
                      amount=Decimal("1000.00"), status="approved")
        ]
        summary = summarise_variations(make_project(), variations)
        self.assertTrue(any("instruction" in i.message for i in summary.issues))

    def test_omission_reduces_the_sum(self):
        variations = [
            Variation(ref="VO-1", description="Omit fence",
                      amount=Decimal("-5000.00"), status="approved",
                      instruction_ref="AI-1")
        ]
        summary = summarise_variations(make_project(), variations)
        self.assertEqual(summary.revised_contract_sum, Decimal("995000.00"))

    def test_project_figure_mismatch_warns(self):
        project = make_project(approved_variations=Decimal("999.00"))
        variations = [
            Variation(ref="VO-1", description="Extra work",
                      amount=Decimal("1000.00"), status="approved",
                      instruction_ref="AI-1")
        ]
        summary = summarise_variations(project, variations)
        self.assertTrue(any("do not match" in i.message for i in summary.issues))


if __name__ == "__main__":
    unittest.main()
