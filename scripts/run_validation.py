import csv
import hashlib
import os
import subprocess
import sys

PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLEANER = os.path.join(PROJECT, "scripts", "clean_transactions.py")
PROFILER = os.path.join(PROJECT, "scripts", "profile_raw.py")
RAW_FILE = os.path.join(PROJECT, "input", "retail-sales-raw.csv")
OUTPUT = os.path.join(PROJECT, "output")
TEST_INPUTS = os.path.join(PROJECT, "validation", "test_inputs")
EVIDENCE = os.path.join(PROJECT, "validation", "evidence")
TEST_RUNS = os.path.join(PROJECT, "validation", "test_runs")
RESULT_FILE = os.path.join(PROJECT, "validation", "validation-template.csv")

HEADER_LINE = "order_id,date,region,category,quantity,unit_price,unit_cost,returned"


def short_path(path):
    return os.path.relpath(path, PROJECT).replace(os.sep, "/")


def file_fingerprint(path):
    with open(path, "rb") as file:
        return hashlib.sha256(file.read()).hexdigest()


def read_csv_file(path):
    with open(path, newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def save_text(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as file:
        file.write(text)


def files_in(folder):
    if os.path.isdir(folder):
        return sorted(os.listdir(folder))
    return []


def run_cleaner(input_file, output_folder):
    command = [sys.executable, CLEANER, "--input", input_file, "--outdir", output_folder]
    done = subprocess.run(command, capture_output=True, text=True)
    return command, done.returncode, done.stdout, done.stderr


def summary_number(output_folder, metric):
    for row in read_csv_file(os.path.join(output_folder, "quality-summary.csv")):
        if row["metric"] == metric:
            return row["value"]
    return "NOT FOUND"


def save_evidence_log(name, purpose, command, exit_code, stdout, stderr, output_folder, extra=""):
    lines = [
        "EVIDENCE LOG: " + name,
        "=" * 70,
        "What this test checks: " + purpose,
        "Program run: " + " ".join(command[1:]).replace(PROJECT, "."),
        "Exit code (0 = finished normally, 2 = input problem): " + str(exit_code),
        "",
        "--- Text the program printed ---",
        stdout.rstrip() or "(nothing)",
        "",
        "--- Error text the program printed ---",
        stderr.rstrip() or "(nothing)",
        "",
        "--- Files created in the output folder ---",
    ]
    names = files_in(output_folder)
    if names:
        for file_name in names:
            size = os.path.getsize(os.path.join(output_folder, file_name))
            lines.append("  " + file_name + " (" + str(size) + " bytes)")
    else:
        lines.append("  (no files were created)")
    if extra:
        lines += ["", extra.rstrip()]
    save_text(os.path.join(EVIDENCE, name + ".log"), "\n".join(lines) + "\n")


all_results = []


def record_result(test_id, test_case, checks, evidence_files):
    expected_text = "; ".join(what + " = " + str(exp) for what, exp, obs in checks)
    observed_text = "; ".join(what + " = " + str(obs) for what, exp, obs in checks)
    passed = all(str(exp) == str(obs) for what, exp, obs in checks)
    all_results.append({
        "test_id": test_id,
        "test_case": test_case,
        "expected": expected_text,
        "observed": observed_text,
        "pass_fail": "PASS" if passed else "FAIL",
        "evidence": evidence_files,
    })


def create_test_files():
    files = {}

    files["synthetic_empty_header_only.csv"] = HEADER_LINE + "\n"

    files["synthetic_zero_bytes.csv"] = ""

    files["synthetic_missing_column.csv"] = (
        "order_id,date,region,category,quantity,unit_cost,returned\n"
        "ORD-9101,2026-01-05,North,Office,2,60,0\n")

    files["synthetic_constraint_violations.csv"] = "\n".join([
        HEADER_LINE,
        "ORD-9001,2026-01-05,North,Office,2,100,60,0",
        "ORD-9002,2026-01-06,North,Office,-3,100,60,0",
        "ORD-9003,2026-01-07,South,Home,2.5,100,60,0",
        "ORD-9004,2026-01-08,East,Home,1,abc,60,0",
        "ORD-9005,2026-01-09,West,Home,1,0,60,0",
        "ORD-9006,2026-01-10,North,Office,1,100,60,2",
        "ORD-9007,2026-01-11,Central,Office,1,100,60,0",
        "ORD-9008,2026-02-30,North,Office,1,100,60,0",
        "ORD-9009,2026/01/12,North,Office,1,100,60,0",
        "ORDX-9010,2026-01-13,North,Office,1,100,60,0",
        "ORD-9011,2026-01-14,North,Toys,1,100,60,0",
        "ORD-9012,2026-01-15,North,Office,1,100,,0",
        "ORD-9013,2026-01-16,North,Office,1,,60,0",
        "ORD-9014,2026-01-17,North,Office,1",
    ]) + "\n"

    files["synthetic_duplicates_logic.csv"] = "\n".join([
        HEADER_LINE,
        "ORD-8001,2026-03-01,North,Office,2,100,60,0",
        "ORD-8001,2026-03-01,North,  office  ,2,100,60,0",
        "ORD-8002,2026-03-02,East,Home,2,100,60,0",
        "ORD-8003,2026-03-02,East,Home,2,100,60,0",
        "ORD-8004,2026-03-03,West,Office,1,250,100,0",
        "ORD-8004,2026-03-03,West,Office,5,250,100,0",
    ]) + "\n"

    files["synthetic_revenue_arithmetic.csv"] = "\n".join([
        HEADER_LINE,
        "ORD-7001,2026-04-01,North,Office,3,19.99,10.00,0",
        "ORD-7002,2026-04-02,North,Office,4,80,50,1",
        "ORD-7003,2026-04-03,South,Home,7,0.10,0.05,0",
        "ORD-7004,2026-04-04,East,Home,2,250,100,0",
    ]) + "\n"

    paths = {}
    for name, text in files.items():
        paths[name] = os.path.join(TEST_INPUTS, name)
        save_text(paths[name], text)
    return paths


def main():
    os.makedirs(EVIDENCE, exist_ok=True)

    inspection = subprocess.run([sys.executable, PROFILER, RAW_FILE], capture_output=True, text=True)
    save_text(os.path.join(EVIDENCE, "00_raw_inspection.txt"), inspection.stdout)

    fingerprint_before = file_fingerprint(RAW_FILE)
    command, code, out, err = run_cleaner(RAW_FILE, OUTPUT)
    if code != 0:
        sys.exit("The cleaning program failed on the real file:\n" + err)

    test_files = create_test_files()

    folder = os.path.join(TEST_RUNS, "T01_normal")
    command, code, out, err = run_cleaner(RAW_FILE, folder)
    clean = read_csv_file(os.path.join(folder, "retail-sales-clean.csv"))
    quarantine = read_csv_file(os.path.join(folder, "retail-sales-quarantine.csv"))
    duplicates = read_csv_file(os.path.join(folder, "retail-sales-duplicates-removed.csv"))

    ids = [row["order_id"] for row in clean]
    categories = sorted(set(row["category"] for row in clean))
    revenue_rows = [row for row in clean if row["line_revenue"] != ""]
    total_revenue = sum(float(row["line_revenue"]) for row in revenue_rows)
    bad_dates = [r for r in quarantine if "INVALID_DATE" in r["quarantine_reasons"]]
    no_prices = [r for r in quarantine if "MISSING_UNIT_PRICE" in r["quarantine_reasons"]]
    both = [r for r in bad_dates if "MISSING_UNIT_PRICE" in r["quarantine_reasons"]]
    same_as_main_output = True
    for file_name in os.listdir(OUTPUT):
        if file_fingerprint(os.path.join(folder, file_name)) != file_fingerprint(os.path.join(OUTPUT, file_name)):
            same_as_main_output = False

    checks = [
        ("exit code", 0, code),
        ("raw rows read", 525, summary_number(folder, "raw_data_rows_read")),
        ("exact duplicates removed", 25, len(duplicates)),
        ("quarantined rows", 17, len(quarantine)),
        ("clean rows", 483, len(clean)),
        ("clean + duplicates + quarantined", 525, len(clean) + len(duplicates) + len(quarantine)),
        ("quarantined rows with invalid date", 10, len(bad_dates)),
        ("quarantined rows with missing price", 8, len(no_prices)),
        ("rows with both problems", 1, len(both)),
        ("every order_id in the clean file is unique", True, len(ids) == len(set(ids))),
        ("categories in the clean file", "['Accessories', 'Electronics', 'Home', 'Office']", categories),
        ("raw rows whose category was tidied", 9, summary_number(folder, "category_labels_standardised_rows")),
        ("clean rows with line_revenue", 444, len(revenue_rows)),
        ("total line_revenue", "699180.00", "{:.2f}".format(total_revenue)),
        ("second run gives identical files", True, same_as_main_output),
    ]
    extra = "Quarantined rows found (row number in raw file, order_id, reason):\n"
    for row in quarantine:
        extra += "  %s  %s  %s\n" % (row["source_row"], row["order_id"], row["quarantine_reasons"])
    save_evidence_log("T01_normal_input", "The real file with 525 rows", command, code, out, err, folder, extra)
    record_result("T01", "Normal input", checks,
                  "validation/evidence/T01_normal_input.log; validation/evidence/00_raw_inspection.txt; "
                  "validation/evidence/09_independent_pandas_check.txt; validation/test_runs/T01_normal/")

    checks = []
    for file_name in ["synthetic_empty_header_only.csv", "synthetic_zero_bytes.csv"]:
        label = file_name.replace("synthetic_", "").replace(".csv", "")
        folder = os.path.join(TEST_RUNS, "T02_" + label)
        command, code, out, err = run_cleaner(test_files[file_name], folder)
        says_empty = ("no data rows" in err) or ("no header row" in err)
        checks.append((label + ": exit code", 2, code))
        checks.append((label + ": clear error message shown", True, says_empty))
        checks.append((label + ": output files created", "[]", files_in(folder)))
        save_evidence_log("T02_empty_input__" + label, "Empty input: " + file_name,
                          command, code, out, err, folder)
    record_result("T02", "Missing or empty input (a file with only a header, and a file with nothing in it)", checks,
                  "validation/evidence/T02_empty_input__*.log; validation/test_inputs/synthetic_empty_header_only.csv; "
                  "validation/test_inputs/synthetic_zero_bytes.csv")

    folder = os.path.join(TEST_RUNS, "T03_constraint_violations")
    command, code, out, err = run_cleaner(test_files["synthetic_constraint_violations.csv"], folder)
    clean = read_csv_file(os.path.join(folder, "retail-sales-clean.csv"))
    reason_of = {}
    for row in read_csv_file(os.path.join(folder, "retail-sales-quarantine.csv")):
        reason_of[row["order_id"]] = row["quarantine_reasons"]
    expected_reason = {
        "ORD-9002": "INVALID_QUANTITY", "ORD-9003": "INVALID_QUANTITY",
        "ORD-9004": "INVALID_UNIT_PRICE", "ORD-9005": "INVALID_UNIT_PRICE",
        "ORD-9006": "INVALID_RETURNED", "ORD-9007": "INVALID_REGION",
        "ORD-9008": "INVALID_DATE", "ORD-9009": "INVALID_DATE",
        "ORDX-9010": "ORDER_ID_FORMAT", "ORD-9011": "INVALID_CATEGORY",
        "ORD-9012": "INVALID_UNIT_COST", "ORD-9013": "MISSING_UNIT_PRICE",
        "ORD-9014": "MALFORMED_ROW",
    }
    checks = [
        ("exit code", 0, code),
        ("rows in the clean file (only ORD-9001 is good)", "['ORD-9001']", [row["order_id"] for row in clean]),
        ("quarantined rows", 13, len(reason_of)),
        ("every bad row has the right reason", True, reason_of == expected_reason),
        ("clean + duplicates + quarantined equals raw rows", "PASS", summary_number(folder, "reconciliation_status")),
    ]
    extra = "Reason given for each quarantined row:\n"
    for order_id in reason_of:
        extra += "  %-10s %s\n" % (order_id, reason_of[order_id])
    save_evidence_log("T03_constraint_violation", "13 rows that each break one rule, and 1 good row",
                      command, code, out, err, folder, extra)
    record_result("T03", "Constraint violation (13 rows that break a rule, 1 good row)", checks,
                  "validation/evidence/T03_constraint_violation.log; validation/test_inputs/synthetic_constraint_violations.csv")

    folder = os.path.join(TEST_RUNS, "T04_file_not_found")
    command, code, out, err = run_cleaner(os.path.join(TEST_INPUTS, "this_file_does_not_exist.csv"), folder)
    checks = [
        ("exit code", 2, code),
        ("clear error message shown", True, "not found" in err),
        ("output files created", "[]", files_in(folder)),
    ]
    save_evidence_log("T04_input_file_missing", "The input file path does not exist", command, code, out, err, folder)
    record_result("T04", "Input file does not exist", checks, "validation/evidence/T04_input_file_missing.log")

    folder = os.path.join(TEST_RUNS, "T05_missing_column")
    command, code, out, err = run_cleaner(test_files["synthetic_missing_column.csv"], folder)
    checks = [
        ("exit code", 2, code),
        ("error message names the missing column unit_price", True, "unit_price" in err),
        ("output files created", "[]", files_in(folder)),
    ]
    save_evidence_log("T05_missing_required_column", "The header has no unit_price column",
                      command, code, out, err, folder)
    record_result("T05", "Required column (unit_price) is missing from the header", checks,
                  "validation/evidence/T05_missing_required_column.log; validation/test_inputs/synthetic_missing_column.csv")

    folder = os.path.join(TEST_RUNS, "T06_duplicate_logic")
    command, code, out, err = run_cleaner(test_files["synthetic_duplicates_logic.csv"], folder)
    clean = read_csv_file(os.path.join(folder, "retail-sales-clean.csv"))
    duplicates = read_csv_file(os.path.join(folder, "retail-sales-duplicates-removed.csv"))
    reasons_8004 = [r["quarantine_reasons"]
                    for r in read_csv_file(os.path.join(folder, "retail-sales-quarantine.csv"))
                    if r["order_id"] == "ORD-8004"]
    first_copy_row = [r["source_row"] for r in clean if r["order_id"] == "ORD-8001"]
    checks = [
        ("exit code", 0, code),
        ("row removed as an exact copy (row number in file)", "['3']", [r["source_row"] for r in duplicates]),
        ("first copy of ORD-8001 that was kept (row number)", "['2']", first_copy_row),
        ("same amounts but different order_id: both kept", "['ORD-8001', 'ORD-8002', 'ORD-8003']",
         [r["order_id"] for r in clean]),
        ("same order_id with different details: both set aside",
         "['CONFLICTING_ORDER_ID', 'CONFLICTING_ORDER_ID']", reasons_8004),
        ("3 clean + 1 duplicate + 2 quarantined equals 6 raw rows", "PASS", summary_number(folder, "reconciliation_status")),
    ]
    save_evidence_log("T06_duplicate_logic", "Exact copy, same amounts, and conflicting copy",
                      command, code, out, err, folder)
    record_result("T06", "Duplicate order ID logic (exact copy, same amounts, conflicting copy)", checks,
                  "validation/evidence/T06_duplicate_logic.log; validation/test_inputs/synthetic_duplicates_logic.csv")

    folder = os.path.join(TEST_RUNS, "T07_revenue_arithmetic")
    command, code, out, err = run_cleaner(test_files["synthetic_revenue_arithmetic.csv"], folder)
    revenue_of = {}
    for row in read_csv_file(os.path.join(folder, "retail-sales-clean.csv")):
        revenue_of[row["order_id"]] = row["line_revenue"]
    checks = [
        ("exit code", 0, code),
        ("ORD-7001: 3 x 19.99", "59.97", revenue_of.get("ORD-7001")),
        ("ORD-7002: returned, so line_revenue", "(blank)", revenue_of.get("ORD-7002") or "(blank)"),
        ("ORD-7003: 7 x 0.10", "0.70", revenue_of.get("ORD-7003")),
        ("ORD-7004: 2 x 250", "500.00", revenue_of.get("ORD-7004")),
    ]
    save_evidence_log("T07_revenue_arithmetic", "quantity x unit_price, decimals, and returned rows",
                      command, code, out, err, folder)
    record_result("T07", "line_revenue = quantity x unit_price (decimals work, returned rows stay blank)", checks,
                  "validation/evidence/T07_revenue_arithmetic.log; validation/test_inputs/synthetic_revenue_arithmetic.csv")

    fingerprint_after = file_fingerprint(RAW_FILE)
    checks = [
        ("fingerprint before equals fingerprint after", True, fingerprint_before == fingerprint_after),
        ("SHA-256 fingerprint of input/retail-sales-raw.csv", fingerprint_before, fingerprint_after),
    ]
    save_text(os.path.join(EVIDENCE, "T08_raw_input_unchanged.log"),
              "EVIDENCE LOG: T08 raw input unchanged\n" + "=" * 70 + "\n"
              "Fingerprint (SHA-256) before running the cleaning program: " + fingerprint_before + "\n"
              "Fingerprint (SHA-256) after running the cleaning program : " + fingerprint_after + "\n")
    record_result("T08", "The raw input file is not changed by the cleaning run", checks,
                  "validation/evidence/T08_raw_input_unchanged.log")

    with open(RESULT_FILE, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, lineterminator="\n",
                                fieldnames=["test_id", "test_case", "expected", "observed", "pass_fail", "evidence"])
        writer.writeheader()
        writer.writerows(all_results)

    print("ID    RESULT  TEST CASE")
    for result in all_results:
        print("%-5s %-7s %s" % (result["test_id"], result["pass_fail"], result["test_case"]))
    print("\nResults saved in", short_path(RESULT_FILE))
    if all(result["pass_fail"] == "PASS" for result in all_results):
        sys.exit(0)
    sys.exit(1)


if __name__ == "__main__":
    main()