"""A second shelf for Canada: the names each registered charity has gone by, from the government's yearly lists of charities.

When an organization takes a name that shares no word with its old one, no search of the grant records will find it. The list of charities
gives every charity one number for life, so two names under one number are one organization. This reads the list for some of the years since
2000 from open.canada.ca's own data service and keeps the charities that changed name and that the grant records mention. Many older lists
were published again with newer names, so a year here says which list a name is in, not when it was used.

  QUITTANCE_COUNTRY=canada-register python -m quittance.library data/register
"""
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import psycopg

from .fetch import SERVICE
from .names import words

SHELF = "charity-register"
LISTS = {2000: "3c778b82-1887-4d44-90d4-282957483884", 2004: "cd4ca9f2-17a1-437d-8b1d-59a076c40158", 2006: "0c0537c5-8937-44c5-a37f-d924f6385719",
         2008: "7fb4a85e-b344-46a1-b924-e2928ccd2da3", 2012: "b756a1f1-4ace-4633-86e4-147b09a0d92d", 2018: "1d8845d2-9a88-4b9f-a25d-81a9cbec028f",
         2024: "694fdc72-eae4-4ee0-83eb-832ab7b230e3"}
PAGE = "https://open.canada.ca/data/en/dataset/80c00cdb-1358-415c-bb8b-0de7f12675b8"      # the latest of them


def ask(resource: str, offset: int) -> list[dict]:
    """One page of a list. The service gives at most 1,000 rows at a time and says when it is asked too often."""
    query = urllib.parse.urlencode({"resource_id": resource, "limit": 1000, "offset": offset, "sort": "_id", "fields": "BN,Legal Name"})
    for wait in (0.7, 20, 60, 120):
        time.sleep(wait)
        try:
            with urllib.request.urlopen(f"{SERVICE}?{query}", timeout=120) as reply:
                return json.load(reply)["result"]["records"]
        except urllib.error.HTTPError as error:
            if error.code != 429:
                raise
    raise SystemExit("open.canada.ca still asks for fewer questions. Run the same line again later.")


def listed(out: Path) -> dict[int, list]:
    """Every list as (number, name) pairs, each kept in a file of its own so that a stopped fetch carries on."""
    out.mkdir(parents=True, exist_ok=True)
    lists = {}
    for year, resource in LISTS.items():
        kept = out / f"{year}.json"
        if not kept.exists():
            rows = []
            while page := ask(resource, len(rows)):
                rows += page
            kept.write_text(json.dumps([[r["BN"][:9], " ".join(r["Legal Name"].split())] for r in rows if r["BN"] and r["Legal Name"]],
                                       ensure_ascii=False), encoding="utf-8")
        lists[year] = json.loads(kept.read_text(encoding="utf-8"))
    return lists


def renamed(lists: dict[int, list]) -> list[dict]:
    """The charities listed under more than one name, and the lists each name is in."""
    charities = {}
    for year, rows in sorted(lists.items()):
        for number, name in rows:
            charities.setdefault(number, {}).setdefault(" ".join(words(name)), [name, []])[1].append(year)
    return [{"number": number, "date_received": f"{max(max(years) for _, years in names.values())}-12-31", "names": list(names.values())}
            for number, names in sorted(charities.items()) if len(names) > 1]


def fetch(out: Path) -> list[dict]:
    kept = out / "register.json"
    if not kept.exists():
        found = renamed(listed(out))
        with psycopg.connect(os.environ["DATABASE_URL"]) as db:
            in_grants = {" ".join(words(name)) for name, in db.execute("select distinct recipient from grants.latest_version where recipient is not null")}
            numbers = {key[3:] for key, in db.execute("select distinct recipient_key from grants.latest_version where recipient_key like 'bn:%%'")}
        found = [c for c in found if c["number"] in numbers or any(" ".join(words(name)) in in_grants for name, _ in c["names"])]
        kept.write_text(json.dumps(found, ensure_ascii=False), encoding="utf-8")
    return json.loads(kept.read_text(encoding="utf-8"))


def key(charity: dict) -> str:
    return f"{charity['number']}_{charity['date_received']}"


def worth_reading(charity: dict) -> bool:
    return len(charity["names"]) > 1


def where(years: list[int]) -> str:
    return f"list for {years[0]}" if len(years) == 1 else f"lists for {', '.join(map(str, years[:-1]))} and {years[-1]}"


def lines(charity: dict) -> list[str]:
    return [f"In the {where(years)}: {name}." for name, years in charity["names"]]


def text(charity: dict) -> str:
    return f"# Registered charity {charity['number']} ({charity['date_received']})\n\n" + "\n\n".join(lines(charity))


def address(charity: dict) -> str:
    return PAGE


def suits(charity: dict, facts: dict) -> bool:
    """Is this charity the organization that stopped? Its number says so, or the exact name does."""
    return facts["recipient_key"] == f"bn:{charity['number']}" or words(facts["recipient"]) in [words(name) for name, _ in charity["names"]]


def other_names(charity: dict, name: str) -> list[str]:
    return [other for other, _ in charity["names"] if words(other) != words(name)]


def proof(charity: dict) -> str:
    """One line for a reason's evidence: the number, the names under it and where the list is."""
    names = "; ".join(f"{name} ({where(years)})" for name, years in charity["names"])
    return f"List of charities, one number, {charity['number']}: {names}, {charity['date_received']}: {PAGE}"
