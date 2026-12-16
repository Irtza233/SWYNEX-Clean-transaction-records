import os
import sys
from datetime import datetime

import pandas as pd

PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

raw = pd.read_csv(os.path.join(PROJECT, "input", "retail-sales-raw.csv"),
                  dtype=str, keep_default_na=False)
columns = list(raw.columns)

for name in columns:
    raw[name] = raw[name].str.strip()
raw["category"] = raw["category"].str.title()

is_duplicate = raw.duplicated(subset=columns, keep="first")
unique_rows = raw[~is_duplicate].copy()


def is_real_date(text):
    try:
        datetime.strptime(text, "%Y-%m-%d")
        return len(text) == 10
    except ValueError:
        return False


unique_rows["bad_date"] = ~unique_rows["date"].apply(is_real_date)
unique_rows["no_price"] = unique_rows["unit_price"] == ""
has_problem = unique_rows["bad_date"] | unique_rows["no_price"]
good_rows = unique_rows[~has_problem]

not_returned = good_rows[good_rows["returned"] == "0"]
revenue = (pd.to_numeric(not_returned["quantity"]) * pd.to_numeric(not_returned["unit_price"])).sum()

output_folder = os.path.join(PROJECT, "output")
clean = pd.read_csv(os.path.join(output_folder, "retail-sales-clean.csv"), dtype=str, keep_default_na=False)
quarantine = pd.read_csv(os.path.join(output_folder, "retail-sales-quarantine.csv"), dtype=str, keep_default_na=False)
duplicates = pd.read_csv(os.path.join(output_folder, "retail-sales-duplicates-removed.csv"), dtype=str, keep_default_na=False)

comparisons = [
    ("raw rows", len(raw), len(clean) + len(quarantine) + len(duplicates)),
    ("exact duplicates", int(is_duplicate.sum()), len(duplicates)),
    ("quarantined rows", int(has_problem.sum()), len(quarantine)),
    ("clean rows", len(good_rows), len(clean)),
    ("invalid-date rows (after duplicates removed)", int(unique_rows["bad_date"].sum()),
     int(quarantine["quarantine_reasons"].str.contains("INVALID_DATE").sum())),
    ("missing-price rows (after duplicates removed)", int(unique_rows["no_price"].sum()),
     int(quarantine["quarantine_reasons"].str.contains("MISSING_UNIT_PRICE").sum())),
    ("total line_revenue", float(revenue),
     float(pd.to_numeric(clean["line_revenue"].replace("", None)).sum())),
    ("same set of order_ids in the clean file", True, set(good_rows["order_id"]) == set(clean["order_id"])),
]

print("%-48s %-12s %-12s %s" % ("what we compare", "pandas", "output files", "result"))
everything_matches = True
for what, from_pandas, from_files in comparisons:
    matches = (from_pandas == from_files)
    if not matches:
        everything_matches = False
    print("%-48s %-12s %-12s %s" % (what, from_pandas, from_files, "MATCH" if matches else "DIFFERENT"))

print()
print("OVERALL:", "EVERYTHING MATCHES" if everything_matches else "DIFFERENCES FOUND")
sys.exit(0 if everything_matches else 1)