"""Demo case 1: CRM of 200k rows, clean and dirty_realistic, then the reports.

    crm-200k/       clean data          crm-200k.dr/   dirty_realistic data
      report/  report-details/  insights/   (the same three in each)

Runs the Tabalyst of THIS checkout (its src/ folder), not an installed version.
Start it with the interpreter of a virtual environment:

    .\\.venv\\Scripts\\python.exe demo\\crm_200k.py
    .\\.venv\\Scripts\\python.exe demo\\crm_200k.py --rows 5000 --out-root D:\\GIT.test\\tabalyst\\demo-small

The insights step needs a checkout that has `tabalyst insights` (main); it is skipped otherwise.

Output goes outside the checkout (see AGENTS.md).
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def run(*args: str) -> None:
    """Run `python -m tabalyst ...` on this checkout's sources; stop on failure."""
    print(f">> tabalyst {' '.join(args)}", flush=True)
    env = {**os.environ, "PYTHONPATH": str(REPO / "src"), "PYTHONUTF8": "1"}
    result = subprocess.run([sys.executable, "-m", "tabalyst", *args], cwd=REPO, env=env, check=False)
    if result.returncode != 0:
        sys.exit(f"tabalyst failed (exit code {result.returncode})")


def has_insights() -> bool:
    """Tell whether this checkout's Tabalyst has the `insights` command."""
    env = {**os.environ, "PYTHONPATH": str(REPO / "src")}
    result = subprocess.run(
        [sys.executable, "-m", "tabalyst", "insights", "--help"],
        cwd=REPO, env=env, capture_output=True, check=False,
    )
    return result.returncode == 0


def reports(folder: Path, csv: Path) -> None:
    """Write the three report flavours of one CSV beside it."""
    run("report", str(csv), "-d", str(folder / "report"), "--force", "--no-progress")
    run(
        "report", str(csv), "-d", str(folder / "report-details"),
        "--details", "--yes", "--force", "--no-progress",
    )
    if not has_insights():
        print("!! This checkout has no `tabalyst insights` yet (merge main): step skipped.")
        return
    run("insights", str(csv), "-d", str(folder / "insights"), "--yes", "--force", "--no-progress")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rows", type=int, default=200_000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out-root", type=Path, default=Path(r"D:\GIT.test\tabalyst\demo"))
    opts = parser.parse_args()

    print(f"Python   : {sys.version.split()[0]} ({sys.executable})")
    print(f"Checkout : {REPO}")
    run("--version")

    clean = opts.out_root / "crm-200k"
    dirty = opts.out_root / "crm-200k.dr"
    opts.out_root.mkdir(parents=True, exist_ok=True)

    base = ["generate", "--example", "crm", "--rows", str(opts.rows), "--seed", str(opts.seed)]
    run(*base, "-d", str(clean), "--force")
    run(*base, "--anomaly-profile", "dirty_realistic", "-d", str(dirty), "--force")
    # The dirty run rewrites the clean CSV too: drop it so each folder holds its own data.
    (dirty / "crm-contacts.csv").unlink(missing_ok=True)

    reports(clean, clean / "crm-contacts.csv")
    reports(dirty, dirty / "crm-contacts.dirty_realistic.csv")
    print(f"Done. Output: {opts.out_root}")


if __name__ == "__main__":
    main()
