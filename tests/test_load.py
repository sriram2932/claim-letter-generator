"""Tests for loading and parsing. Bad input must stop the run loudly."""

import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from claim_letter_generator.load import (
    load_claim_items,
    load_project,
    load_variations,
    parse_money,
)


def write_temp(text: str, suffix: str = ".csv") -> Path:
    handle = tempfile.NamedTemporaryFile(
        "w", suffix=suffix, delete=False, encoding="utf-8"
    )
    handle.write(text)
    handle.close()
    return Path(handle.name)


class ParseMoneyTests(unittest.TestCase):
    def test_plain_and_grouped(self):
        self.assertEqual(parse_money("1234.50", "x"), Decimal("1234.50"))
        self.assertEqual(parse_money("1,234.50", "x"), Decimal("1234.50"))

    def test_currency_prefixes(self):
        self.assertEqual(parse_money("$1,234.50", "x"), Decimal("1234.50"))
        self.assertEqual(parse_money("SGD 1,234.50", "x"), Decimal("1234.50"))
        self.assertEqual(parse_money("S$1,234.50", "x"), Decimal("1234.50"))

    def test_negatives_both_forms(self):
        self.assertEqual(parse_money("-1,234.50", "x"), Decimal("-1234.50"))
        self.assertEqual(parse_money("(1,234.50)", "x"), Decimal("-1234.50"))

    def test_blank_and_garbage_raise(self):
        with self.assertRaises(ValueError):
            parse_money("", "row 2")
        with self.assertRaises(ValueError):
            parse_money("about five thousand", "row 2")


class LoadClaimItemsTests(unittest.TestCase):
    HEADER = "ref,description,contract_amount,previous_certified,cumulative_certified\n"

    def test_duplicate_ref_raises(self):
        path = write_temp(self.HEADER + "A,One,100,0,50\nA,Two,100,0,50\n")
        with self.assertRaises(ValueError):
            load_claim_items(path)

    def test_missing_column_raises(self):
        path = write_temp("ref,description,contract_amount\nA,One,100\n")
        with self.assertRaises(ValueError):
            load_claim_items(path)

    def test_blank_rows_are_skipped(self):
        path = write_temp(self.HEADER + "A,One,100,0,50\n\n")
        self.assertEqual(len(load_claim_items(path)), 1)

    def test_current_period_and_percent(self):
        path = write_temp(self.HEADER + "A,One,200,50,150\n")
        item = load_claim_items(path)[0]
        self.assertEqual(item.current_period, Decimal("100.00"))
        self.assertEqual(item.percent_complete, Decimal("75.00"))
        self.assertEqual(item.remaining, Decimal("50.00"))


class LoadVariationTests(unittest.TestCase):
    def test_unknown_status_raises(self):
        path = write_temp(
            "ref,description,amount,status\nVO-1,Extra,100,pending\n"
        )
        with self.assertRaises(ValueError):
            load_variations(path)

    def test_status_case_is_forgiven(self):
        path = write_temp(
            "ref,description,amount,status\nVO-1,Extra,100,Approved\n"
        )
        self.assertEqual(load_variations(path)[0].status, "approved")


class LoadProjectTests(unittest.TestCase):
    def test_missing_field_raises(self):
        path = write_temp('{"project_name": "Only a name"}', suffix=".json")
        with self.assertRaises(ValueError):
            load_project(path)

    def test_revised_sum_and_cap(self):
        data = Path(__file__).resolve().parent.parent / "data" / "project.json"
        project = load_project(data)
        self.assertEqual(project.revised_contract_sum, Decimal("12523750.00"))
        self.assertEqual(project.retention_cap, Decimal("620000.00"))


if __name__ == "__main__":
    unittest.main()
