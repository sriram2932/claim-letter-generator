"""Tests for the command line interface and its exit codes."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from claim_letter_generator.cli import main

DATA = Path(__file__).resolve().parent.parent / "data"
PROJECT = str(DATA / "project.json")
ITEMS = str(DATA / "progress_claim_items.csv")
VARIATIONS = str(DATA / "variations.csv")


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class CliTests(unittest.TestCase):
    def test_progress_letter_to_stdout(self):
        code, out, _ = run(["progress", "--project", PROJECT, "--items", ITEMS])
        self.assertEqual(code, 0)
        self.assertIn("Amount payable: SGD 1,877,252.50", out)

    def test_variation_letter_to_file(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "letter.md"
            code, out, _ = run(
                ["variation", "--project", PROJECT,
                 "--variations", VARIATIONS, "--out", str(target)]
            )
            self.assertEqual(code, 0)
            self.assertIn("revised contract sum SGD 12,523,750.00", out)
            self.assertIn("Variation orders", target.read_text(encoding="utf-8"))

    def test_check_clean_figures(self):
        code, out, _ = run(["check", "--project", PROJECT, "--items", ITEMS])
        self.assertEqual(code, 0)
        self.assertIn("check out", out)

    def test_summary_json(self):
        code, out, _ = run(["summary", "--project", PROJECT, "--items", ITEMS])
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertEqual(payload["amount_payable"], "1877252.50")
        self.assertEqual(payload["issues"], [])

    def test_errors_block_the_letter(self):
        with tempfile.TemporaryDirectory() as folder:
            bad = Path(folder) / "bad.csv"
            bad.write_text(
                "ref,description,contract_amount,previous_certified,"
                "cumulative_certified\nA,Section,100000,60000,50000\n",
                encoding="utf-8",
            )
            code, out, err = run(
                ["progress", "--project", PROJECT, "--items", str(bad)]
            )
            self.assertEqual(code, 2)
            self.assertNotIn("Dear Sir", out)
            self.assertIn("No letter generated", err)

    def test_missing_file_is_exit_2(self):
        code, _, err = run(
            ["progress", "--project", PROJECT, "--items", "no-such-file.csv"]
        )
        self.assertEqual(code, 2)
        self.assertIn("error:", err)


if __name__ == "__main__":
    unittest.main()
