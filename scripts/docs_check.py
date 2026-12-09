#!/usr/bin/env python3
"""Docs check: the instruction tree stays short, linked and project-neutral.

    docs_check.py [--root .] [--json] [--screens design/<project>]

Four checks over `AGENTS.md`, `README.md`, `.agents/skills/**/*.md` and the
`design/_template/**/*.md` recipe:

1. **Line ceiling** — every manifest file stays within its hard limit. A skill that
   grows past it is either duplicating another skill or telling a story.
2. **Relative links** — a `[text](path)` link must resolve on disk. Anchors,
   `http(s)` and `mailto` targets are skipped.
3. **Banned tokens** — incident vocabulary (project names, screen numbers, pinned
   dates, "Incident") has no place in a reusable rule. Version numbers are fine.
4. **Repeated prose** — a normalized sentence of 10 words or more appears once.
   Bullets and table cells are inspected; markers and table pipes are stripped
   first, and fenced code and table separator rows are skipped.

The repeat check is exact normalized-sentence equality, not a semantic proof:
two differently worded rules can still own the same concern. The limit is
deliberate — a fuzzy detector would flag distinct rules that share vocabulary.
Collapse an ownership duplicate in the prose instead of teaching this script an
algorithm.

`--screens PROJECT` is opt-in (the default run is unchanged): a relative
PROJECT is resolved under `--root` when it exists there, else under the cwd;
pass an absolute path to be unambiguous. The resolved path is printed.

Exit codes: 0 clean, 1 finding(s), 2 environment (root or a manifest file missing).
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import re
import sys
import urllib.parse

# path -> maximum lines. Raise a limit deliberately, never to silence a finding.
MANIFEST = {
    "AGENTS.md": 120,
    "README.md": 50,
    ".agents/skills/design-verification/SKILL.md": 140,
    ".agents/skills/penpot-design-system/SKILL.md": 150,
    ".agents/skills/penpot-design-system/references/craft.md": 180,
    ".agents/skills/penpot-mcp-operations/SKILL.md": 105,
    ".agents/skills/penpot-mcp-operations/references/mcp-failures.md": 110,
    ".agents/skills/ux-design-process/SKILL.md": 120,
    "design/_template/brief.md": 70,
    "design/_template/principles.md": 30,
    "design/_template/build/README.md": 45,
    "design/_template/media/README.md": 45,
}

SCAN = ("AGENTS.md", "README.md", ".agents/skills", "design/_template")
BANNED = re.compile(r"İHKD|ihkd|screen-\d\d|hero photo|20\d\d-\d\d-\d\d|Incident")
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)")
SENTENCE = re.compile(r"(?<=[.!?])\s+")
FENCE = re.compile(r"^\s*(```|~~~)")
SEPARATOR = re.compile(r"^\s*\|?\s*:?-{3,}")
MARKER = re.compile(r"^\s*(?:#{1,6}\s+|>\s?|(?:[-*+]|\d+[.)])\s+)")
MIN_WORDS = 10


def markdown_files(root: pathlib.Path) -> list[pathlib.Path]:
    found: list[pathlib.Path] = []
    for entry in SCAN:
        target = root / entry
        if target.is_file():
            found.append(target)
        elif target.is_dir():
            found.extend(sorted(target.rglob("*.md")))
    return found


def normalize(sentence: str) -> str:
    text = re.sub(r"[`*_\[\]()]", "", sentence.lower())
    return re.sub(r"\s+", " ", text).strip(" .,:;—–-|")


def prose_segments(line: str) -> list[str]:
    """One markdown line -> the prose it actually carries."""
    text = MARKER.sub("", line).strip()
    if not text:
        return []
    if text.startswith("|") or " | " in text:
        return [cell.strip() for cell in text.strip("|").split("|") if cell.strip()]
    return [text]


def check_lines(root: pathlib.Path) -> list[dict]:
    findings = []
    for rel, ceiling in MANIFEST.items():
        path = root / rel
        if not path.is_file():
            findings.append({"kind": "missing", "path": rel, "detail": "manifest file does not exist"})
            continue
        count = len(path.read_text(encoding="utf-8").splitlines())
        if count > ceiling:
            findings.append({"kind": "lines", "path": rel, "detail": f"{count} lines > {ceiling}"})
    return findings


def check_links(root: pathlib.Path, files: list[pathlib.Path]) -> list[dict]:
    findings = []
    for path in files:
        for target in LINK.findall(path.read_text(encoding="utf-8")):
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            clean = urllib.parse.unquote(target.split("#", 1)[0].split("?", 1)[0])
            if not clean:
                continue
            if not (path.parent / clean).exists():
                rel = str(path.relative_to(root))
                findings.append({"kind": "link", "path": rel, "detail": f"unresolved link: {target}"})
    return findings


def check_banned(root: pathlib.Path, files: list[pathlib.Path]) -> list[dict]:
    findings = []
    for path in files:
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for match in BANNED.findall(line):
                rel = str(path.relative_to(root))
                findings.append({"kind": "banned", "path": rel, "detail": f"line {number}: {match}"})
    return findings


def check_repeats(root: pathlib.Path, files: list[pathlib.Path]) -> list[dict]:
    seen: dict[str, str] = {}
    findings = []
    for path in files:
        rel = str(path.relative_to(root))
        fenced = False
        for line in path.read_text(encoding="utf-8").splitlines():
            if FENCE.match(line):
                fenced = not fenced
                continue
            if fenced or SEPARATOR.match(line):
                continue
            for segment in prose_segments(line):
                for sentence in SENTENCE.split(segment):
                    if len(sentence.split()) < MIN_WORDS:
                        continue
                    key = normalize(sentence)
                    if not key:
                        continue
                    if key in seen:
                        findings.append({"kind": "repeat", "path": rel,
                                         "detail": f"also in {seen[key]}: {sentence[:70]}…"})
                    else:
                        seen[key] = rel
    return findings



BOARD_MENTION = re.compile(r"\b(\d\d-[^\W\d_][\w-]*)\b", re.UNICODE)


def check_screens(project: pathlib.Path) -> list[dict]:
    """Opt-in project consistency: SCREENS <-> build files, README boards <-> shots PNGs."""
    findings: list[dict] = []

    def add(detail: str) -> None:
        findings.append({"kind": "screens", "path": project.name, "detail": detail})

    build_py = project / "build" / "build.py"
    screens: dict = {}
    if not build_py.is_file():
        add(f"missing build/build.py (no SCREENS to check)")
    else:
        spec = importlib.util.spec_from_file_location("docs_check_screens", build_py)
        if spec is None or spec.loader is None:
            add("build/build.py cannot be loaded")
        else:
            module = importlib.util.module_from_spec(spec)
            try:
                spec.loader.exec_module(module)
            except BaseException as exc:  # a broken runner (SystemExit included) is a finding, not a crash
                add(f"build/build.py cannot be loaded ({exc})")
            else:
                raw = getattr(module, "SCREENS", None)
                if not isinstance(raw, dict) or not raw:
                    add("build/build.py has no SCREENS entries")
                else:
                    screens = raw
    for key, value in screens.items():
        if not (project / "build" / f"{key}.js").is_file():
            add(f"SCREENS entry {key} has no build/{key}.js")
        if not (isinstance(value, (list, tuple)) and len(value) == 2):
            add(f"SCREENS entry {key} is not a (page, board) pair")
    if screens:
        for path in sorted((project / "build").glob("screen-*.js")):
            if path.stem not in screens:
                add(f"build/{path.name} is not in SCREENS")

    readme = project / "README.md"
    if not readme.is_file():
        add("missing README.md (board list to check against shots/)")
    else:
        boards = sorted(set(BOARD_MENTION.findall(readme.read_text(encoding="utf-8", errors="replace"))))
        for board in boards:
            if not (project / "shots" / f"{board}.png").is_file():
                add(f"README board {board} has no shots/{board}.png")
    return findings

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check the instruction tree: length, links, vocabulary.")
    parser.add_argument("--root", default=str(pathlib.Path(__file__).resolve().parent.parent))
    parser.add_argument("--json", action="store_true", help="machine-readable report")
    parser.add_argument("--screens", metavar="PROJECT",
                        help="also check PROJECT: SCREENS entries vs build files and README boards vs shots PNGs")
    args = parser.parse_args(argv)

    root = pathlib.Path(args.root).resolve()
    screens_project: pathlib.Path | None = None
    if args.screens:
        candidate = pathlib.Path(args.screens)
        if not candidate.is_absolute():
            under_root = root / candidate
            candidate = under_root if under_root.exists() else pathlib.Path.cwd() / candidate
        screens_project = candidate.resolve()
        if not screens_project.is_dir():
            print(f"screens project not found: {args.screens}", file=sys.stderr)
            return 2
    if not root.is_dir():
        print(f"root not found: {root}", file=sys.stderr)
        return 2
    files = markdown_files(root)
    if not files:
        print(f"nothing to check under {root} (AGENTS.md, README.md, skills, template)", file=sys.stderr)
        return 2

    findings = check_lines(root) + check_links(root, files) + check_banned(root, files) + check_repeats(root, files)
    if screens_project is not None:
        findings += check_screens(screens_project)
    missing = any(item["kind"] == "missing" for item in findings)

    if args.json:
        report = {"root": str(root), "files": len(files), "manifest": MANIFEST, "findings": findings}
        if screens_project is not None:
            report["screens"] = str(screens_project)
        print(json.dumps(report, indent=2))
    else:
        for rel, ceiling in MANIFEST.items():
            path = root / rel
            count = len(path.read_text(encoding="utf-8").splitlines()) if path.is_file() else -1
            print(f"  {count:>4}/{ceiling:<4} {rel}")
        if screens_project is not None:
            print(f"screens: {screens_project}")
        print(f"files: {len(files)}  findings: {len(findings)}")
        for item in findings:
            print(f"  - {item['kind']}: {item['path']}: {item['detail']}")
        if not findings:
            print("  docs hold: ceilings, links, vocabulary and exact-sentence uniqueness")

    if missing:
        return 2
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
