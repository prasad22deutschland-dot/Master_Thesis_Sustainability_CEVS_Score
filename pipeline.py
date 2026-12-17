"""CEVS pipeline - one entry point for the whole project.

    python pipeline.py                     # check -> test -> load -> dbt -> tableau   (course PostgreSQL)
    python pipeline.py --target local      # same, fully offline on a local DuckDB file
    python pipeline.py --rebuild           # also re-run the heavy processing from raw/ downloads first
    python pipeline.py --only dbt tableau  # run selected stages only
    python pipeline.py --list              # show the stages

Stages (in order):
  check    environment, .env keys (postgres target), input files
  test     pytest unit tests
  process  (only with --rebuild) ingest + spatial processing from raw/ into the processing DuckDB
  export   (only with --rebuild) slim Parquet tables -> data/raw_tables/
  load     postgres: upload raw_* tables to POSTGRES_SCHEMA | local: load them into CEVS_LOCAL_DB
  dbt      dbt build (models + data tests)
  tableau  CSV + GeoJSON for Tableau -> data/tableau/

Stops at the first failing stage. Credentials are read from .env and never printed.
"""
from pathlib import Path
import argparse, os, shutil, subprocess, sys, time
from datetime import datetime

ROOT = Path(__file__).resolve().parent
PY = sys.executable
LOG_DIR = ROOT / "data" / "logs"
ENV_KEYS = ["POSTGRES_USER", "POSTGRES_PASS", "POSTGRES_HOST", "POSTGRES_PORT", "POSTGRES_DB", "POSTGRES_SCHEMA"]
CITIES = ["Amsterdam", "Essen", "Madrid", "Warsaw"]
PROCESS_STEPS = [
    ["python/ingest_essen.py"], ["python/parse_ep_online.py"], ["python/ingest_amsterdam.py"],
    ["python/ingest_madrid.py"], ["python/ingest_warsaw.py"], ["python/build_units.py"],
    *[["python/extract_osm.py", c] for c in CITIES],
    ["python/compute_location.py"], ["python/compute_flood.py"],
    ["python/ingest_air.py"], ["python/compute_air.py"],
]
STAGES = ["check", "test", "process", "export", "load", "dbt", "tableau"]


class StageError(Exception):
    pass


def log(msg, fh=None):
    line = f"[{datetime.now():%H:%M:%S}] {msg}"
    print(line, flush=True)
    if fh:
        fh.write(line + "\n"); fh.flush()


def run(cmd, fh, cwd=ROOT, env=None):
    log("$ " + " ".join(str(c) for c in cmd), fh)
    p = subprocess.run(cmd, cwd=cwd, env=env, text=True, capture_output=True)
    for stream in (p.stdout, p.stderr):
        if stream.strip():
            print(stream.rstrip()); fh.write(stream)
    if p.returncode != 0:
        raise StageError(f"command failed (exit {p.returncode}): {' '.join(str(c) for c in cmd)}")


def dbt_cmd():
    exe = shutil.which("dbt", path=str(Path(PY).parent)) or shutil.which("dbt")
    return [exe] if exe else [PY, "-m", "dbt.cli.main"]


def read_env():
    from dotenv import dotenv_values
    return dotenv_values(ROOT / ".env")


def stage_check(a, fh):
    if sys.version_info < (3, 10):
        raise StageError("Python 3.10+ needed")
    for mod in ["pandas", "geopandas", "duckdb", "dotenv", "sqlalchemy", "pytest"]:
        try:
            __import__(mod)
        except ImportError:
            raise StageError(f"package '{mod}' missing - run: pip install -r requirements.txt")
    if a.target == "postgres":
        if not (ROOT / ".env").exists():
            raise StageError(".env not found in project root (template: .env.example)")
        missing = [k for k in ENV_KEYS if not read_env().get(k)]
        if missing:
            raise StageError(f".env is missing: {', '.join(missing)}")
        log(".env: all PostgreSQL keys present (values not shown)", fh)
    if a.rebuild:
        if not (ROOT / "raw").exists():
            raise StageError("--rebuild needs the raw/ download folder")
    elif not list((ROOT / "data" / "raw_tables").glob("*.parquet")):
        raise StageError("data/raw_tables/ is empty - run with --rebuild once")
    log(f"python {sys.version.split()[0]} | target={a.target} | rebuild={a.rebuild}", fh)


def stage_test(a, fh):
    run([PY, "-m", "pytest", "-q"], fh)


def stage_process(a, fh):
    for step in PROCESS_STEPS:
        run([PY, *step], fh)


def stage_export(a, fh):
    run([PY, "python/export_raw_tables.py"], fh)


def stage_load(a, fh):
    run([PY, "python/publish_to_postgres.py" if a.target == "postgres" else "python/load_local_duckdb.py"], fh)


def stage_dbt(a, fh):
    env = os.environ.copy()
    if a.target == "postgres":
        env.update({k: v for k, v in read_env().items() if k in ENV_KEYS})
    run([*dbt_cmd(), "build", "--profiles-dir", ".", "--target", a.target], fh, cwd=ROOT / "dbt", env=env)


def stage_tableau(a, fh):
    run([PY, "python/export_for_tableau.py", "--target", a.target], fh)


def main():
    ap = argparse.ArgumentParser(description="CEVS pipeline")
    ap.add_argument("--target", choices=["postgres", "local"], default="postgres")
    ap.add_argument("--rebuild", action="store_true", help="re-run heavy processing from raw/ first")
    ap.add_argument("--only", nargs="+", choices=STAGES, help="run only these stages")
    ap.add_argument("--skip", nargs="+", choices=STAGES, default=[], help="skip these stages")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    if a.list:
        print(__doc__); return
    stages = a.only or [s for s in STAGES if s not in ("process", "export") or a.rebuild]
    stages = [s for s in stages if s not in a.skip]
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    logfile = LOG_DIR / f"pipeline_{datetime.now():%Y%m%d_%H%M%S}.log"
    t_all = time.time()
    with open(logfile, "w", encoding="utf-8") as fh:
        log(f"CEVS pipeline | stages: {' -> '.join(stages)} | log: {logfile.relative_to(ROOT)}", fh)
        for s in stages:
            t0 = time.time()
            log(f"=== {s.upper()} ===", fh)
            try:
                globals()[f"stage_{s}"](a, fh)
            except StageError as e:
                log(f"FAILED at stage '{s}': {e}", fh)
                sys.exit(1)
            log(f"--- {s} ok ({time.time()-t0:.0f}s)", fh)
        log(f"PIPELINE OK in {time.time()-t_all:.0f}s", fh)


if __name__ == "__main__":
    main()
