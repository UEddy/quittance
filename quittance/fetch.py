"""Download the whole grants file from open.canada.ca's own data service, 1,000 rows at a time.

Stop it and start it again as you like: pages already on disk are kept. The full file takes about ten minutes.
"""
import argparse
import csv
import io
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .load import COLUMNS

SERVICE = "https://open.canada.ca/data/en/api/3/action/datastore_search"
RESOURCE = "1d15a62f-5656-49ad-8c88-f40ce689d831"
FIELDS = ["_id", *COLUMNS[1:]]
PAGE = 1000


def ask(offset: int, **extra) -> dict:
    query = urllib.parse.urlencode({"resource_id": RESOURCE, "limit": PAGE, "offset": offset, "sort": "_id",
                                    "fields": ",".join(FIELDS), "records_format": "csv", **extra})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(f"{SERVICE}?{query}", timeout=120) as reply:
                return json.load(reply)["result"]
        except (urllib.error.URLError, TimeoutError):
            if attempt == 4:
                raise
            time.sleep(3 * (attempt + 1))


def fetch(out: Path) -> int:
    pages = out.with_suffix(".pages")
    pages.mkdir(parents=True, exist_ok=True)
    total = ask(0, include_total="true")["total"]

    def page(offset):
        path = pages / f"{offset:08d}.csv"
        if not path.exists():
            text = ask(offset, include_total="false")["records"]
            path.with_suffix(".part").write_text(text, encoding="utf-8")
            path.with_suffix(".part").rename(path)
        return path

    seen = set()
    with ThreadPoolExecutor(3) as pool, out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(FIELDS)
        for path in pool.map(page, range(0, total, PAGE)):
            for row in csv.reader(io.StringIO(path.read_text(encoding="utf-8"))):
                if row[0] not in seen:
                    seen.add(row[0])
                    writer.writerow(row)
    if len(seen) != total:
        raise SystemExit(f"Got {len(seen):,} of {total:,} rows. Delete {pages} and try again.")
    return total


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    print(f"{fetch(parser.parse_args().out):,} rows")
