"""The library the investigator reads about the United States: every notice one agency has printed in the Federal Register.

Federal agencies print a notice when they extend grants or add money to them without a new competition. The Federal Register asks programs
to use its data service and nothing else, so what is kept is what the service gives: a notice's title, its summary and its dates. The
summaries are written by the agency and are in the public domain. No key is needed.

  QUITTANCE_COUNTRY=us python -m quittance.library data/us/notices
"""
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

SERVICE = "https://www.federalregister.gov/api/v1/documents.json"
SHELF = "federal-register-notices"
AGENCY = "health-resources-and-services-administration"
FIELDS = ("document_number", "title", "abstract", "action", "dates", "publication_date", "html_url")
SPANS = ((1994, 2004), (2005, 2012), (2013, 2019), (2020, 2030))    # the service shows at most 2,000 results for one question


def ask(first: int, last: int, page: int) -> dict:
    query = urllib.parse.urlencode(
        [("per_page", 500), ("page", page), ("order", "oldest"), ("conditions[agencies][]", AGENCY), ("conditions[type][]", "NOTICE"),
         ("conditions[publication_date][gte]", f"{first}-01-01"), ("conditions[publication_date][lte]", f"{last}-12-31"),
         *(("fields[]", f) for f in FIELDS)])
    with urllib.request.urlopen(f"{SERVICE}?{query}", timeout=60) as reply:
        return json.load(reply)


def fetch(out: Path) -> list[dict]:
    kept = out / "notices.json"
    if kept.exists():
        return json.loads(kept.read_text(encoding="utf-8"))
    found = {}
    for first, last in SPANS:
        page, pages = 1, 1
        while page <= pages:
            reply = ask(first, last, page)
            pages = reply.get("total_pages", 0)
            found |= {d["document_number"]: d for d in reply.get("results", [])}
            page += 1
            time.sleep(1)
    notices = [{"number": d["document_number"], "title_en": " ".join(d["title"].split()), "date_received": d["publication_date"],
                "address": d["html_url"], "summary": " ".join((d["abstract"] or "").split()), "action": d["action"] or "",
                "dates": " ".join((d["dates"] or "").split())} for d in found.values()]
    out.mkdir(parents=True, exist_ok=True)
    kept.write_text(json.dumps(notices, ensure_ascii=False), encoding="utf-8")
    return notices


def key(notice: dict) -> str:
    return f"{notice['number']}_{notice['date_received'][:10]}"


def worth_reading(notice: dict) -> bool:
    return bool(notice["summary"])


def text(notice: dict) -> str:
    parts = [f"# {notice['title_en']} ({notice['date_received'][:10]})", notice["summary"], notice["dates"]]
    return "\n\n".join(p for p in parts if p)


def address(notice: dict) -> str:
    return notice["address"]
