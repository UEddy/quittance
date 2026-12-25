"""Made-up rows, used only to test the code. No figure from here belongs in a result."""
import csv
import os

import psycopg
import pytest

from quittance.load import COLUMNS, load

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
    """Follows Meko's rule that a learning is private until promoted. For tests only."""

    def __init__(self):
        self.private, self.shared, self.log, self.cases = {}, [], [], 0

    def open_case(self, agent, title):
        self.cases += 1
        return f"case-{self.cases}"

    def keep_file(self, *a):
        pass

    def record(self, *a):
        self.log.append(a)

    def propose(self, case, agent, text, metadata):
        self.private[f"m{len(self.private)}"] = text
        return f"m{len(self.private) - 1}"

    def approve(self, case, agent, memory_id):
        self.shared.append(self.private[memory_id])

    def approved(self, case, agent, question):
        return list(self.shared)


@pytest.fixture
def meko():
    return FakeMeko()
