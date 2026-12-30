# claim-letter-generator

I draft progress claim and variation order letters from CSV figures, and I check the arithmetic before any letter comes out.

Writing these letters by hand is where small mistakes creep in. A retention figure from last month gets copied forward. The amount in words does not match the amount in figures. A proposed variation quietly lands in the revised contract sum before anyone approved it. This tool keeps the figures in one CSV, does the sums with exact decimal arithmetic, and refuses to generate a letter when the numbers carry an error.

Standard library only. No dependencies, no API keys, nothing leaves your machine.

## What it does

- Drafts a progress claim letter: bill sections with contract amount, previously certified, cumulative certified, value this period and percent complete, then retention, advance recovery, other deductions, GST and the amount payable, stated in figures and in words.
- Drafts a variation order letter: approved, proposed and rejected variations in separate sections, the revised contract sum from approved variations only, and what the sum becomes if the proposed ones are approved. A negative amount is an omission and reduces the sum.
- Checks the figures first. Errors stop the letter. Warnings print to stderr and the letter still generates, because sometimes there is a good reason and a person should decide.
- Outputs Markdown or plain text, to the screen or to a file.
- Prints the totals as JSON for anything downstream that wants the numbers without the letter.

## The checks

Errors, which block the letter:

- Cumulative certified below previously certified on a section, so the period would be negative. Remeasurement downwards happens, but it should be explained in the letter, not slipped through.
- Negative contract amounts or certified values.
- Duplicate references, blank descriptions, missing columns, amounts nobody can parse, unknown variation statuses. The row number is named so you can find it.

Warnings, which do not block the letter:

- A section certified over its contract amount. Usually a variation that has not been added yet.
- Bill sections that do not add up to the contract sum in the project file.
- Retention held going down since last period. Right at the cap or after a release, wrong almost everywhere else.
- Deductions bigger than the value of work this period.
- Approved variations with no instruction reference. Hard to defend at final account.
- Approved variations in the CSV that do not match the figure in the project file.

## How the money works

All money is Decimal, rounded to cents, half up. Retention is held on the cumulative certified value and capped at the cap percent of the contract sum. Only the movement in retention this period is deducted, because last period already deducted its share. GST is charged on the amount due after deductions. Percent complete is measured against the revised contract sum, not the original.

Amounts in the CSV can be written the way spreadsheets write them: `1234.50`, `1,234.50`, `$1,234.50`, `SGD 1,234.50`, `-1,234.50`, or `(1,234.50)` for a negative.

## Sample data

The sample is a made up 4-storey residential block with 48 units, the same fictional project I use across my QS repos so the figures tie together. Contract sum SGD 12,400,000.00, approved variations SGD 123,750.00, revised sum SGD 12,523,750.00.

Progress claim no. 7, period ending 31 March 2027:

- Work this period: SGD 1,905,000.00 (cumulative SGD 8,560,000.00 less previously certified SGD 6,655,000.00)
- Retention this period at 5 percent: SGD 95,250.00, with SGD 428,000.00 held to date against a cap of SGD 620,000.00
- Advance recovery SGD 75,000.00 and other deductions SGD 12,500.00
- Amount due before GST: SGD 1,722,250.00
- GST at 9 percent: SGD 155,002.50
- Amount payable: SGD 1,877,252.50, which is 68.35 percent complete against the revised sum

Variations: 3 approved totalling SGD 123,750.00 (including one omission of SGD 18,250.00), 2 proposed totalling SGD 44,400.00, 1 rejected at SGD 42,000.00. Revised contract sum SGD 12,523,750.00, or SGD 12,568,150.00 if the proposed variations are approved.

The generated letters are in `examples/`, so you can read the output before running anything.

## Run it

You need Python 3.10 or later. Nothing to install.

```bash
# Draft the sample progress claim letter
python3 -m claim_letter_generator progress --project data/project.json --items data/progress_claim_items.csv

# Draft the sample variation letter to a file
python3 -m claim_letter_generator variation --project data/project.json --variations data/variations.csv --out letter.md

# Plain text instead of Markdown
python3 -m claim_letter_generator progress --project data/project.json --items data/progress_claim_items.csv --format text

# Check figures without drafting anything
python3 -m claim_letter_generator check --project data/project.json --items data/progress_claim_items.csv
python3 -m claim_letter_generator check --type variation --project data/project.json --variations data/variations.csv

# Totals as JSON
python3 -m claim_letter_generator summary --project data/project.json --items data/progress_claim_items.csv

# Regenerate the example letters
python3 scripts/demo.py
```

Exit codes: 0 clean, 1 warnings only, 2 errors or bad input.

## Your own figures

Three files drive everything.

`data/project.json` holds what stays the same from claim to claim: project name, contract reference and sum, employer, contractor, sender and recipient, letter date, claim number, period end, approved variations, retention percent and cap, retention already held, advance recovery and other deductions this period, GST percent, payment terms in days, and an optional contract clause to cite.

`data/progress_claim_items.csv` holds one row per bill section:

```csv
ref,description,contract_amount,previous_certified,cumulative_certified
A,Preliminaries,850000.00,620000.00,680000.00
```

`data/variations.csv` holds one row per variation. Status is `approved`, `proposed` or `rejected`. The instruction reference and date are optional, but an approved variation without an instruction reference draws a warning.

```csv
ref,description,amount,status,instruction_ref,date_instructed
VO-01,Additional bored piles at grid line 4,48500.00,approved,AI-014,2026-11-18
```

## Tests

47 tests, standard library unittest, also pytest compatible.

```bash
python3 -m unittest discover -s tests -v
```

They cover the sample figures end to end, the retention cap, retention release, deductions over work, every error and warning above, amount parsing in all the spreadsheet forms, the amount in words, both letter formats, and the CLI exit codes including the case where errors block the letter.

## Honest scope

This drafts letters from figures you supply. It does not measure work, value variations, or decide what should be certified. The retention and GST treatment follows the common Singapore pattern in the sample, but your contract is the authority, not this README. Read the letter before you sign it. The checks catch arithmetic slips and a few classic paperwork traps. They do not catch a wrong figure that happens to add up.

## Why I built it

I am a quantity surveying diploma holder building towards infrastructure and project management study, and QS paperwork is exactly the kind of repetitive, error-prone work that should be automated carefully. The same fictional project runs through my progress-claim-tracker, variation-order-tracker and project-cashflow repos. This one is the letter that goes on top of those numbers.

## Licence

MIT. See LICENSE.
