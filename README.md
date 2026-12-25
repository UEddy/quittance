# Quittance

Agents run fixed SQL checks over Canada's published grants and contributions and raise leads. When a
reviewer clears a lead, the approved reason goes into shared memory in Meko, and other agents test it
against the records before raising the same false alarm.

A lead is something to look into. It is never a claim of fraud.

## Run it

You need Python 3.11, Postgres and Meko (local or cloud).

    pip install -e .
    export DATABASE_URL=postgresql://localhost/grants
    python -m quittance.fetch data/grants.csv        # about ten minutes
    python -m quittance.load data/grants.csv --db "$DATABASE_URL"

    export MEKO_TOKEN=$(meko token) MEKO_DATAPACK_ID=...
    python -m desk look went_quiet --as auditor-1
    python -m desk clear decisions/ymca-three-rivers.json
    python -m desk approve CASE MEMORY
    python -m desk look went_quiet --as auditor-2

## What the records need before they can be trusted

- `agreement_value` restates the total on every amendment, so rows are never summed.
- Some departments publish each amendment under a new reference number. Those are joined by the ending of
  the number and the start date. A few older records still can't be joined and may count twice.
- Business numbers are missing or placeholders on many rows. The same name with and without a number is
  treated as one organization when asking who went quiet.

## Whose decisions these are

The clearances in `decisions/` were written for this entry from public sources. No real auditor made them.

## Tests

    pip install -e '.[test]'
    TEST_DATABASE_URL=postgresql://localhost/a_scratch_database pytest

The tests drop and recreate a schema named `grants` in that database. Their rows are made up.
