"""Download data in dependency order and verify local output."""
import argparse
import csv
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
from urllib.parse import quote, quote_plus

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
PLAN = json.loads((ROOT / "source.json").read_text(encoding="utf-8"))


def redact(line, values):
    for value in sorted(filter(None, values), key=len, reverse=True):
        for form in (value, quote(value, safe=""), quote_plus(value)):
            line = line.replace(form, "[redacted]")
    return re.sub(r"(?i)([?&](?:key|api_?key|token|password|userid|access_token)=)[^&\s'\"<>]+",
                  r"\1[redacted]", line)


def has_data(path):
    if not path.is_file() or path.stat().st_size == 0:
        return False
    if path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8-sig", errors="replace", newline="") as stream:
            rows = csv.reader(stream)
            header = next(rows, [])
            return bool(header) and any(any(cell.strip() for cell in row) for row in rows)
    if path.suffix.lower() == ".parquet":
        from pyarrow.parquet import ParquetFile
        return ParquetFile(path).metadata.num_rows > 0
    return True


def outputs(step):
    return {p: p.stat().st_mtime_ns for base, patterns in step["outputs"].items()
            for pattern in patterns for p in (ROOT / base).glob(pattern) if p.is_file()}


def execute(step):
    before = outputs(step)
    child_env = os.environ.copy()
    child_env.update(step.get("env", {}))
    for key in PLAN["credentials"]:
        if key not in step["credentials"]:
            child_env.pop(key, None)
    secrets = [child_env.get(key) for key in step["credentials"]]
    print(f"Running {step['name']}", flush=True)
    with subprocess.Popen([sys.executable, "-u", "run.py", "--step", step["name"]],
                          cwd=ROOT, env=child_env, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, errors="replace") as proc:
        for line in proc.stdout:
            print(redact(line, secrets), end="", flush=True)
        if proc.wait():
            raise SystemExit(f"{step['name']} failed. Check data access and dependencies.")
    found = [p for p in outputs(step) if has_data(p)]
    if not found:
        raise SystemExit(f"No populated output for {step['name']}. Check source availability.")
    for pattern in step["required"]:
        if not any(p.relative_to(ROOT / "datasets").match(pattern) for p in found):
            raise SystemExit(f"Missing or empty required dataset {pattern}")
    changed = sum(before.get(p) != p.stat().st_mtime_ns for p in found)
    print(f"{len(found)} populated files, {changed} written this run.")
    if not changed:
        print("Using existing files. No fresh write was detected.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="List inputs and outputs offline")
    parser.add_argument("--step", choices=[s["name"] for s in PLAN["steps"]], help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.check:
        print(json.dumps(PLAN, indent=2))
        return
    os.chdir(ROOT)
    for name in ("datasets", "assets", "cache", "temp"):
        (ROOT / name).mkdir(exist_ok=True)
    os.environ.update(DATASETS_DIR=str(ROOT / "datasets"), ASSETS_DIR=str(ROOT / "assets"))
    if args.step:
        step = next(s for s in PLAN["steps"] if s["name"] == args.step)
        sys.path.insert(1, str(ROOT / "extractors"))
        script = ROOT / "extractors" / (step["name"] + ".py")
        sys.argv = [str(script), *step["args"]]
        runpy.run_path(str(script), run_name="__main__")
    else:
        load_dotenv(ROOT / ".env", override=False)
        for step in PLAN["steps"]:
            execute(step)


if __name__ == "__main__":
    main()
