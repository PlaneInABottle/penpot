/**
 * screen-01 — template example screen. Minimal LIB skeleton: one head, one
 * body text, one rule band. Replace the strings/geometry from brief.md and
 * ux-spec.json; keep every y below derived from the cursor/head() return.
 *
 *   python3 design/<project>/build/build.py screen-01 --dry-run
 */
const S = LIB;
const pb = S.start("Page", "01-home", 1200);

let y = 120;
y = S.head(pb, S.X, y, "Section label", "Screen title goes here", {}) + 48;
S.text(pb, "body intro", "Body copy from brief.md section 3 lives here.",
  "body", "ink.900", { x: S.X, y: y, w: 760 });
S.rect(pb, "body rule", S.X, y + 120, S.CW, 1, "line.strong");