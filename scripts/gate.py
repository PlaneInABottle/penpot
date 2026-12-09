#!/usr/bin/env python3
"""One command for the finished-screen gate, with per-step timings.

    gate.py --pages Üyelik
    gate.py --pages Kurumsal,Kongre --boards 01,05,07
    gate.py --pages Üyelik --project design/ihkd
    gate.py stage design/ihkd/build/build.py design/ihkd/shots/19-giris.png

Per page it runs design_lint.py (+--json and --dump-nodes), then design_qa.py
(--lint-json), then the project's ux-gate spec once when that file exists. The
heavy steps — export_board.py and crop_board.py — run only for the boards named
in --boards; `01` resolves through design/<project>/build/build.py's SCREENS map,
so the page comes from the same table the build uses.

One summary table, one total, one exit code: 0 every step passed, 1 findings,
2 environment/transport (a step's own exit code 2 maps here). The lint's own
counts are echoed per page: `medium` there are reported but never gate, and
`acknowledged` ones carry a recorded design reason (craft-rules.json), so only
the unexplained medium count is worth reading. `design_qa` exits 0 for advisory
findings (hard-coded fills, unnamed shapes, no flow); the gate prints those lines
and its PASS line then says "not clean", so exit 0 never hides them. A successful
lint may still print `warning:` lines (an unconfigured rule); those are echoed too
and the PASS line says "coverage incomplete". Exit 2 also covers
an INVALID step: design_lint reports a page whose texts were never measured
(textBounds unavailable — the page is not open), and a gate that printed PASS
there would pass a page nobody looked at.

`--final` is the finished-screen claim: preflight first, then tokens drift,
contrast `--exit-manual`, rhythm and a crop attest per board; it needs
`--boards` and `--token-set`. Without `--boards` a plain PASS is labelled
partial, never a finished-screen claim. `preflight <project>` checks the
project documents offline. `stage PATH...` is the only supported way to commit design work: `design/*/` is
gitignored, so `git status` stays quiet until `git add -f` runs. It applies -f
only under design/ and verifies each path landed in the index.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = HERE
DEFAULT_PROJECT = ROOT / "design" / "ihkd"
# design_lint exits 2 on a page it never measured; that is not the environment
# and must never be summarized as PASS.
INVALID_MARKER = "page not active: textBounds unavailable"


sys.path.insert(0, str(HERE))
from export_board import WAIT_S as EXPORT_WAIT_S  # noqa: E402


def py(script: str) -> list[str]:
    return [sys.executable, str(SCRIPTS / script)]


def export_timeout(step_timeout: float) -> float:
    """The export owns a rescue window longer than the MCP task limit it recovers
    from; the gate's per-step timeout must not kill it first."""
    return max(step_timeout, EXPORT_WAIT_S + 60)


def load_screens(build_py: pathlib.Path) -> dict[str, tuple[str, str]]:
    """SCREENS from the project's build.py: screen-NN -> (page, board)."""
    if not build_py.is_file():
        return {}
    spec = importlib.util.spec_from_file_location("gate_build_screens", build_py)
    if spec is None or spec.loader is None:
        return {}
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except Exception:  # noqa: BLE001 - a broken build.py must not hide the gate's own steps
        return {}
    return dict(getattr(module, "SCREENS", {}))


def resolve_board(token: str, screens: dict[str, tuple[str, str]]) -> tuple[str, str] | None:
    """'01', 'screen-01' or a full board name -> (page, board)."""
    key = token if token.startswith("screen-") else f"screen-{token.zfill(2)}"
    if key in screens:
        return screens[key]
    for page, board in screens.values():
        if board == token:
            return page, board
    return None


def primary_action_for(project: pathlib.Path, page: str, board: str) -> str | None:
    """The screen's declared `primaryCta`, only when one screen matches page+board."""
    path = project / "ux-spec.json"
    if not path.is_file():
        return None
    try:
        spec = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(spec, dict):
        return None
    screens = spec.get("screens")
    if not isinstance(screens, list):
        return None
    matches = [s for s in screens
               if isinstance(s, dict) and s.get("board") == board
               and s.get("page") in (None, page)]
    if len(matches) != 1:
        return None
    cta = matches[0].get("primaryCta")
    return cta if isinstance(cta, str) and cta.strip() else None


def run_step(label: str, argv: list[str], timeout: float) -> dict:
    started = time.monotonic()
    try:
        proc = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
        code, output = proc.returncode, (proc.stdout or "") + (proc.stderr or "")
    except subprocess.TimeoutExpired:
        code, output = 2, f"timed out after {timeout:.0f}s"
    except OSError as exc:
        code, output = 2, f"{type(exc).__name__}: {exc}"
    seconds = time.monotonic() - started
    print(f"  {label:<34} exit {code}  {seconds:6.2f}s")
    return {"step": label, "code": code, "seconds": seconds, "output": output,
            "invalid": INVALID_MARKER in output}


def report(step: dict, keep: int = 12) -> None:
    """Print the tail of a failing step so the table stays readable."""
    lines = [ln for ln in step["output"].splitlines() if ln.strip()]
    for line in lines[-keep:]:
        print(f"      {line}")


def stage(paths: list[str]) -> int:
    if not paths:
        print("error: stage needs at least one path", file=sys.stderr)
        return 2
    try:
        top = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=ROOT,
                             capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"error: not a git checkout: {exc}", file=sys.stderr)
        return 2
    root = pathlib.Path(top).resolve()
    failures = 0
    for raw in paths:
        path = pathlib.Path(raw)
        if not path.is_absolute():
            path = pathlib.Path.cwd() / path
        path = path.resolve()  # /var -> /private/var on macOS, matching git's root
        try:
            rel = path.relative_to(root).as_posix()
        except ValueError:
            print(f"stage: {raw} is outside {root}", file=sys.stderr)
            failures += 1
            continue
        argv = ["git", "add", "-f", rel] if rel.startswith("design/") else ["git", "add", rel]
        added = subprocess.run(argv, cwd=root, capture_output=True, text=True)
        check = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=root,
                               capture_output=True, text=True)
        if added.returncode != 0 or check.returncode != 0:
            detail = (added.stderr or added.stdout or check.stderr).strip().splitlines()
            print(f"stage: FAILED {rel} — {detail[0] if detail else 'not in the index'}", file=sys.stderr)
            failures += 1
        else:
            print(f"stage: {rel} ({'git add -f' if rel.startswith('design/') else 'git add'})")
    return 1 if failures else 0


def _heading_sections(text: str) -> set[int]:
    return {int(m) for m in re.findall(r"^#{1,6}\s+(\d+)[.)]", text, re.M)}


def _section_text(text: str, number: int) -> str:
    match = re.search(rf"^#{{1,6}}\s+{number}\b[^\n]*$", text, re.M)
    if not match:
        return ""
    rest = text[match.end():]
    nxt = re.search(r"^#{1,6}\s+\d+\b", rest, re.M)
    return rest[:nxt.start()] if nxt else rest


def preflight_problems(project: pathlib.Path) -> list[str]:
    """Offline document checks for a project: every missing piece is one line.

    The template directory itself is exempt (its placeholders are the point).
    """
    project = pathlib.Path(project)
    try:
        if project.resolve() == (ROOT / "design" / "_template").resolve():
            return []
    except OSError:
        pass
    problems: list[str] = []

    def read(name: str) -> str:
        path = project / name
        if not path.is_file():
            problems.append(f"preflight: {name} missing")
            return ""
        return path.read_text(encoding="utf-8", errors="replace")

    brief = read("brief.md")
    if brief:
        def tr(text: str) -> str:
            return text.replace("İ", "i").replace("I", "ı").lower()

        sections = _heading_sections(brief)
        for number in range(1, 8):
            if number not in sections:
                problems.append(f"preflight: brief.md §{number} heading missing")
        # Deliberately loose (sanity check, not proof): a deep gap heading or a
        # negated mention ("inceleme yapılmadı") still counts as presence here;
        # the scored review and the gate own that judgement, preflight only
        # catches a document that never mentions the section at all.
        headings = [tr(h) for h in re.findall(r"^#{1,6}\s+(.*)$", brief, re.M)]
        gap_heading = any(any(word in h for word in ("gap", "eksik", "açık konu", "bilinmeyen"))
                          for h in headings)
        if 8 not in sections and not gap_heading:
            problems.append("preflight: brief.md §8 heading missing")
        section2 = tr(_section_text(brief, 2))
        for label, words in (("surface", ("surface", "yüzey")),
                             ("density", ("density", "yoğunluk"))):
            if not any(word in section2 for word in words):
                problems.append(f"preflight: brief.md §2 missing {label} axis")
        # `nav` only as a word: "karnaval" must not pass the navigation axis.
        if not (any(word in section2 for word in ("navigation", "navigasyon", "wayfinding"))
                or re.search(r"(?<![a-zçğıöşü])nav(?![a-zçğıöşü])", section2)):
            problems.append("preflight: brief.md §2 missing navigation axis")
        section7 = tr(_section_text(brief, 7))
        if "hero" not in section7:
            problems.append("preflight: brief.md §7 missing hero")
        if not any(word in section7 for word in ("review", "inceleme")):
            problems.append("preflight: brief.md §7 missing review")
    principles = read("principles.md")
    if principles:
        for number in range(1, 5):
            if number not in _heading_sections(principles):
                problems.append(f"preflight: principles.md §{number} heading missing")
    ux_text = read("ux-spec.json")
    if ux_text:
        try:
            spec = json.loads(ux_text)
        except json.JSONDecodeError as exc:
            problems.append(f"preflight: ux-spec.json cannot be parsed ({exc})")
        else:
            screens = spec.get("screens") if isinstance(spec, dict) else None
            if not isinstance(screens, list) or not screens:
                problems.append("preflight: ux-spec.json screens is empty or missing")
    # <page>/<token-set> count as residue only in ux-spec.json: prose briefs
    # legitimately template commands with them (backticked `--page <page>`).
    for name, text, tokens in (("brief.md", brief, ("<project>", "<board>")),
                               ("principles.md", principles, ("<project>", "<board>")),
                               ("ux-spec.json", ux_text,
                                ("<project>", "<board>", "<page>", "<token-set>"))):
        for token in tokens:
            if token in text:
                problems.append(f"preflight: {name} still contains {token} placeholder")
    return problems


def preflight(project: pathlib.Path) -> int:
    problems = preflight_problems(project)
    for problem in problems:
        print(problem)
    if problems:
        return 2
    print(f"preflight: ok {project}")
    return 0


def gate(pages: list[str], boards: list[str], project: pathlib.Path, timeout: float,
         *, final: bool = False, token_set: str | None = None,
         max_medium: int = 0, keep_nodes: pathlib.Path | None = None) -> int:
    if final:
        problems = preflight_problems(project)
        for problem in problems:
            print(problem)
        if problems:
            return 2
        if not token_set:
            print("error: --final requires --token-set", file=sys.stderr)
            return 2
        if not boards:
            print("error: --final requires --boards (a partial run is not a finished-screen claim)",
                  file=sys.stderr)
            return 2
        if not (project / "tokens.json").is_file():
            print(f"error: --final requires {project / 'tokens.json'}", file=sys.stderr)
            return 2
    screens = load_screens(project / "build" / "build.py")
    if boards and not screens:
        print(f"error: no SCREENS in {project / 'build' / 'build.py'}", file=sys.stderr)
        return 2
    targets: list[tuple[str, str]] = []
    for token in boards:
        found = resolve_board(token, screens)
        if found is None:
            print(f"error: board {token!r} is not in {project.name}'s SCREENS", file=sys.stderr)
            return 2
        targets.append(found)

    steps: list[dict] = []
    medium_exceed: list[str] = []
    final_env: list[str] = []
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="gate-") as tmp:
        tmpdir = pathlib.Path(tmp)
        if final:
            steps.append(run_step(
                "tokens_sync --check",
                py("tokens_sync.py") + ["--file", str(project / "tokens.json"),
                                        "--set", str(token_set), "--check"],
                timeout))
        for page in pages:
            lint_json = tmpdir / f"lint-{page}.json"
            nodes_json = tmpdir / f"nodes-{page}.json"
            lint_argv = py("design_lint.py") + ["--page", page, "--json", str(lint_json),
                                                "--dump-nodes", str(nodes_json)]
            rules = project / "craft-rules.json"
            if rules.is_file():
                lint_argv += ["--rules", str(rules)]
            lint_step = run_step(f"design_lint {page}", lint_argv, timeout)
            steps.append(lint_step)
            if final and lint_step["code"] == 0:
                try:
                    doc = json.loads(lint_json.read_text())
                    summary = doc.get("summary") if isinstance(doc, dict) else None
                    if not isinstance(summary, dict) or "medium" not in summary:
                        raise ValueError("no summary.medium")
                    if isinstance(summary["medium"], bool):
                        raise ValueError("summary.medium is not a count")
                    medium = int(summary["medium"])
                except (OSError, json.JSONDecodeError, TypeError, ValueError, AttributeError):
                    final_env.append(f"{page}: lint JSON unreadable, medium count unproven")
                else:
                    if medium > max_medium:
                        medium_exceed.append(
                            f"{page}: lint medium {medium} > max-medium {max_medium}")
            steps.append(run_step(f"design_qa {page}",
                                  py("design_qa.py") + ["--page", page, "--lint-json", str(lint_json)],
                                  timeout))
            if nodes_json.is_file():
                copy_argv = py("copy_lint.py") + ["--from-nodes", str(nodes_json),
                                                  "--project", str(project)]
            else:
                copy_argv = py("copy_lint.py") + ["--page", page, "--project", str(project)]
            steps.append(run_step(f"copy_lint {page}", copy_argv, timeout))
            if final:
                steps.append(run_step(f"rhythm {page}",
                                      py("rhythm.py") + [str(nodes_json)], timeout))
                steps.append(run_step(
                    f"contrast_audit {page}",
                    py("contrast_audit.py") + ["--page", page, "--exit-manual"], timeout))

        spec = project / "ux-spec.json"
        if spec.is_file():
            ux_argv = py("ux_gate.py") + ["--spec", str(spec)]
            for page in pages:
                nodes = tmpdir / f"nodes-{page}.json"
                if nodes.is_file():
                    ux_argv += ["--from-nodes", f"{page}={nodes}"]
            steps.append(run_step("ux_gate", ux_argv, timeout))

        shots = project / "shots"
        for page, board in targets:
            export_step = run_step(f"export_board {board}",
                                   py("export_board.py") + ["--board", board, "--page", page, "--out", str(shots)],
                                   export_timeout(timeout))
            steps.append(export_step)
            rendered = shots / f"{board}.png"
            if export_step["code"] != 0 or not rendered.is_file():
                # Crop from the file it just produced; a second live export would
                # repeat the same 120 s bridge timeout for a render that already
                # exists — and without a render there is nothing to crop. An
                # export that claims success but leaves no render is an
                # environment failure of its own: record it as a step so no
                # PASS (final or default) can skip over the missing board.
                if export_step["code"] == 0:
                    steps.append({"step": f"crop_board {board}", "code": 2, "seconds": 0.0,
                                  "output": f"export_board exited 0 but produced no render "
                                            f"at {rendered} — nothing to crop or attest",
                                  "invalid": False})
                print(f"  crop_board {board:<24} skipped (export exit {export_step['code']})")
                continue
            nodes = tmpdir / f"nodes-{page}.json"
            crop_argv = py("crop_board.py") + ["--png", str(rendered), "--board", board,
                                               "--out", str(shots / board)]
            if nodes.is_file():
                crop_argv += ["--regions", str(nodes)]
                declared = primary_action_for(project, page, board)
                if declared:
                    crop_argv += ["--primary-action", declared]
            crop_step = run_step(f"crop_board {board}", crop_argv, timeout)
            steps.append(crop_step)
            if final:
                steps.append(run_step(
                    f"crop_attest {board}",
                    py("crop_board.py") + ["--attest", str(shots / board / "manifest.json")],
                    timeout))

        if keep_nodes is not None:
            keep_nodes.mkdir(parents=True, exist_ok=True)
            for page in pages:
                src = tmpdir / f"nodes-{page}.json"
                if src.is_file():
                    dst = keep_nodes / f"nodes-{page}.json"
                    shutil.copyfile(src, dst)
                    print(f"  keep-nodes {page}: {dst}")

    total = time.monotonic() - started
    print()
    print(f"{'step':<36}{'exit':>5}{'seconds':>10}")
    for step in steps:
        print(f"{step['step']:<36}{step['code']:>5}{step['seconds']:>10.2f}"
              + ("  INVALID" if step.get("invalid") else ""))
    print(f"{'total':<36}{'':>5}{total:>10.2f}")
    warnings: list[str] = []
    for step in steps:
        if not step["step"].startswith("design_lint") or step["code"] != 0:
            continue
        for line in step["output"].splitlines():
            if line.startswith("page: "):
                print(f"  {line}")
            elif line.startswith("warning: "):
                warnings.append(f"{step['step']}: {line.strip()}")
                print(f"  {step['step']}: {line.strip()}")

    # design_qa exits 0 for advisory findings (hard-coded fills, unnamed shapes,
    # no flow). A gate that only reads exit codes would hide them and print PASS
    # over an unclean QA report, so surface those lines explicitly.
    advisory: list[str] = []
    advisory_count = 0
    for step in steps:
        if not step["step"].startswith("design_qa") or step["code"] != 0:
            continue
        for line in step["output"].splitlines():
            text = line.strip()
            if text.startswith("- "):
                advisory.append(f"{step['step']}: {text}")
                advisory_count += 1
            elif text.startswith("verdict: findings"):
                advisory.append(f"{step['step']}: {text}")
    if advisory:
        print()
        print(f"{advisory_count} non-fatal QA finding(s) — not a clean pass:")
        for line in advisory:
            print(f"  {line}")

    def _is_failure(step: dict) -> bool:
        if final and step["step"].startswith("rhythm") and step["code"] == 1:
            return False  # rhythm advisories are exit 0 by design; only 2 fails
        return step["code"] != 0

    failing = [s for s in steps if _is_failure(s)]
    for step in failing:
        print()
        print(f"--- {step['step']} (exit {step['code']})")
        report(step)

    invalid = [s for s in steps if s.get("invalid")]
    if invalid or final_env:
        for problem in final_env:
            print(f"gate: {problem}")
        print(f"gate: FAIL (invalid) — {len(invalid)} step(s) read a page that was not "
              f"measured: open it and rerun — {total:.1f}s" if invalid else
              f"gate: ENVIRONMENT — final-mode evidence missing — {total:.1f}s")
        return 2
    if any(s["code"] == 2 for s in steps):
        print(f"gate: ENVIRONMENT ({sum(1 for s in steps if s['code'] == 2)} step(s)) — {total:.1f}s")
        return 2
    if failing:
        print(f"gate: FINDINGS ({len(failing)} step(s)) — {total:.1f}s")
        return 1
    if final and (advisory_count or warnings or medium_exceed):
        for line in medium_exceed:
            print(f"  {line}")
        parts = []
        if advisory_count:
            parts.append(f"{advisory_count} non-fatal QA finding(s)")
        if warnings:
            parts.append(f"{len(warnings)} rule-coverage warning(s)")
        if medium_exceed:
            parts.append(f"{len(medium_exceed)} page(s) over --max-medium")
        print(f"gate: FINDINGS ({'; '.join(parts)}) — {total:.1f}s")
        return 1
    partial = "" if boards or final else "partial — no boards checked; not a finished-screen claim; "
    if advisory or warnings:
        parts = []
        if advisory_count:
            parts.append(f"{advisory_count} non-fatal QA finding(s)")
        if warnings:
            parts.append(f"{len(warnings)} rule-coverage warning(s)")
        detail = "; ".join(parts)
        tail = []
        if advisory_count:
            tail.append("not clean")
        if warnings:
            tail.append("coverage incomplete")
        print(f"gate: PASS ({detail} — {', '.join(tail)}; {partial}see above) — {total:.1f}s")
        return 0
    if partial:
        print(f"gate: PASS (partial — no boards checked; not a finished-screen claim) — {total:.1f}s")
        return 0
    print(f"gate: PASS — {total:.1f}s")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command")
    stage_ap = sub.add_parser("stage", help="git add -f design paths, verify they landed")
    stage_ap.add_argument("paths", nargs="+")
    preflight_ap = sub.add_parser("preflight", help="check a project's brief/principles/ux-spec offline")
    preflight_ap.add_argument("project_dir", type=pathlib.Path)
    ap.add_argument("--pages", default="", help="comma-separated page names")
    ap.add_argument("--boards", default="", help="comma-separated board numbers or names (heavy steps)")
    ap.add_argument("--project", type=pathlib.Path, default=DEFAULT_PROJECT)
    ap.add_argument("--step-timeout", type=float, default=300.0)
    ap.add_argument("--final", action="store_true",
                    help="finished-screen claim: preflight, tokens --check, --exit-manual contrast, rhythm, crop attest; needs --boards and --token-set")
    ap.add_argument("--token-set", default=None, help="token set for tokens_sync --check (required with --final)")
    ap.add_argument("--max-medium", type=int, default=0,
                    help="--final only: fail when a page's lint summary.medium exceeds this (default 0)")
    ap.add_argument("--keep-nodes", type=pathlib.Path,
                    help="copy each page's dumped nodes here instead of discarding them")
    args = ap.parse_args(argv)

    if args.command == "stage":
        return stage(args.paths)
    if args.command == "preflight":
        return preflight(args.project_dir)
    if args.max_medium < 0:
        ap.error("--max-medium must be >= 0")
    pages = [p.strip() for p in args.pages.split(",") if p.strip()]
    boards = [b.strip() for b in args.boards.split(",") if b.strip()]
    if not pages:
        ap.error("--pages is required (or use the stage/preflight subcommand)")
    return gate(pages, boards, args.project, args.step_timeout,
                final=args.final, token_set=args.token_set,
                max_medium=args.max_medium, keep_nodes=args.keep_nodes)


if __name__ == "__main__":
    raise SystemExit(main())
