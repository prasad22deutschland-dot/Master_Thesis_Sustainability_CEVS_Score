Publish the project to GitHub. Repository URL: $ARGUMENTS — if empty, use the URL in the "Repository" section of CLAUDE.md
(https://github.com/prasad22deutschland-dot/Master_Thesis_Sustainability_CEVS_Score.git).
1. If this folder is not a git repo: `git init` and `git branch -M main`.
2. Run `git status --porcelain` and make sure NONE of these would be committed: `raw/`, `data/`, `.env`,
   `.venv/`, `*.duckdb`, `dbt/target/`, `dbt/logs/`. If any appear, fix `.gitignore` first.
3. Run `python -m pytest`; do not publish if tests fail.
4. Stage and commit with a clear message describing what changed.
5. If no remote `origin` exists: `git remote add origin <url>`.
6. `git push -u origin main`. If Git asks for login, tell the user to complete the browser sign-in
   (Git Credential Manager); never ask for or handle tokens/passwords yourself.
