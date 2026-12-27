#!/bin/sh
# The whole audit on 957 real rows and 202 notes. Set QUITTANCE_MODEL to think again, or leave it out to use the kept answers.
set -e
cd "$(dirname "$0")/.."
: "${DATABASE_URL:?Set DATABASE_URL to an empty Postgres database}" "${MEKO_TOKEN:?Set MEKO_TOKEN, for example to \$(meko token)}"
[ -n "$QUITTANCE_MODEL" ] || export QUITTANCE_ANSWERS="${QUITTANCE_ANSWERS:-sample/answers.jsonl}"
python -m quittance.load sample/grants.csv --db "$DATABASE_URL"
eval "$(python -m quittance.library sample/notes --quiet)"
export MEKO_LIBRARY_ID MEKO_DATAPACK_ID
python -m quittance.run sample --notes sample/notes "$@"
python -m quittance.report sample out/sample.json --short
