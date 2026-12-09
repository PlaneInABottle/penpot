/**
 * <project> build library — template skeleton. Runs inside the Penpot plugin
 * after helpers.js is injected (storage.H); the project runner concatenates
 * this file before the screen file in the same call.
 *
 * Grid constants below are the spacing decision: geometry is fixed by these
 * mirrored constants (W/X/CW and snap-to-4), never bound to spacing tokens;
 * colour and type bind by token through H.apply.
 */
const LIB = (function () {
  const H = storage.H;
  const SET = "<token-set>";
  const W = 1440;
  const X = 120;
  const CW = 1200;

  const FONT = {
    sans: { id: "gfont-inter", family: "Inter" },
    mono: { id: "gfont-jetbrains-mono", family: "JetBrains Mono" },
  };

  const ROLE = {
    label: { font: "mono", variant: "500", size: 13, lh: 1.2, track: 1.1, upper: true },
    body: { font: "sans", variant: "regular", size: 16, lh: 1.5 },
    h2: { font: "sans", variant: "600", size: 28, lh: 1.2, track: -0.6 },
    h1: { font: "sans", variant: "700", size: 40, lh: 1.1, track: -1.0 },
  };

  const warnings = [];
  const gaps = [];
  let PB = null, OX = 0, OY = 0;

  const snap = (v) => Math.round(v / 4) * 4;

  function token(name) {
    return H.tokens(SET).byName[name] || null;
  }

  function bind(shape, name, props) {
    const r = H.apply(shape, SET, name, props);
    if (!r.applied) { warnings.push("missing token " + name + " on " + shape.name); gaps.push(name); }
    return r;
  }

  const paint = (shape, name) => bind(shape, name, ["fill"]);

  function page(name) {
    const p = penpot.currentFile.pages.filter((x) => x.name === name)[0];
    if (!p) throw new Error("page not found: " + name);
    return p;
  }

  // The one mono advance estimator: mono glyphs are one cell, so a label's
  // width is chars * (cell + tracking). Every right-aligned mono run uses
  // this, never a second hand-tuned multiplier.
  function monoAdvance(text, size, track) {
    return String(text).length * (size * 0.6 + (track || 0));
  }

  function start(pageName, boardName, height) {
    const p = page(pageName);
    penpot.openPage(p);
    let b = (p.root.children || []).filter((s) => s.name === boardName)[0] || null;
    if (!b) {
      b = penpot.createBoard();
      b.name = boardName;
      p.root.appendChild(b);
    } else {
      (b.children || []).slice().forEach((c) => c.remove());
    }
    b.fills = [];
    b.resize(W, snap(height || 1200));
    b.x = 0;
    PB = b; OX = b.x; OY = b.y;
    paint(b, "paper");
    return b;
  }

  function rect(parent, name, x, y, w, h, fillToken) {
    const r = penpot.createRectangle();
    r.name = name;
    (parent || PB).appendChild(r);
    r.resize(w, h);
    r.x = OX + snap(x);
    r.y = OY + snap(y);
    if (fillToken) paint(r, fillToken); else r.fills = [];
    return r;
  }

  function text(parent, name, str, roleName, colorToken, opts) {
    const o = opts || {};
    const role = ROLE[roleName] || ROLE.body;
    const font = FONT[role.font] || FONT.sans;
    const t = penpot.createText(str);
    t.name = name;
    (parent || PB).appendChild(t);
    t.fontId = font.id;
    t.fontFamily = font.family;
    t.fontVariantId = role.variant;
    t.fontSize = String(role.size);
    t.lineHeight = String(role.lh);
    if (role.track) t.letterSpacing = String(role.track);
    if (o.w) t.resize(o.w, role.size * 2);
    t.x = OX + snap(o.x || 0);
    t.y = OY + snap(o.y || 0);
    if (colorToken) paint(t, colorToken);
    return t;
  }

  // The one section head: kicker label, title, full-width rule. Screens call
  // head() once per section; a second head variant is a new lib decision,
  // recorded in brief.md, not a per-screen fork.
  function head(parent, x, y, label, title, opts) {
    const o = opts || {};
    text(parent, "head label " + label, label, "label", "ink.500",
        { x: x, y: y });
    text(parent, "head title " + label, title, "h2", "ink.900",
        { x: x, y: y + 32, w: o.w || 760 });
    rect(parent, "head rule " + label, x, y + (o.ruleAt || 100), CW, 1, "line.strong");
    return y + (o.ruleAt || 100) + 1;
  }

  const VERSION = "0.1.0";

  return {
    SET, W, X, CW, ROLE, FONT, warnings, gaps, VERSION, HELPERS: H.version,
    snap, token, bind, paint, page, monoAdvance, start, rect, text, head,
  };
})();

storage.LIB = LIB;