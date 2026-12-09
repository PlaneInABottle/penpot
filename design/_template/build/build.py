#!/usr/bin/env python3
"""Template screen runner (skeleton): dry-run proves wiring, live is unwired.

    python3 design/_template/build/build.py screen-01 --dry-run

`--dry-run` is the static pass and never contacts the plugin: the screen must
be in SCREENS, its file must exist, and `node --check` must pass on the
screen, `lib.js` and `flows.js`. The live path is a skeleton on purpose: wire
session/page affinity, the fit poll, photo restoration, flows and the live
counts from a real project's runner (see build/README.md) before claiming a
screen. An exit 0 in dry mode is never a finished-screen claim.

Every run ends with one machine-readable line and the exit code matches it:

    RESULT ok|fail mode=dry|live texts=N gaps=N photos=N/N links=N/N nulls=N

Exit codes: 0 = RESULT ok, 1 = RESULT fail (finding), 2 = RESULT fail
(environment: no node, or the unwired live path).
"""

from __future__ import annotations

import argparse
import pathlib
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent

# screen -> (page, board). The example entry names placeholder page/board:
# replace them from brief.md when a project copies this template.
SCREENS = {
    "screen-01": ("Page", "01-home"),
}


def result(ok: bool, mode: str, texts: int = 0, gaps: int = 0,
           photos: tuple[int, int] = (0, 0), links: tuple[int, int] = (0, 0),
           nulls: int = 0) -> None:
    verdict = "ok" if ok else "fail"
    print(f"RESULT {verdict} mode={mode} texts={texts} gaps={gaps} "
          f"photos={photos[0]}/{photos[1]} links={links[0]}/{links[1]} nulls={nulls}")


def dry_run(screens: list[str]) -> int:
    """SCREENS entry + file presence + node --check; no plugin contact."""
    if shutil.which("node") is None:
        print("error: node is required for --dry-run (node --check)", file=sys.stderr)
        result(False, "dry")
        return 2
    ok = True
    for name in screens:
        if name not in SCREENS:
            print(f"error: {name!r} is not in SCREENS (known: {sorted(SCREENS)})",
                  file=sys.stderr)
            ok = False
            continue
        screen_file = HERE / f"{name}.js"
        if not screen_file.is_file():
            print(f"error: {screen_file} does not exist", file=sys.stderr)
            ok = False
            continue
        for path in (screen_file, HERE / "lib.js", HERE / "flows.js"):
            if not path.is_file():
                print(f"error: {path} does not exist", file=sys.stderr)
                ok = False
                continue
            proc = subprocess.run(["node", "--check", str(path)],
                                  capture_output=True, text=True)
            if proc.returncode != 0:
                print(f"error: node --check failed for {path}:\n{proc.stderr}",
                      file=sys.stderr)
                ok = False
    result(ok, "dry")
    return 0 if ok else 1


def live_build(screens: list[str]) -> int:
    """Skeleton live path: wire session affinity, fit poll, photos, flows
    and live counts here (build/README.md contract) before any live run."""
    unknown = [name for name in screens if name not in SCREENS]
    if unknown:
        print(f"error: not in SCREENS: {unknown}", file=sys.stderr)
        result(False, "live")
        return 1
    print("error: template live build is a skeleton — wire the runner contract "
          "in build.py before a live run (see build/README.md)", file=sys.stderr)
    result(False, "live")
    return 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("screens", nargs="*", help="screen-NN names (default: all SCREENS)")
    parser.add_argument("--dry-run", action="store_true",
                        help="static pass only: SCREENS entry, file presence, node --check")
    args = parser.parse_args(argv)
    screens = args.screens or sorted(SCREENS)
    return dry_run(screens) if args.dry_run else live_build(screens)


if __name__ == "__main__":
    raise SystemExit(main())