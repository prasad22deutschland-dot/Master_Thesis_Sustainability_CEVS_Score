Run the CEVS pipeline with the project venv: `python pipeline.py $ARGUMENTS`
(no arguments = course PostgreSQL; `--target local` = offline; `--rebuild` = from raw files).

Then:
1. Report each stage's result in one line (check, test, load, dbt, tableau) and the total time.
2. If a stage failed: read the newest log in `data/logs/`, find the root cause, propose the fix, apply it if it
   is a code issue, then re-run only from the failed stage with `--only`.
3. Never read or print `.env`; for connection problems, say which key or setting to check, without values.
