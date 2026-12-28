"""Get one agency's grants from USAspending, the United States' own record of federal awards.

USAspending publishes a file for each department and fiscal year. This reads the health department's files since 2008, which is as far
back as they go, and keeps every grant and cooperative agreement of one agency: the Health Resources and Services Administration. What
it keeps is copied as published, columns and all. Every later change to an award is a row of its own.

  python -m quittance.usaspending data/us/grants.csv

Stop it and start it again as you like: years already read are kept.
"""
import argparse
import csv
import io
import json
import shutil
import urllib.request
import zipfile
from pathlib import Path

LIST = "https://api.usaspending.gov/api/v2/bulk_download/list_monthly_files/"
DEPARTMENT, AGENCY = 68, "Health Resources and Services Administration"
GRANTS = ("02", "03", "04", "05")       # block, formula and project grants, and cooperative agreements
YEARS = range(2008, 2026)       # in December 2026 the file for 2026 held nothing from this agency yet
COLUMNS = ("assistance_transaction_unique_key assistance_award_unique_key award_id_fain modification_number "
           "federal_action_obligation total_obligated_amount action_date period_of_performance_start_date "
           "period_of_performance_current_end_date awarding_agency_name awarding_sub_agency_code awarding_sub_agency_name "
           "recipient_uei recipient_name recipient_name_raw recipient_city_name recipient_state_code cfda_number cfda_title "
           "assistance_type_code transaction_description prime_award_base_transaction_description business_types_code "
           "correction_delete_indicator_code action_type_code record_type_code usaspending_permalink last_modified_date").split()
VIEWS = ("rows", "rounds")
NEEDED = {"assistance_transaction_unique_key", "assistance_award_unique_key", "federal_action_obligation", "action_date",
          "period_of_performance_start_date", "period_of_performance_current_end_date", "recipient_name", "cfda_title"}


def address(year: int) -> str:
    asked = json.dumps({"agency": DEPARTMENT, "fiscal_year": year, "type": "assistance"}).encode()
    request = urllib.request.Request(LIST, asked, {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=60) as reply:
        return next(f["url"] for f in json.load(reply)["monthly_files"] if f["fiscal_year"] == year)


def one_year(year: int, folder: Path) -> Path:
    kept, whole = folder / f"{year}.csv", folder / f"{year}.zip"
    if kept.exists():
        return kept
    with urllib.request.urlopen(address(year), timeout=120) as reply, whole.open("wb") as f:
        shutil.copyfileobj(reply, f, 1 << 20)
    partial = kept.with_suffix(".part")
    with zipfile.ZipFile(whole) as z, partial.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        for name in sorted(z.namelist()):
            rows = csv.reader(io.TextIOWrapper(z.open(name), "utf-8-sig", newline=""))
            places = {c: i for i, c in enumerate(next(rows))}
            wanted, agency, kind = [places[c] for c in COLUMNS], places["awarding_sub_agency_name"], places["assistance_type_code"]
            writer.writerows([r[i] for i in wanted] for r in rows if r[agency] == AGENCY and r[kind] in GRANTS)
    partial.rename(kept)
    whole.unlink()
    return kept


def fetch(out: Path, say=print) -> int:
    folder = out.with_suffix(".years")
    folder.mkdir(parents=True, exist_ok=True)
    count = 0
    with out.open("w", newline="", encoding="utf-8") as f:
        f.write(",".join(COLUMNS) + "\n")
        for year in YEARS:
            text = one_year(year, folder).read_text(encoding="utf-8")
            f.write(text)
            rows = sum(1 for _ in csv.reader(io.StringIO(text)))
            count += rows
            say(f"{year}: {rows:,} rows", flush=True)
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("out", type=Path)
    print(f"{fetch(parser.parse_args().out):,} rows")
