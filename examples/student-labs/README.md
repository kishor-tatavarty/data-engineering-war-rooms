# Student labs for Chapters 3 5 6 and 7

From this directory, use Python 3.12 in a virtual environment.

```bash
python -m pip install -r requirements.txt
python ch03.py
python ch05.py
python dbt/ch07.py
```

| Chapters | Try this | Verified local output |
| --- | --- | --- |
| 3 | Apply a three-row D001 snapshot, add a one-row D002 supplement, and skip the completion update. Reconcile the stale ledger, then replay the MERGE. | Four RAW rows at timeout and after replay. D002 goes from SUBMITTED to LOADED. Using only the supplement as a replacement leaves one row. |
| 5 and 6 | Join to both rate sets, then pin APPROVED, REVISED or INCOMPLETE. | Four rows without a set filter. APPROVED gives two rows totaling 216 EUR. REVISED gives two rows totaling 218 EUR. INCOMPLETE holds the slice. |
| 7 | Run the dbt model, append a corrected return for a six-week-old sale, and replay the same sequence window. | OLD starts at 95 EUR, drops to 80 EUR and stays there on replay. RECENT remains 60 EUR. |

The fixtures are synthetic. The first two exercises use in-memory DuckDB. The third runs dbt with the DuckDB adapter in a temporary database. The Chapter 3 timeout and query IDs are simulated. In production, persist an attempt tag before submission and reconcile with warehouse query and committed target evidence. The insert-only MERGE here applies disjoint supplements. Corrections and full replacements require their own rules. The Chapter 7 exercise uses an append-only change log with a stable sale key for each return and one latest revision per key or event. Pass a fixed upper sequence boundary into a run and advance the production checkpoint after acceptance.

Snowflake COPY and Time Travel, Lambda, and SQS require their respective platforms for integration verification.
