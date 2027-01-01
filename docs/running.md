# Run all of it

You need Python 3.11, Postgres 16, Meko and 10 GB of memory. The grants file is about 2 GB, and the model 7 GB.

    pip install -e '.[model]'
    python -m quittance.fetch data/grants.csv                      # about ten minutes
    python -m quittance.load data/grants.csv --db "$DATABASE_URL"
    python -m quittance.library data/notes                         # fetches the notes and prints MEKO_LIBRARY_ID
    curl -L -o gemma.gguf https://huggingface.co/google/gemma-4-12B-it-qat-q4_0-gguf/resolve/29d097773436b69ff9feafd636ab4cf873786537/gemma-4-12b-it-qat-q4_0.gguf
    echo "93567e57a8fe10b23569b9d9ec38cd005deedf71e29477c421a4b83f418a538b  gemma.gguf" | sha256sum -c

    export QUITTANCE_MODEL=gemma.gguf MEKO_DATAPACK_ID=... MEKO_LIBRARY_ID=...
    python -m quittance.run dec-27                                 # stop it at any point and run it again
    python -m quittance.report dec-27 results/2026-12-27.json
    python -m quittance.site results/2026-12-27.json site

A second look takes up what that run left open. It finds the open leads in Meko, with every reason sealed so far, so it needs the same
datapack and nothing else from the first run:

    python -m quittance.run dec-27-names --after dec-27 --notes data/notes
    python -m quittance.report dec-27-names results/2026-12-27.names.json

The same can be done with another shelf. It has a library of its own, and the run reads only the open leads that its sources could be about:

    export QUITTANCE_COUNTRY=canada-register
    python -m quittance.library data/register                      # prints another MEKO_LIBRARY_ID. Keep the run's MEKO_DATAPACK_ID
    python -m quittance.run dec-27-register --after dec-27 --notes data/register
    python -m quittance.report dec-27-register results/2026-12-27.register.json

Results named after the first run's file are shown beside it when the pages are built.

The United States audit is the same commands with `QUITTANCE_COUNTRY=us`, a database and a datapack of its own, and two other downloads:

    export QUITTANCE_COUNTRY=us
    python -m quittance.usaspending data/us/grants.csv             # reads 1.8 GB, keeps 340 MB
    python -m quittance.load data/us/grants.csv --db "$DATABASE_URL" --only "one agency"
    python -m quittance.library data/us/notices
    python -m quittance.run us-dec-29 --notes data/us/notices
    python -m quittance.report us-dec-29 results/us-2026-12-29.json
    python -m quittance.site results/us-2026-12-29.json site/us

Canada's run asked the model 519 questions, 146 minutes of thinking on four ordinary processor cores. To repeat it
without the model, set `QUITTANCE_ANSWERS=results/2026-12-27.answers.jsonl` instead of `QUITTANCE_MODEL`. A question that isn't
in that file is never guessed at, and a lead that needs one stays open. Run that way, it explained the same 34. The second look's answers are kept the same way, in `results/2026-12-27.later.answers.jsonl`.

To look into one decision:

    quittance explain results/2026-12-27.json d7ee13cc7e1a      # needs neither Meko nor Postgres
    quittance replay dec-27 d7ee13cc7e1a
    quittance recall dec-27 QUITTANCE --because "..."

## Tests

    pip install -e '.[test]'
    TEST_DATABASE_URL=postgresql://localhost/a_scratch_database pytest

The tests drop and recreate a schema named `grants` in that database. Their rows are made up.
