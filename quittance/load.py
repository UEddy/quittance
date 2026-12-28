"""Load a grants file: the full CSV from open.canada.ca or an export of a search there, or what quittance.usaspending wrote."""
import argparse
import csv
import hashlib
import re
import sys
from pathlib import Path

import psycopg

from .checks import SQL
from .country import here

COLUMNS = ("portal_id ref_number amendment_number amendment_date agreement_type recipient_type "
           "recipient_business_number recipient_legal_name recipient_operating_name recipient_province "
           "recipient_city prog_name_en agreement_title_en agreement_number agreement_value "
           "agreement_start_date agreement_end_date description_en expected_results_en "
           "additional_information_en owner_org owner_org_title").split()
VIEWS = ("rows", "first_version", "latest_version")
NEEDED = {"ref_number", "amendment_number", "recipient_legal_name", "agreement_value",
          "agreement_start_date", "owner_org"}


def load(db, path: Path, narrowed_to: str | None = None) -> int:
    csv.field_size_limit(sys.maxsize)
    columns, needed = here().load.COLUMNS, here().load.NEEDED
    sha = hashlib.sha256()
    with path.open("rb") as f:
        while block := f.read(1 << 20):
            sha.update(block)
    db.execute((SQL / here().schema).read_text())
    if db.execute("select 1 from grants.loads where sha256 = %s", (sha.hexdigest(),)).fetchone():
        return 0
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        header = [re.sub(r"\W+", "_", h.strip().lower()) for h in next(reader)]
        header = ["portal_id" if h == "_id" else h for h in header]
        if missing := needed - set(header):
            raise SystemExit(f"This file has no column for: {', '.join(sorted(missing))}")
        places = [header.index(c) if c in header else None for c in columns]
        load_id = db.execute(
            "insert into grants.loads (file_name, sha256, rows_loaded, narrowed_to) "
            "values (%s, %s, 0, %s) returning load_id",
            (path.name, sha.hexdigest(), narrowed_to)).fetchone()[0]
        count = 0
        with db.cursor().copy(f"copy grants.published (load_id, line_no, {', '.join(columns)}) from stdin") as copy:
            for count, row in enumerate(reader, 1):
                copy.write_row((load_id, reader.line_num, *(
                    (row[p].strip() or None) if p is not None and p < len(row) else None for p in places)))
    db.execute("update grants.loads set rows_loaded = %s where load_id = %s", (count, load_id))
    for view in here().load.VIEWS:
        db.execute(f"refresh materialized view grants.{view}")
        db.execute(f"analyze grants.{view}")
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--only", metavar="WHAT", help="what the file is limited to, if it isn't the whole file")
    parser.add_argument("--db", default="")
    args = parser.parse_args()
    with psycopg.connect(args.db) as db:
        print(f"{load(db, args.file, args.only):,} rows loaded")


if __name__ == "__main__":
    main()
