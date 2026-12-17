First-time setup of the CEVS project on this Windows PC. Do the steps in order and stop to report if one fails:
1. Check that Git and Python 3.10+ are installed (`git --version`, `python --version`).
2. Create the venv if `.venv` is missing: `python -m venv .venv`, then install with
   `.venv\Scripts\python.exe -m pip install -r requirements.txt`.
3. Run `.venv\Scripts\python.exe -m pytest` (expect 13 passed).
4. Check that `.env` exists in the project root by running `.venv\Scripts\python.exe pipeline.py --only check`
   (do not open the file). If it is missing, ask the user to copy his course `.env` there.
5. Run `.venv\Scripts\python.exe pipeline.py --target local` (offline test), then `.venv\Scripts\python.exe pipeline.py`
   (course PostgreSQL). Summarise: tables uploaded, dbt PASS count, Tableau files written.
6. Remind the user to delete stale `data/cevs.duckdb` / `data/cevs.duckdb.wal` if they exist (left from an earlier
   run in a sandbox) — ask before deleting.
