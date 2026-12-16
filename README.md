# Task 01: Clean Transaction Records

I put this together for Task 01 of my Data Analyst internship at SWYNEX Technologies. The project centers on a practice retail profitability study built around synthetic sales records.

My aim was to inspect the raw transaction CSV, catch duplicate order IDs, invalid dates, and blank prices, create a clean dataset, and maintain a quality log showing every edit I made and every issue I ran into.

# 1. Quick Summary

The raw file starts with 525 rows. When I finished cleaning, 483 rows were clean, 25 turned out to be exact repeats of earlier rows, and 17 had issues that I could not fix reliably without guessing.

| Stage | Rows |
| --- | --- |
| Raw file rows | 525 |
| Exact duplicates removed | 25 |
| Rows left after deduplication | 500 |
| Quarantined rows | 17 |
| Clean rows | 483 |

Adding those groups back together gives 483 plus 25 plus 17, which equals 525, so every starting row is accounted for with nothing lost or double-counted.

# 2. Folder Contents

In the main folder, README.md explains the work, input/ holds the untouched source files, and output/ stores the cleaned rows, quarantined rows, removed duplicates, quality log, and summary counts. The scripts/ folder contains the four short Python programs, each starting with a plain-language note at the top, while validation/ holds the test table, per-test evidence logs, and small synthetic CSV files used for testing.

Inside output/, retail-sales-clean.csv has the 483 valid rows plus line_revenue and source_row at the end, and retail-sales-quarantine.csv holds the 17 held-back rows along with their original values and failure reasons. You will also find retail-sales-duplicates-removed.csv with the 25 dropped repeat rows, quality-log.csv with 52 lines recording edits and rule issues alongside original values, and quality-summary.csv with the summary counts and extra audit figures.

If someone only has a few minutes to look through it, I suggest reading this README first, checking output/quality-summary.csv next, and then opening validation/validation-template.csv.

# 3. Raw Data Findings

Before changing anything, I ran scripts/profile_raw.py to read the input and print a report without touching the file; that report is saved in validation/evidence/00_raw_inspection.txt.

Twenty-five order IDs from ORD-0001 to ORD-0025 show up twice. In every pair, both rows match completely, so they look like accidental duplicate entries rather than separate orders. I kept the first copy and removed the extra one, and none of the order IDs appear twice with conflicting details.

Twelve rows have the text "invalid-date" instead of a real date. Two of those twelve are duplicate copies, leaving 10 unique rows with bad dates, while all remaining dates in the file are valid calendar dates between 2026-01-01 and 2026-05-30.

Ten rows leave unit_price blank. Two of those ten are duplicate copies, so 8 unique rows have missing prices. One row, ORD-0086, has both a bad date and a missing price, which is why there are 17 quarantined rows instead of 18 (10 plus 8 minus 1 equals 17).

Nine rows had category values like "home " with trailing spaces and lowercase letters. I cleaned those up to title case without extra spaces, such as "Home". One of those nine was a duplicate copy, leaving 8 standardized rows in the clean file, and after tidying there are four categories: Accessories, Electronics, Home, and Office.

| source_row | order_id | date | unit_price | issue |
| --- | --- | --- | --- | --- |
| 38 | ORD-0149 | 2026-02-20 | (blank) | MISSING_UNIT_PRICE |
| 78 | ORD-0018 | invalid-date | 80 | INVALID_DATE |
| 85 | ORD-0137 | invalid-date | 250 | INVALID_DATE |
| 90 | ORD-0002 | 2026-04-19 | (blank) | MISSING_UNIT_PRICE |
| 103 | ORD-0065 | 2026-05-12 | (blank) | MISSING_UNIT_PRICE |
| 113 | ORD-0154 | invalid-date | 900 | INVALID_DATE |
| 123 | ORD-0069 | invalid-date | 80 | INVALID_DATE |
| 135 | ORD-0001 | invalid-date | 250 | INVALID_DATE |
| 147 | ORD-0035 | invalid-date | 900 | INVALID_DATE |
| 205 | ORD-0052 | invalid-date | 250 | INVALID_DATE |
| 220 | ORD-0044 | 2026-03-06 | (blank) | MISSING_UNIT_PRICE |
| 258 | ORD-0086 | invalid-date | (blank) | INVALID_DATE and MISSING_UNIT_PRICE |
| 354 | ORD-0103 | invalid-date | 80 | INVALID_DATE |
| 371 | ORD-0128 | 2026-05-03 | (blank) | MISSING_UNIT_PRICE |
| 392 | ORD-0107 | 2026-05-22 | (blank) | MISSING_UNIT_PRICE |
| 409 | ORD-0120 | invalid-date | 900 | INVALID_DATE |
| 446 | ORD-0023 | 2026-04-10 | (blank) | MISSING_UNIT_PRICE |

I kept these problem rows in quarantine rather than filling in values. Guessing a missing price from other transactions would make downstream numbers look more certain than they really are.

# 4. Processing Steps

The program scripts/clean_transactions.py runs in seven steps while treating the raw file as read-only. First, it reads every field as text and exits with a clear error without writing files if the file is missing, empty, or lacks any of the 8 required columns. Next, it trims leading and trailing spaces on each field, normalizes category capitalization, and logs every change in the quality log.

After text cleanup, it checks for exact duplicates where all 8 fields match an earlier row, keeping the first occurrence and saving later copies to the duplicates file. If the same order ID still appears more than once afterward with differing details, it quarantines all conflicting rows for manual review; that does not happen in the raw file, though test cases cover it.

Remaining rows are checked against the rules in Section 5, and any row breaking a rule goes into quarantine with its reason code. For clean rows where returned is not set as returned, the script calculates line_revenue as quantity times unit_price. Finally, it checks that clean rows plus duplicates plus quarantined rows match the starting row count and writes all output files.

# 5. Key Decisions

A row counts as a duplicate only when all 8 fields match after tidying. If two rows share similar amounts but have different order IDs, they are separate orders and I keep both. Dates must be real calendar dates formatted as YYYY-MM-DD, so values like "invalid-date", "2026-02-30", and "2026/01/12" are rejected, and a blank unit_price is always treated as missing rather than filled in.

I also added safety checks for other files even when they do not fail on this dataset: order_id matching ORD-0073 format, region in North, South, East, or West, category in Electronics, Home, Accessories, or Office, quantity as a positive whole number, unit_price and unit_cost as positive numbers, returned as 0 or 1, and row field counts matching the header. Because the data dictionary does not list allowed regions and categories, I took those allowed lists from the data itself.

Rows with returned equal to 1 are still valid transactions, so they remain in the clean file with line_revenue left blank, following the task guide to compute quantity times unit_price for non-returned records; that gives 444 rows with line_revenue and 39 returned rows without. Money math uses Python's Decimal type so 7 times 0.10 comes out to 0.70, bringing total line_revenue in the clean file to 699180.00, with no currency listed in the data dictionary. I also added source_row to the clean file to trace each row back to its raw line number, and used data-dictionary.xlsx because that was the file provided even though the guide mentions data-dictionary.csv.

# 6. Verification

I put together 8 test cases recorded in validation/validation-template.csv, each listing what I expected, what was observed when running the program, and the evidence log under validation/evidence/. A test passes only when expected and observed match.

| Test ID | What It Checks | Result |
| --- | --- | --- |
| T01 | Raw file run where counts (525, 25, 17, 483) match separate tallies and a second run gives identical files. | PASS |
| T02 | Header-only file and empty zero-byte file, exiting with a clear message and writing no files. | PASS |
| T03 | Synthetic file with 1 good row and 13 rows each breaking one rule (negative quantity, February 30, invalid region, and so on), each quarantined with the right reason. | PASS |
| T04 | Missing input file path, stopping with a clear message. | PASS |
| T05 | Missing unit_price column in the header, stopping and naming unit_price. | PASS |
| T06 | Duplicate scenarios covering an exact copy removed, same amounts with different order IDs kept, and same order ID with different quantities quarantined. | PASS |
| T07 | Revenue math including decimal unit prices and a returned row. | PASS |
| T08 | Raw file SHA-256 fingerprint unchanged before and after running the cleaning script. | PASS |

The synthetic practice files live in validation/test_inputs/ with names starting with "synthetic_". I also ran a separate check with pandas in scripts/independent_check_pandas.py with output in validation/evidence/09_independent_pandas_check.txt where every count matched, and I intentionally broke a copy of the cleaner to confirm the tests caught the errors.

# 7. Limitations

Because the dataset is small and made up for practice, it shows the workflow rather than real business operations. Seventeen of the 500 unique orders, or 3.4 percent, stay out of the clean file; if real dates or prices existed elsewhere they could be restored, but no outside source was included.

Identical rows are treated as accidental duplicates, whereas in real operations a repeat purchase would normally have a new order ID. I only check that unit_cost is a positive number and do not compare it with unit_price or calculate profit margin, since that belongs to a later task. Allowed regions and categories are hardcoded in the script, so a new valid category in future data would be quarantined until updated, and date validation checks calendar dates rather than business plausibility across the 2026-01-01 to 2026-05-30 span in this file.

# 8. Running the Scripts

You need Python 3.8 or newer and no extra packages for the basic run. Open a terminal inside this folder (on Windows you can type cmd in the folder address bar and press Enter), and use python3 instead of python on Mac or Linux.

```
python scripts/profile_raw.py input/retail-sales-raw.csv
python scripts/clean_transactions.py --input input/retail-sales-raw.csv --outdir output
python scripts/run_validation.py

The first command prints the raw data profile, the second creates the files in output/ and prints 525 rows read, 25 duplicates removed, 17 quarantined, and 483 clean, and the third runs all 8 tests and should show PASS for each one. Since no timestamps are written into output files, running the program again produces identical files.


# 9. Glossary

A duplicate is a row that matches an earlier row identically, while quarantine means holding problem rows in their own file instead of deleting them or guessing fixes. The clean file contains only rows that passed every check, the quality log lists every change and issue along with the original value, line revenue is quantity times unit price for a line item, and source row is the line number of a row in the raw file.

Synthetic data is made-up data created for practice rather than real sales, CSV is a comma-separated plain text file that Excel can open, and a SHA-256 fingerprint is a hash value from a file's contents that changes if even a single character is modified.