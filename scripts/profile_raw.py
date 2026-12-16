import csv
import sys
from datetime import datetime

COLUMNS = ["order_id", "date", "region", "category",
           "quantity", "unit_price", "unit_cost", "returned"]


def is_real_date(text):
    if len(text) != 10:
        return False
    try:
        datetime.strptime(text, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def count_values(values):
    counts = {}
    for value in values:
        counts[value] = counts.get(value, 0) + 1
    return counts


def tidy(row):
    values = []
    for name in COLUMNS:
        value = row[name].strip()
        if name == "category":
            value = value.title()
        values.append(value)
    return tuple(values)


def main(path):
    rows = []
    with open(path, newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        for row in reader:
            rows.append((reader.line_num, row))

    print("RAW DATA INSPECTION:", path)
    print("=" * 70)
    print("Data rows:", len(rows))
    print("Columns  :", len(COLUMNS), COLUMNS)

    print("\n1) BLANK VALUES IN EACH COLUMN")
    for name in COLUMNS:
        blanks = [1 for line, row in rows if row[name].strip() == ""]
        print("   %-11s %d" % (name, len(blanks)))

    print("\n2) MISSING PRICES (unit_price is blank)")
    missing = [(line, row["order_id"]) for line, row in rows if row["unit_price"].strip() == ""]
    print("   Rows with a blank unit_price:", len(missing))
    print("   (row number in file, order_id):", missing)

    print("\n3) INVALID DATES (not a real date in the form YYYY-MM-DD)")
    bad_dates = [(line, row["order_id"], row["date"])
                 for line, row in rows if not is_real_date(row["date"])]
    print("   Rows with an invalid date:", len(bad_dates))
    print("   (row number in file, order_id, value):", bad_dates)
    shapes = []
    for line, row in rows:
        shape = "".join("9" if ch.isdigit() else ch for ch in row["date"])
        shapes.append(shape)
    print("   Shapes of the date text (digits shown as 9):", count_values(shapes))

    print("\n4) DUPLICATE ORDER IDS")
    rows_per_id = {}
    for line, row in rows:
        rows_per_id.setdefault(row["order_id"], []).append(row)
    repeated = {oid: group for oid, group in rows_per_id.items() if len(group) > 1}

    identical = 0
    different = 0
    for oid, group in repeated.items():
        versions = set(tidy(row) for row in group)
        if len(versions) == 1:
            identical += 1
        else:
            different += 1
    extra_copies = sum(len(group) - 1 for group in repeated.values())
    print("   Different order_id values in the file    :", len(rows_per_id))
    print("   order_ids that appear more than once     :", len(repeated))
    print("   Rows that belong to those order_ids      :", sum(len(g) for g in repeated.values()))
    print("   order_ids whose copies are identical     :", identical)
    print("   order_ids whose copies differ            :", different)
    print("   Extra copies (rows after the first copy) :", extra_copies)

    print("\n5) CATEGORY NAMES AS THEY APPEAR IN THE FILE (square brackets show spaces)")
    categories = count_values([row["category"] for line, row in rows])
    for name in sorted(categories):
        print("   [%s]  %d" % (name, categories[name]))

    print("\n6) OTHER COLUMNS")
    print("   region   :", count_values([row["region"] for line, row in rows]))
    print("   returned :", count_values([row["returned"] for line, row in rows]))
    print("   quantity :", dict(sorted(count_values([row["quantity"] for line, row in rows]).items())))
    print("   unit_price:", dict(sorted(count_values([row["unit_price"] for line, row in rows]).items())))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python scripts/profile_raw.py input/retail-sales-raw.csv")
    main(sys.argv[1])