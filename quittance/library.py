"""The library the investigator reads: every Question Period note the Government of Canada has published, and its budgets.

Departments write these notes to brief their minister, and publish them under the Open Government Licence. The budgets are described in
budgets.py. This fetches the notes from open.canada.ca's own data service and puts each one into Meko's knowledge base, in a datapack of its own so that
a search for shared reasons never has to compete with 7,000 documents.

  python -m quittance.library data/notes

With QUITTANCE_COUNTRY=us it does the same with the notices described in notices.py.

It prints two lines to put in your environment: the library it made, and a second empty datapack for a run to work in.
"""
import argparse
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from . import budgets
from .country import here
from .fetch import SERVICE
from .memory import Meko

RESOURCE = "c55a2862-7ec4-462c-a844-22acab664812"
FIELDS = ("_id,reference_number,title_en,question_en,date_received,response_en,background_en,owner_org")
AGENT, SHELF = "librarian", "question-period-notes"


def fetch(out: Path) -> list[dict]:
    return minister_notes(out) + budgets.fetch(out)


def minister_notes(out: Path) -> list[dict]:
    kept = out / "notes.json"
    if kept.exists():
        return json.loads(kept.read_text())
    notes = []
    while True:
        query = urllib.parse.urlencode({"resource_id": RESOURCE, "limit": 500, "offset": len(notes), "sort": "_id",
                                        "fields": FIELDS})
        with urllib.request.urlopen(f"{SERVICE}?{query}", timeout=120) as reply:
            page = json.load(reply)["result"]["records"]
        if not page:
            break
        notes += page
    out.mkdir(parents=True, exist_ok=True)
    kept.write_text(json.dumps(notes))
    return notes


def key(note: dict) -> str:
    """The name a search result carries back. Reference numbers repeat between departments, so the department is in it."""
    ref = "".join(c if c.isalnum() else "-" for c in note["reference_number"])
    return f"{note['owner_org']}_{ref}_{note['date_received'][:10]}"


def worth_reading(note: dict) -> bool:
    return bool(note["response_en"] or note["background_en"])


def text(note: dict) -> str:
    parts = [f"# {note['title_en']} ({note['date_received'][:10]})", note["question_en"], note["response_en"],
             note["background_en"]]
    return "\n\n".join(p.strip() for p in parts if p and p.strip())


def address(note: dict) -> str:
    return note.get("address") or f"https://search.open.canada.ca/qpnotes/record/{note['owner_org']}%2C{urllib.parse.quote(note['reference_number'], safe='')}"


def fill(meko: Meko, notes: list[dict], out: Path, say=print):
    files = out / "files"
    files.mkdir(exist_ok=True)
    key, text = here().sources.key, here().sources.text
    case = meko.open_case(AGENT, "Fill the library", "library", {"key": "fill"})
    waiting = []
    for n, note in enumerate(notes, 1):
        path = files / f"{key(note)}.md"
        path.write_text(text(note), encoding="utf-8")
        reply = meko.call("knowledgebase_upload_file", conversation_id=case, agent_id=AGENT, path=str(path.resolve()))
        if reply["state"] == "indexing":
            waiting.append(reply["document_key"])
        while len(waiting) > 60 or (n == len(notes) and waiting):
            state = meko.call("knowledgebase_document_status", conversation_id=case, agent_id=AGENT,
                              document_key=waiting[0])
            if state["state"] == "indexing":
                time.sleep(0.2)
                continue
            if state["state"] == "failed":
                print(f"{waiting[0].rsplit('/', 1)[-1]}: {state['message']}", file=sys.stderr)
            waiting.pop(0)
        if n % 500 == 0:
            say(f"{n:,} of {len(notes):,} notes", flush=True)


def datapack(meko: Meko, name: str) -> str:
    here = meko.call("conversation_create", agent_id=AGENT, title="Make a datapack")["id"]
    return meko.call("datapack_create", name=f"{name}-{int(time.time())}", conversation_id=here, datapack_id="")["datapack_id"]


def main():
    p = argparse.ArgumentParser(prog="quittance.library", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("out", type=Path)
    p.add_argument("--quiet", action="store_true", help="print only the two ids")
    a = p.parse_args()
    shelf, meko = here().sources, Meko()
    notes = [n for n in shelf.fetch(a.out) if shelf.worth_reading(n)]
    meko.datapack = ""
    work, meko.datapack = datapack(meko, "quittance-run"), datapack(meko, shelf.SHELF)
    print(f"MEKO_LIBRARY_ID={meko.datapack}\nMEKO_DATAPACK_ID={work}", flush=True)
    fill(meko, notes, a.out, print if not a.quiet else lambda *_, **__: None)


if __name__ == "__main__":
    main()
