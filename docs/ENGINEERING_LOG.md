# Engineering log

A dated record of the design decisions, edge cases and tests in this project. One entry per task that changed code. Written for the owner, who is learning software engineering through this project. See `CLAUDE.md` section 3 for the format.

## Concepts introduced

Each concept is explained in full once, in the entry named. Later entries refer back to it.

| Concept | First explained |
|---|---|
| Separation of query layer from presentation layer | 2026-12-03 |
| Baseline before change | 2026-12-03 |
| Keeping data out of version control | 2026-12-03 |

## Entries

### 2026-12-03. Resume the project, connect it to GitHub, add teaching scaffolding

**Structure.** The code already has three layers. `oilview/ingest.py` loads raw files into DuckDB. `oilview/queries.py` holds every SQL query. `oilview/app.py` draws the screen and calls `queries.py`. This is called separation of the query layer from the presentation layer. The reason is that a query can then be tested without a screen, and the screen can change without touching SQL. `tests/test_app.py` drives the app headless through 12 settings and reports any exception.

**Baseline before change.** Before any file was changed, the tests were run once. All 12 cases passed in about 45 seconds. A baseline is a measurement taken before a change. Without it, a later failure cannot be attributed to the change.

**Keeping data out of version control.** The data folder holds 1.3 GB. GitHub refuses single files over 100 MB, and a git history that holds large binary files becomes slow to clone forever. So `.gitignore` excludes the raw downloads, the extracted text and the DuckDB file. The code to rebuild them stays in the repository. The rule is: commit the recipe, not the meal.

**Edge cases handled.** None in code this session.

**Edge cases left open.**
- `data/verification/*.py` hold absolute paths to the old folder `_oilview`. The scripts will not run from this folder. Left as they are because the report is a historical record and the scripts were not part of this task.
- The current-year BSEE file has no year in its name. `ingest.py` derives the year from the production date, not from the filename. The verification report confirms this. A test for it does not yet exist.

**Look at.** `oilview/queries.py`, the `Filters` class and its `where()` method, from about line 52. One method builds the WHERE clause that every other query shares.
