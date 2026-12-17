# Setup — running CEVS from VS Code with Claude

Everything runs through one command, `python pipeline.py`, and Claude in VS Code knows the project from
`CLAUDE.md`. You only do three manual things once: install Git, copy `.env`, create an empty GitHub repo.

## One-time manual steps
1. Install **Git for Windows** (https://git-scm.com). It includes Git Credential Manager for the GitHub login.
2. Copy your course **`.env`** into the project root (next to `README.md`). It is git-ignored and Claude is
   blocked from reading it (`.claude/settings.json`).
3. On github.com create an **empty** repository (no README/licence), e.g. `cevs-esg-valuation`.

## Then, in VS Code (File → Open Folder → `CEVS_Real_Data`), ask Claude:
| Slash command | What it does |
|---|---|
| `/setup-project` | creates `.venv`, installs requirements, runs tests, checks `.env`, runs the pipeline offline and on the course PostgreSQL |
| `/run-pipeline` | runs `python pipeline.py` (add `--target local`, `--rebuild`, `--only dbt tableau` …), reports each stage, fixes failures |
| `/publish-github <repo-url>` | git init (first time), checks no secrets/data are staged, runs tests, commits, pushes |
| `/status` | git status, last pipeline run, next step |

Or use **Terminal → Run Task → "CEVS: …"** (`.vscode/tasks.json`), or `Ctrl+Shift+B` for the full pipeline.

## Keep the repository in this folder
Initialise Git **here** rather than cloning into a new folder: the processed data (`data/raw_tables/`) and the raw
downloads (`raw/`) stay local and are not in GitHub (size, licences, and Warsaw sale records). A fresh clone
elsewhere would need `raw/` and `python pipeline.py --rebuild`.

## What the pipeline does
```
check → test → load → dbt → tableau            (add --rebuild: … → process → export → load …)
```
- **load** uploads 11 slim `raw_*` tables (~8 MB) to your schema on the course server
- **dbt** builds `stg_*` → `int_*` → `fct_unit_features` with dbt Core (36 models + data tests)
- **tableau** writes `data/tableau/cevs_unit_features.csv` and `cevs_units.geojson`

## Tableau Desktop
Connect live: PostgreSQL → course server → schema `s_prasadnatuskar` → `fct_unit_features`
(for maps add `data/tableau/cevs_units.geojson` as a spatial file and relate on `unit_id`).
For Tableau Public: switch the data source to **Extract** before publishing.

## dbt Cloud (optional)
The same dbt project also works in dbt Cloud: connect the GitHub repo, set **project subdirectory = `dbt`**,
development schema = your course schema.
