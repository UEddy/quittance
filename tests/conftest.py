"""Made-up rows, used only to test the code. No figure from here belongs in a result."""
import csv
import json
import os

import psycopg
import pytest

from quittance import agents, investigate
from quittance.checks import digest
from quittance.load import COLUMNS, load
from quittance.memory import Found

DSN = os.environ.get("TEST_DATABASE_URL", "")


def row(ref, name, value, start, amendment=0, end=None, bn="", org="dept-a", program="Program A", kind="F", number=""):
    return dict.fromkeys(COLUMNS, "") | dict(
        ref_number=ref, amendment_number=amendment, recipient_legal_name=name, agreement_value=value,
        agreement_start_date=start, agreement_end_date=end or start, recipient_business_number=bn,
        owner_org=org, owner_org_title=f"{org} | {org} fr", prog_name_en=program, agreement_number=number, recipient_type=kind)


@pytest.fixture
def db():
    with psycopg.connect(DSN) as connection:
        connection.execute("drop schema if exists grants cascade")
        yield connection
        connection.rollback()


@pytest.fixture
def fill(db, tmp_path):
    def _fill(*rows, only=None):
        path = tmp_path / f"{len(rows)}-{abs(hash(str(rows)))}.csv"
        with path.open("w", newline="") as f:
            writer = csv.DictWriter(f, COLUMNS)
            writer.writeheader()
            writer.writerows(rows)
        return load(db, path, only)
    return _fill


class FakeMeko:
    """Follows Meko's rules: a learning is private until promoted, a session is one case, a seed is one turn."""

    def __init__(self):
        self.private, self.shared, self.opened, self.said, self.files = {}, [], {}, {}, {}

    def open_case(self, agent, title, run="", about=None):
        key = (run, agent, about["key"]) if run else len(self.opened)
        return self.opened.setdefault(key, {"id": f"case-{len(self.opened)}", "agent_id": agent, "run_id": run,
                                            "metadata": about or {}})["id"]

    def keep_file(self, case, agent, name, value):
        self.files[digest(value)] = json.loads(json.dumps(value))
        return digest(value)

    def file(self, case, agent, content_hash):
        return self.files[content_hash]

    def record(self, case, agent, asked, answered, reasoning, plan, kept=None):
        turn = {"input": asked, "output": answered, "reasoning": reasoning, "created_at": "2026-12-27T00:00:00Z",
                "metadata": json.loads(json.dumps(kept or {}))}
        self.said.setdefault(case, {})[(kept or {}).get("kind", asked), (kept or {}).get("again")] = turn

    def cases(self, run):
        return [{**c, "message_count": len(self.said.get(c["id"], {}))} for c in self.opened.values() if c["run_id"] == run]

    def turns(self, case, agent):
        return list(self.said[case].values())

    def propose(self, case, agent, text, metadata):
        self.private[f"m{len(self.private)}"] = text
        return f"m{len(self.private) - 1}"

    def approve(self, case, agent, memory_id):
        self.shared.append(Found(self.private[memory_id], memory_id, 1.0))

    def approved(self, case, agent, question):
        return list(self.shared)


@pytest.fixture
def meko():
    return FakeMeko()


class FakeModel:
    """Says what a test tells it to. `says` maps what is being thought about to an answer, or to a function of the question."""

    def __init__(self, **says):
        self.says, self.questions = says, []

    def ask(self, system, asked, schema, room=0):
        self.questions.append(asked)
        for words, answer in self.says.items():
            if set(schema["properties"]) == set(SHAPES[words]["properties"]):
                said = answer(asked) if callable(answer) else answer
                return {"asked": digest([system, asked])[:20], "said": said, "prompt_tokens": 10, "answer_tokens": 5, "ms": 1}
        raise AssertionError(f"nobody told the model what to say about {sorted(schema['properties'])}")

    def about(self):
        return {"name": "a stand-in"}


SHAPES = {"searches": investigate.SEARCHES, "note": investigate.READ, "scope": investigate.SCOPE, "other": investigate.OTHER, "same": investigate.SAME,
          "habit": investigate.HABIT, "explains": agents.EXPLAINS, "seal": agents.VERDICT}


class FakeLibrary:
    def __init__(self, **passages):
        self.kept = passages

    def open_case(self, *_, **__):
        return "desk"

    def passages(self, case, agent, question, limit=20):
        return [{"note": n, "text": t, "score": 1.0} for n, t in self.kept.items()]
