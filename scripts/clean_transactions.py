import argparse
import csv
import os
import sys
from datetime import datetime
from decimal import Decimal


COLUMNS = ["order_id", "date", "region", "category",
           "quantity", "unit_price", "unit_cost", "returned"]

GOOD_REGIONS = ["North", "South", "East", "West"]
GOOD_CATEGORIES = ["Electronics", "Home", "Accessories", "Office"]

FILE_CLEAN = "retail-sales-clean.csv"
FILE_QUARANTINE = "retail-sales-quarantine.csv"
FILE_DUPLICATES = "retail-sales-duplicates-removed.csv"
FILE_LOG = "quality-log.csv"
FILE_SUMMARY = "quality-summary.csv"

PROBLEM_TEXT = {
    "MALFORMED_ROW": "Row has a different number of fields than the header",
    "ORDER_ID_FORMAT": "order_id does not look like ORD-1234",
    "INVALID_DATE": "date is not a real date in the form YYYY-MM-DD",
    "INVALID_REGION": "region is not North, South, East or West",
    "INVALID_CATEGORY": "category is not Electronics, Home, Accessories or Office",
    "INVALID_QUANTITY": "quantity is not a whole number above 0",
    "MISSING_UNIT_PRICE": "unit_price is missing (blank)",
    "INVALID_UNIT_PRICE": "unit_price is not a number above 0",
    "INVALID_UNIT_COST": "unit_cost is missing or not a number above 0",
    "INVALID_RETURNED": "returned is not 0 or 1",
    "CONFLICTING_ORDER_ID": "the same order_id appears with different details",
}


class ProblemWithInput(Exception):
    """Raised when the input file itself cannot be used (missing, empty, wrong columns)."""

def only_digits(text):
    """True if the text is not empty and contains only the characters 0 to 9."""
    if text == "":
        return False
    for character in text:
        if character not in "0123456789":
            return False
    return True


def is_whole_number_above_zero(text):
    """True for 1, 2, 3 ... False for blank, -3, 2.5, abc and 0."""
    return only_digits(text) and int(text) > 0


def is_number_above_zero(text):
    """True for 80 or 19.99. False for blank, abc, 0 and negative numbers."""
    if text.count(".") > 1:
        return False
    if not only_digits(text.replace(".", "")):
        return False
    return Decimal(text) > 0


def is_real_date(text):
    """True only for a real calendar date written as YYYY-MM-DD, like 2026-01-31."""
    
    if len(text) != 10 or text[4] != "-" or text[7] != "-":
        return False
    if not (only_digits(text[0:4]) and only_digits(text[5:7]) and only_digits(text[8:10])):
        return False
    try:
        datetime.strptime(text, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def is_order_id(text):
    """True for ids that look like ORD-0073."""
    return len(text) == 8 and text.startswith("ORD-") and only_digits(text[4:])


def show(value):
    """Wrap a value in square brackets so spaces and blanks are visible in the log."""
    return "[" + value + "]"


def find_problems(row):
    """Look at one tidy row and return a list of (problem_code, bad_value)."""
    problems = []
    if not is_order_id(row["order_id"]):
        problems.append(("ORDER_ID_FORMAT", row["order_id"]))
    if not is_real_date(row["date"]):
        problems.append(("INVALID_DATE", row["date"]))
    if row["region"] not in GOOD_REGIONS:
        problems.append(("INVALID_REGION", row["region"]))
    if row["category"] not in GOOD_CATEGORIES:
        problems.append(("INVALID_CATEGORY", row["category"]))
    if not is_whole_number_above_zero(row["quantity"]):
        problems.append(("INVALID_QUANTITY", row["quantity"]))
    if row["unit_price"] == "":
        problems.append(("MISSING_UNIT_PRICE", row["unit_price"]))
    elif not is_number_above_zero(row["unit_price"]):
        problems.append(("INVALID_UNIT_PRICE", row["unit_price"]))
    if not is_number_above_zero(row["unit_cost"]):
        problems.append(("INVALID_UNIT_COST", row["unit_cost"]))
    if row["returned"] not in ("0", "1"):
        problems.append(("INVALID_RETURNED", row["returned"]))
    return problems

def read_raw_file(path):
    """Read the raw CSV. Every value is kept as text, exactly as written."""
    if not os.path.isfile(path):
        raise ProblemWithInput("Input file not found: " + path)

    with open(path, newline="", encoding="utf-8-sig") as file:
        reader = csv.reader(file)

        try:
            header = next(reader)
        except StopIteration:
            raise ProblemWithInput("Input file is empty (no header row): " + path)
        header = [name.strip() for name in header]

        missing = [name for name in COLUMNS if name not in header]
        if missing:
            raise ProblemWithInput("Missing required column(s): " + ", ".join(missing))

        position = {name: header.index(name) for name in COLUMNS}

        records = []
        blank_lines = 0
        for fields in reader:
            if len(fields) == 0 or all(f.strip() == "" for f in fields):
                blank_lines += 1
                continue
            raw = {}
            for name in COLUMNS:
                if position[name] < len(fields):
                    raw[name] = fields[position[name]]
                else:
                    raw[name] = ""
            records.append({
                "source_row": reader.line_num,   
                "raw": raw,                      
                "tidy": {},                      
                "wrong_length": len(fields) != len(header),
                "group": "waiting",              
                "problems": [],
                "copy_of": None,                 
                "line_revenue": "",
            })

    if len(records) == 0:
        raise ProblemWithInput("Input file has a header but no data rows: " + path)
    return records, blank_lines

def sort_the_rows(records):
    """Do the real cleaning work. Returns the log (a list of notes about changes)."""
    log = []

    def note(record, check, issue, action, before="", after=""):
        """Add one line to the quality log."""
        log.append({
            "source_row": record["source_row"],
            "order": len(log),                        
            "order_id": record["raw"]["order_id"].strip(),
            "check": check, "issue": issue, "action": action,
            "before": before, "after": after,
        })

    for record in records:
        for name in COLUMNS:
            original = record["raw"][name]
            tidy = original.strip()
            if name == "category":
                tidy = tidy.title()
            record["tidy"][name] = tidy

            if tidy != original:
                if name == "category":
                    reasons = []
                    if original != original.strip():
                        reasons.append("extra spaces")
                    if original.strip() != original.strip().title():
                        reasons.append("different capital letters")
                    note(record, "tidy_category",
                         "Category label has " + " and ".join(reasons),
                         "Tidied, row kept", show(original), show(tidy))
                else:
                    note(record, "trim_spaces", name + " has extra spaces",
                         "Tidied, row kept", show(original), show(tidy))

    for record in records:
        if record["wrong_length"]:
            record["group"] = "quarantine"
            record["problems"].append("MALFORMED_ROW")
            note(record, "malformed_row", PROBLEM_TEXT["MALFORMED_ROW"], "Quarantined")

    first_seen = {}      
    for record in records:
        if record["group"] != "waiting":
            continue
        key = tuple(record["tidy"][name] for name in COLUMNS)
        if key in first_seen:
            record["group"] = "duplicate"
            record["copy_of"] = first_seen[key]
            note(record, "exact_duplicate",
                 "Identical to the row at source_row " + str(first_seen[key]) + " in all 8 fields",
                 "Removed, first copy at source_row " + str(first_seen[key]) + " kept")
        else:
            first_seen[key] = record["source_row"]

    rows_by_id = {}
    for record in records:
        if record["group"] == "waiting":
            rows_by_id.setdefault(record["tidy"]["order_id"], []).append(record)
    for order_id, rows in rows_by_id.items():
        if order_id != "" and len(rows) > 1:
            for record in rows:
                record["problems"].append("CONFLICTING_ORDER_ID")

    for record in records:
        if record["group"] != "waiting":
            continue
        found = find_problems(record["tidy"])
        for code, bad_value in found:
            record["problems"].append(code)
        if len(record["problems"]) == 0:
            record["group"] = "clean"
            continue
        record["group"] = "quarantine"
        for code in record["problems"]:
            if code == "CONFLICTING_ORDER_ID":
                note(record, "conflicting_order_id", PROBLEM_TEXT[code], "Quarantined")
            else:
                bad_value = dict(found)[code]
                note(record, code.lower(), PROBLEM_TEXT[code],
                     "Quarantined", show(bad_value))

    for record in records:
        if record["group"] == "clean":
            row = record["tidy"]
            if row["returned"] == "0":
                revenue = Decimal(row["quantity"]) * Decimal(row["unit_price"])
                record["line_revenue"] = "{:.2f}".format(revenue)

    return log

def write_csv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def clean_file(input_path, outdir):
    # STEP 1: read.
    records, blank_lines = read_raw_file(input_path)

    log = sort_the_rows(records)

    clean = [r for r in records if r["group"] == "clean"]
    quarantine = [r for r in records if r["group"] == "quarantine"]
    duplicates = [r for r in records if r["group"] == "duplicate"]

    total = len(records)
    if len(clean) + len(duplicates) + len(quarantine) != total:
        raise RuntimeError("Counts do not add up. Something is wrong in the program.")
    clean_ids = [r["tidy"]["order_id"] for r in clean]
    if len(clean_ids) != len(set(clean_ids)):
        raise RuntimeError("The clean file still has a repeated order_id.")

    os.makedirs(outdir, exist_ok=True)

    write_csv(os.path.join(outdir, FILE_CLEAN),
              COLUMNS + ["line_revenue", "source_row"],
              [[r["tidy"][c] for c in COLUMNS] + [r["line_revenue"], r["source_row"]]
               for r in clean])

    write_csv(os.path.join(outdir, FILE_QUARANTINE),
              COLUMNS + ["source_row", "quarantine_reasons"],
              [[r["raw"][c] for c in COLUMNS] + [r["source_row"], ";".join(r["problems"])]
               for r in quarantine])

    write_csv(os.path.join(outdir, FILE_DUPLICATES),
              COLUMNS + ["source_row", "duplicate_of_source_row"],
              [[r["raw"][c] for c in COLUMNS] + [r["source_row"], r["copy_of"]]
               for r in duplicates])

    log.sort(key=lambda n: (n["source_row"], n["order"]))
    log_rows = []
    for number, n in enumerate(log, start=1):
        log_rows.append(["L%04d" % number, n["source_row"], n["order_id"], n["check"],
                         n["issue"], n["action"], n["before"], n["after"]])
    write_csv(os.path.join(outdir, FILE_LOG),
              ["log_id", "source_row", "order_id", "check", "issue_found",
               "action_taken", "original_value", "new_value"], log_rows)

    rows_per_problem = {}
    for r in quarantine:
        for code in set(r["problems"]):
            rows_per_problem[code] = rows_per_problem.get(code, 0) + 1
    both = len([r for r in quarantine
                if "INVALID_DATE" in r["problems"] and "MISSING_UNIT_PRICE" in r["problems"]])
    categories_tidied = len([r for r in records if r["raw"]["category"] != r["tidy"]["category"]])
    ids_with_extra_copies = len(set(r["tidy"]["order_id"] for r in duplicates))
    with_revenue = [r for r in clean if r["line_revenue"] != ""]
    total_revenue = sum((Decimal(r["line_revenue"]) for r in with_revenue), Decimal("0"))

    summary = [
        ["raw_data_rows_read", total, "data rows in the input file (header not counted)"],
        ["blank_lines_skipped", blank_lines, "completely empty lines that were ignored"],
        ["exact_duplicate_rows_removed", len(duplicates), "identical in all 8 fields; first copy kept"],
        ["distinct_order_ids_with_removed_copies", ids_with_extra_copies,
         "how many order_id values had extra copies"],
        ["rows_after_duplicate_removal", total - len(duplicates), ""],
        ["quarantined_rows", len(quarantine), "rows that broke a rule"],
    ]
    for code in PROBLEM_TEXT:
        if code in rows_per_problem:
            summary.append(["quarantined_rows_with_" + code, rows_per_problem[code],
                            PROBLEM_TEXT[code] + " (one row can have more than one problem)"])
    summary += [
        ["quarantined_rows_with_both_INVALID_DATE_and_MISSING_UNIT_PRICE", both,
         "counted only once in quarantined_rows"],
        ["clean_rows", len(clean), "rows in the clean file"],
        ["reconciliation_clean+duplicates+quarantined",
         len(clean) + len(duplicates) + len(quarantine), "must be equal to raw_data_rows_read"],
        ["reconciliation_status", "PASS", "clean + duplicates + quarantined equals the raw rows"],
        ["category_labels_standardised_rows", categories_tidied, "spaces removed and capital letters fixed"],
        ["clean_rows_returned_1", len([r for r in clean if r["tidy"]["returned"] == "1"]),
         "kept in the clean file; line_revenue left empty"],
        ["clean_rows_with_line_revenue", len(with_revenue), "rows where returned is 0"],
        ["sum_line_revenue_clean_non_returned", "{:.2f}".format(total_revenue),
         "total of quantity x unit_price"],
        ["order_id_unique_in_clean", "YES", "checked by the program"],
    ]
    write_csv(os.path.join(outdir, FILE_SUMMARY), ["metric", "value", "note"], summary)

    return {"raw": total, "clean": len(clean), "quarantined": len(quarantine),
            "duplicates": len(duplicates), "outdir": outdir}


def main():
    parser = argparse.ArgumentParser(description="Task 01 - clean transaction records")
    parser.add_argument("--input", required=True, help="path to the raw CSV file")
    parser.add_argument("--outdir", required=True, help="folder where results are written")
    args = parser.parse_args()

    try:
        result = clean_file(args.input, args.outdir)
    except ProblemWithInput as problem:
        sys.stderr.write("INPUT ERROR: " + str(problem) + "\nNo output files were written.\n")
        return 2

    print("Raw rows read           :", result["raw"])
    print("Exact duplicates removed:", result["duplicates"])
    print("Quarantined rows        :", result["quarantined"])
    print("Clean rows              :", result["clean"])
    print("Check                   : %d clean + %d duplicates + %d quarantined = %d (matches the raw rows)"
          % (result["clean"], result["duplicates"], result["quarantined"], result["raw"]))
    print("Files written to        :", result["outdir"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
