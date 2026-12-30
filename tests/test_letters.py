"""Tests for the letters themselves and the amount in words."""

import unittest
from decimal import Decimal
from pathlib import Path

from claim_letter_generator.calculations import summarise_progress, summarise_variations
from claim_letter_generator.letters import (
    progress_claim_letter,
    sgd,
    variation_letter,
)
from claim_letter_generator.load import load_claim_items, load_project, load_variations
from claim_letter_generator.words import money_in_words, number_in_words

DATA = Path(__file__).resolve().parent.parent / "data"
LONG_DASHES = ["\u2014", "\u2013", "\u2212", "\u2015"]


class WordsTests(unittest.TestCase):
    def test_small_numbers(self):
        self.assertEqual(number_in_words(0), "zero")
        self.assertEqual(number_in_words(7), "seven")
        self.assertEqual(number_in_words(42), "forty-two")
        self.assertEqual(number_in_words(115), "one hundred fifteen")

    def test_large_numbers(self):
        self.assertEqual(
            number_in_words(1877252),
            "one million eight hundred seventy-seven thousand "
            "two hundred fifty-two",
        )

    def test_money_with_cents(self):
        self.assertEqual(
            money_in_words(Decimal("1877252.50")),
            "One million eight hundred seventy-seven thousand two hundred "
            "fifty-two Singapore dollars and fifty cents",
        )

    def test_money_without_cents_and_one_cent(self):
        self.assertEqual(
            money_in_words(Decimal("100.00")), "One hundred Singapore dollars"
        )
        self.assertTrue(money_in_words(Decimal("1.01")).endswith("one cent"))

    def test_negative_money(self):
        self.assertTrue(money_in_words(Decimal("-5.00")).startswith("Minus five"))


class LetterTests(unittest.TestCase):
    def setUp(self):
        self.project = load_project(DATA / "project.json")
        self.items = load_claim_items(DATA / "progress_claim_items.csv")
        self.progress = summarise_progress(self.project, self.items)
        self.variations = load_variations(DATA / "variations.csv")
        self.variation_summary = summarise_variations(
            self.project, self.variations
        )

    def test_progress_letter_carries_the_key_figures(self):
        letter = progress_claim_letter(self.project, self.items, self.progress)
        for expected in (
            "Progress claim no. 7",
            "31 March 2027",
            "SGD 1,877,252.50",
            "68.35 percent",
            "05 May 2027",
            "Sriram Balasubramanian",
        ):
            self.assertIn(expected, letter)

    def test_progress_letter_table_totals_row(self):
        letter = progress_claim_letter(self.project, self.items, self.progress)
        self.assertIn("**12,400,000.00**", letter)
        self.assertIn("**1,905,000.00**", letter)

    def test_text_format_has_no_markdown_table(self):
        letter = progress_claim_letter(
            self.project, self.items, self.progress, markdown=False
        )
        self.assertNotIn("|", letter)
        self.assertIn("SGD 1,877,252.50", letter)

    def test_variation_letter_sections_and_sums(self):
        letter = variation_letter(
            self.project, self.variations, self.variation_summary
        )
        for expected in (
            "Approved variations",
            "Proposed variations awaiting approval",
            "Rejected variations, for the record",
            "SGD 12,523,750.00",
            "SGD 12,568,150.00",
            "omission",
        ):
            self.assertIn(expected, letter)

    def test_no_long_dashes_anywhere(self):
        letters = [
            progress_claim_letter(self.project, self.items, self.progress),
            progress_claim_letter(
                self.project, self.items, self.progress, markdown=False
            ),
            variation_letter(self.project, self.variations, self.variation_summary),
            variation_letter(
                self.project, self.variations, self.variation_summary,
                markdown=False,
            ),
        ]
        for letter in letters:
            for dash in LONG_DASHES:
                self.assertNotIn(dash, letter)

    def test_sgd_formatting(self):
        self.assertEqual(sgd(Decimal("1234.5")), "SGD 1,234.50")
        self.assertEqual(sgd(Decimal("-1234.5")), "(SGD 1,234.50)")


if __name__ == "__main__":
    unittest.main()
