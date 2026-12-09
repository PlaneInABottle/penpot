# <project> — brief

Copy of `design/_template`. Every section is a decision with a date; nothing here is restated in a skill. Fill §1 before any screen, §2 before any layout.

## 1. Product

- Organisation, product, category convention borrowed (and what is invented).
- Audience, in one line, as the visitor would describe themselves.
- One primary action per screen.
- The idea in one sentence, in the product's own words.

## 2. Direction

- Chosen direction, named, with its mechanism and a "refuses" clause.
- The two rejected directions, one line each, with the reason.
- Four structural axes: surface / density / navigation model / the element that exists only here.
- References to study (3-5, named products/sites; one structural idea each, mechanism not skin):

| reference | structural idea taken |
|---|---|
| named reference 1 | the mechanism borrowed, in one line |
| named reference 2 | the mechanism borrowed, in one line |
| named reference 3 | the mechanism borrowed, in one line |

- Anti-pattern tiles looked at and refused (2):

| tile / source | looked at for | rejected because |
|---|---|---|
| refused tile 1 | the tempting mechanism | the reason it cannot carry this product |
| refused tile 2 | the tempting mechanism | the reason it cannot carry this product |

## 3. Story (as-built)

Per screen: `task`, `hook → proof → path → action`, `primaryCta`, `states`, `mobile`, `firstViewport`, `claims`. The live copy of this section is `ux-spec.json`; prose here only records why a beat is what it is.

## 4. Rhythm and type

- Section rhythm in px, data-row height, spacing scale, type scale.
- Line-height/tracking bands by role (numbers, not adjectives): display 1.0-1.2, body/lead 1.4-1.6, meta/label 1.2 with tracking declared per role in `lib.js` ROLE; a band outside this needs a reason here.
- Icons are glyphs from one named icon set (or text glyphs a UI font carries); emoji is never an icon (`text.emoji` is HIGH).
- Transitions bind no new tokens: durations/easing are a documented convention over the colour tokens already in `tokens.json`:

| change | convention | colour rule |
|---|---|---|
| hover/default reveal | 150-250ms ease-out, always `easing` | recolours only with the declared accent token |
| press/selected state | 150-250ms ease-out, always `easing` | no new hex; state via a token already declared |
- Margin and bleed decisions, one line each.
- Declared surface palette: white and alt hexes, mirrored in `craft-rules.json` (`surface_white`, `surface_alt`). `surface.role` warns and skips until they are declared.
- Any deviation from a lint default, with the reason (`craft-rules.json` is the machine copy).

## 5. Copy

- Vocabulary, numbers and dates as the project writes them; banned phrases.
- Every string changed after the direction was frozen is synced back here, or the brief stops being the source of truth.

## 6. Media

| slot | board | role (shows / proves / sets mood) | source (pinned URL) | crop |
|---|---|---|---|---|

The table is the only source for photo choice: a rebuild re-imports from it.

## 7. Review

- Hero choice and the rejected candidates.
- Independent review scores per board (rubric: `ux-design-process` §7).

## 8. Gaps

Anything not covered by the gates, stated as a gap and never as done.
