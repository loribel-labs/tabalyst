# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Render every page of the showcase demos from their stored profiles, to compare the
pages of two states of the code byte for byte (control 1 of docs/dev/report/i18n.md).

    python scripts/render_demo_pages.py D:/GIT.test/tabalyst/artifacts/i18n/before
    python scripts/render_demo_pages.py D:/GIT.test/tabalyst/artifacts/i18n/after \
        --against D:/GIT.test/tabalyst/artifacts/i18n/before

``--ignore-scripts`` leaves the content of the ``<script>`` elements out of the comparison, for
a change of ``report.js`` itself: the page around it must still be byte identical.

The output directory must be outside the checkout. No source is read and the demos are
not touched.
"""

import argparse
import re
import sys
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tabalyst import service
from tabalyst.reporting import load_profile

SHOWCASE = ROOT / "examples" / "showcase"


def render(target: Path) -> int:
    """Write the pages of every demo under ``target``; returns the number of demos."""
    profiles = sorted(
        path
        for name in ("report.json", "insights.json")
        for path in SHOWCASE.glob(f"*/{name}")
        # A folder without a manifest is a local leftover, maybe of an older format.
        if (path.parent / "demo.json").is_file()
    )
    for path in profiles:
        layout: service.PageLayout = (
            "insights" if path.name == "insights.json" else "report"
        )
        directory = target / path.parent.name
        profile = load_profile(path)
        service._write_report(
            profile,
            path,
            path,
            directory / f"{layout}.html",
            directory / f"{layout}.json",
            directory / "executions.json",
            force=True,
            details=layout == "report",
            started=perf_counter(),
            on_progress=None,
            layout=layout,
        )
        print(f"{path.parent.name}: rendered")
    return len(profiles)


SCRIPT = re.compile(rb"(<script[^>]*>).*?(</script>)", re.DOTALL)


def pages(directory: Path, *, ignore_scripts: bool = False) -> dict[str, bytes]:
    """The pages and profiles under ``directory`` by relative path. The execution
    histories hold dates and durations, so they are left out."""
    return {
        path.relative_to(directory).as_posix(): (
            SCRIPT.sub(rb"\1\2", path.read_bytes())
            if ignore_scripts and path.suffix == ".html"
            else path.read_bytes()
        )
        for path in sorted(directory.rglob("*"))
        if path.is_file() and path.name != "executions.json"
    }


def differences(before: dict[str, bytes], after: dict[str, bytes]) -> list[str]:
    """One line per file that is missing, new or not identical."""
    lines = [f"missing: {name}" for name in before.keys() - after.keys()]
    lines += [f"new: {name}" for name in after.keys() - before.keys()]
    for name in before.keys() & after.keys():
        old, new = before[name], after[name]
        if old != new:
            at = next(
                (i for i, (a, b) in enumerate(zip(old, new, strict=False)) if a != b),
                min(len(old), len(new)),
            )
            start = max(0, at - 60)
            lines.append(
                f"changed: {name} at byte {at}\n"
                f"  before: {old[start : at + 60]!r}\n"
                f"  after:  {new[start : at + 60]!r}"
            )
    return sorted(lines)


def main() -> int:
    """Render, then compare when asked; exit code 1 on any difference."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("target", type=Path)
    parser.add_argument("--against", type=Path, help="pages of an earlier run")
    parser.add_argument(
        "--ignore-scripts", action="store_true", help="leave the <script> contents out"
    )
    options = parser.parse_args()
    if options.target.resolve().is_relative_to(ROOT):
        parser.error("the output directory must be outside the checkout")
    count = render(options.target)
    if options.against is None:
        print(f"{count} demos, {len(pages(options.target))} files")
        return 0
    before = pages(options.against, ignore_scripts=options.ignore_scripts)
    after = pages(options.target, ignore_scripts=options.ignore_scripts)
    found = differences(before, after)
    print("\n".join(found[:20]) if found else f"{len(after)} files identical")
    return 1 if found or not before else 0


if __name__ == "__main__":
    raise SystemExit(main())
