---
name: presentation-visuals
description: 'Design system + animation primitives for HTML decks and web reports. Use when: building or enhancing an HTML slide deck / web report, ''presentation visuals'', ''animate this deck'', ''enhance the slides'', ''add motion'', ''make the deck beautiful''. Inline SVG + CSS keyframes only, no libraries. Static-first, reduced-motion-guarded, restraint-driven.'
metadata:
  agent: athena
  pipeline: athena → aletheia → socrates
  canonical_refs:
  - $DECKS_HOME/<deck>/slides.html (your reference deck: hero SVGs, matrix, trust band, pricing table, heartbeat)
  - $DECKS_HOME/<deck>/slides.visual.html (canonical primitive source)
  tags:
  - type/skill
  - domain/presentation
  - scope/visual-system
  pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Presentation Visuals

The reusable visual system for **HTML decks and web reports**. Inline SVG + CSS `@keyframes` only:
no external libraries, no build step, works offline. Load this when building or enhancing any HTML deck.

**Companion files (read on demand):**
- `references/components.md`: copy-paste component blocks (matrix, spectrum, trust band, chart, lifecycle, heartbeat, hero, icon card, laser-pointer + `?slide=N` deep-link) + **structured speaker-notes convention** (LEAD narrative / INFO / WARN / Q:A: anticipated-Q&A rail / ACRO: glossary / TIME pacing), refresh-all button, and the move-to-appendix crispness discipline
- `visual-system.css`: the design tokens + primitive CSS to paste into a deck's `<style>`

## Core insight (learned, load-bearing)
The failure mode is **a few load-bearing slides carrying concepts in prose instead of geometry**: NOT a
deck-wide animation deficit. Fix those hard (hero slides); leave the rest calm. Restraint suits a
trusted-advisor narrative; over-designing fights it. Target deck-size increase ≤ ~40-50%
over the text baseline.

## Technique stack (no libraries)
- **PRIMARY:** inline SVG + CSS `@keyframes`, fired on `.slide.active [data-anim].play`.
- **SECONDARY (web reports):** `IntersectionObserver` scroll-reveal (once:true); `requestAnimationFrame` count-up.
- **GUARD:** `@media (prefers-reduced-motion: reduce)` disables ALL motion; a presenter "animations off" path for screen-share stutter.
- **KILL:** any CDN dependency (e.g. Mermaid): breaks offline in a customer room. Hand-author the SVG instead.

## Design tokens
Formalized in `visual-system.css` (`:root`). Palette: dark navy (`--bg-1/2`, `--paper`), AWS orange accent
(`--accent`), teal / green / purple / bad supporting; Inter font. Animation durations as `--anim-*` vars so
timing is consistent across decks. **Re-theme by editing `:root` only**: never hardcode hex in a component.

### Type scale + spacing scale (the "consistent CSS" DNA: MANDATORY for new decks)
Rule: consistent CSS styling, one stylesheet. Style
the **element** against a shared ladder, never set an ad-hoc per-slide `font-size`. `visual-system.css`
defines one fluid ladder and a 4px spacing scale in `:root`:
- **Type**: `--fs-cover` · `--fs-h1` · `--fs-h2` · `--fs-h3` · `--fs-lead` · `--fs-body` · `--fs-small` ·
  `--fs-micro` (each a `clamp()`: fluid across projector/screen; preferred over fixed px). The typography
  ladder block styles `h1/h2/h3/.lead/p/li/.small/.kicker/.src` to these tokens so decks inherit the scale
  for free.
- **Spacing**: `--space-1..6` (4/8/12/16/24/32px) for margin/padding/gap.
- **Rule**: a component references `var(--fs-*)`; it NEVER sets a raw `font-size` literal on text. SVG `.viz`
  label px sizes are the one legitimate exception (they scale with the SVG viewBox).
- **Enforced (advisory)**: `deck_scorecard` check **I5** + `verify_html_deck` TYPE-SCALE warn flag a deck
  with scattered distinct font-size literals and no `var(--fs-*)` references. Advisory (group I, weight 0):
  it nudges, never blocks; migrate stragglers to tokens to clear it. Checklist rows **B5** (scored) + **I5**.

## Animation primitives (the 7 + count-up)
| Primitive | Class | Fires on | Use |
|-----------|-------|----------|-----|
| Rise-in | `.rise` | `.slide.active [data-anim].play` | node/card reveal (opacity+translateY) |
| Edge-draw | `.draw` | same | SVG edge draws in (stroke-dashoffset→0); set `--len` to path length |
| Token-flow | `.token-flow` | same | dot travels an `offset-path` |
| Pulse | `.alive` | same | gentle breathing scale on a focal node |
| Ring-out | `.ring` | same | expanding fading ring around a focal node |
| Go-dark | `.go-dark` | same | dim/desaturate context for a climax |
| Fade-late | `.fade-late` | same | delayed caption reveal |
| Bar-grow | `.bar-grow` | same | `scaleY` chart bars from baseline |
| Count-up | `[data-count]` | `show()` / IO | rAF number animation: **must land on final value (see below)** |

Restart trick (in `show()`): clear `.play`, then re-add on a double-`requestAnimationFrame` so keyframes restart per slide.

## MANDATORY guarantees (these are where we've been burned)

### 1. Reduced-motion + count-up-final-value (non-negotiable)
Count-up MUST land on the exact target even when animation is skipped, and MUST short-circuit under reduced-motion.
The canonical JS (ship verbatim):
```js
const reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
slides[i].querySelectorAll('[data-count]').forEach(el=>{
  const target=+el.dataset.count, prefix=el.dataset.prefix||'', suffix=el.dataset.suffix||'', dur=1000; let t0=null;
  const final=()=>{el.textContent=prefix+target.toLocaleString()+suffix;};
  if(reduce){final();return;}                 // reduced-motion: show final value, no animation
  function step(ts){if(!t0)t0=ts;const p=Math.min((ts-t0)/dur,1);const eased=1-Math.pow(1-p,3);
    el.textContent=prefix+Math.round(target*eased).toLocaleString()+suffix;
    if(p<1)requestAnimationFrame(step);else final();}
  requestAnimationFrame(step);
  setTimeout(final, dur+250);                  // guarantee: always land on the exact target
});
```
Reduced-motion CSS guard (ship verbatim): `@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important} ...static states...}`

### 2. Heartbeat bookend: use the reliable technique only
ONE `<svg>`, wide viewBox with `preserveAspectRatio="xMidYMid meet"` so the ECG spike keeps its shape at ANY
width; pulse is a single dash on `pathLength=100` with dash+gap = 2×pathLength so only ONE pulse is ever on the
path. Do NOT use `preserveAspectRatio="none"` (flattens the spike) or a stretched-SVG approach (wraps into "two
pulses"). Full block in `references/components.md`.

## Restraint rules (do / don't)
| DO | DON'T |
|----|-------|
| Information-bearing visuals only (every SVG conveys something prose does worse) | Animation for decoration |
| Entrance-then-still on presenter slides | Infinite loops during screen-share |
| One focal animation per slide max | Multiple competing motions |
| `prefers-reduced-motion` guard on ALL motion | Ship without the a11y guard |
| Static-first: slide fully readable with motion off | Content hidden until an animation plays |
| Rich/looping motion → the WEB REPORT (read at leisure) | Rich/looping motion in the DECK (screen-shared) |
| Never animate pricing | Count-up on a price |
| Cap size ~40-50% over text baseline | Exceed the Kiro Crew bar (~55%) |
| Test on a real screen-share (Zoom/Chime) for stutter | Assume local render = customer experience |

## Energy arc (flat → crescendo → calm close)
warm-up (title, agenda, family) → architecture hero → **demo peak** → sustain → **climax (go-dark + pulse)** →
evidence (chart) → restraint (spectrum) → lifecycle hero → calm close → heartbeat bookend. Hero slides carry the
geometry; calm slides stay calm.

## Slide taxonomy
- **Hero** (invest heavy SVG): architecture, demo storyboards, lifecycle circle, the one climax slide.
- **Moderate** (high-ROI): stat count-up, before/after bar chart, spectrum, time-axis, SDLC matrix.
- **Calm** (leave alone / light polish): agenda, commercials/pricing, roadmap, next-steps, closing.

## Component palette + fix-monotony playbook (the variety bar)
**Core principle:** every slide should have a DIFFERENT primary shape. The failure mode is "info-box
monotony": a run of `grid2`/`grid3`/`grid4` card slides that read as a wall of boxes. EXAMPLE-project runs ~12
slides with almost no plain card: that's the bar. `deck_scorecard._variety_ok` flags any run of >= 3
adjacent main card-grid slides (checklist row I1).

Rotate across this palette (full markup in `references/components.md`):
| Shape | Class | Use for |
|-------|-------|---------|
| Big-type beat | `.statement` + `.statement-sub` | pacing breath before a money-shot / CTA (row I3) |
| Story-arc agenda | `.arail` (numbered nodes on a gradient track) | the "here's the hour" signpost |
| Timeline | `.rail` (year/stage dots) | progression, "the ground moved" |
| State matrix | `.sdlc` (phase x today/with-method) | diagnose + prescribe in one grid |
| Before/after | `.vs` (bad-side / good-side) | two approaches, old vs new |
| Equation | `.eqn` (term op term) | "X + Y = Z" causal claim |
| Projection rows | `.proj` (from → to) | "what it means for you", by type |
| Four cards + center | `.r22` (4 cards + center so-what) | failure modes with a unifying point |
| Offset quotes | `.quotes` (staggered) | "what we hear" voices (not a card row) |
| Three-timeline | `.hvai` (comparison bars) | vibe vs assisted vs driven |
| Two numbers | `.money` (cheap/dear) | the economics: the two figures ARE the argument |
| Interactive grid | `.smatrix` (scope selector) | "the engine flexes": click to carve down |
| Money-shot hero | inline SVG on `offset-path` | the composition-is-the-method climax |

When a slide feels like "just cards", pick the shape whose geometry carries the idea the cards were
only describing. Add a `.statement` beat wherever the deck needs to breathe.

When pasting a component into an existing deck, grep the target for incoming class and @keyframes names, prefix incoming names on collision, then re-count the original selectors to prove they are unchanged.

## Interactive depth-on-demand (drawers) + default state
- **Slide-in drawer (`.pdrawer`)** is the tool for *depth without clutter*: a fixed-right panel, hidden at
  rest, that carries a dense reference layer (e.g. per-phase stages, a readiness checklist, all 33 stages).
  Build it ONCE: a shared data object (grounded in the authoritative source) + `openDrawer/closeDrawer/
  _renderDrawer`, triggered from clickable labels/cards with a `›` affordance. Static-first (closed at rest),
  reduced-motion = instant, Esc + backdrop close, and cross-window synced via a `pdraw` bc message (+ a
  `hello` replay line so a late-joining window matches). Reuse the same drawer across slides. Checklist D5.
- **Default-on state.** A toggle/selector that starts blank looks broken on refresh. Seed its state at load
  (call `applyHState(group,key,false)` / a `populate…()` for chips) so the deck shows a live selection
  immediately. The clicked element and the panel it drives must be *visibly linked* (accent wash + connector
  nub + a brightened `.linked` panel): subtle, but never invisible.
- **Objection-handling stays full-voice.** If a slide says "what it's NOT", keep those negations legible and
  present: they pre-empt exec fears. Visually subordinate to the hero is fine; silenced-into-grey is not.
- **CLICK: teleprompter cue** on any slide the presenter must click to reveal (render it in the teleprompter
  as an accent "click to show the audience" cue).

## Consolidation discipline: a deck is a living thing, prune it
- **A ~60-min first-meeting deck is ~20-22 MAIN slides** (appendix unbounded). More than that and you can't
  present it with room for the conversation. Audit periodically; the bloat is almost always *redundancy within
  an act* (two framings of one idea, two "payoff" slides, three pacing beats back-to-back).
- **A merge is a TRANSMUTATION, not a smoosh.** Redesign two slides into ONE elevated slide where each kept
  piece is reconsidered; keep the richest visual as the hero and fold the second's unique contribution in as a
  supporting register. (Worked: equation-hero + a compact is/isnot strip; one pipeline SVG with a compounding
  *return-arc* instead of pipeline-slide + separate-loop-slide.)
- **Prefer "move to appendix" over delete**: it's the reversible cut; the concept stays on-demand, the main
  line gets lighter. Tag `data-shed="true"` + relabel the eyebrow `Appendix · …`.
- **Gate consolidations with the Polish Loop BEFORE building and AFTER** (socrates: don't silence objection-
  handling; keep teach-then-show beats separate; orpheus owns storyline; apelles gates a busy merged SVG on
  the render: split if busy; themis owns the time budget). Full re-gate after EACH structural change: counts
  in BOTH places + teleprompter regen + verify + scorecard + `node --check` + render-LOOK. **Match slides by
  FOOTER, never by PNG filename**: the export index is off-by-one (splash/appendix shift it).

## Accuracy gate (presentation content is customer-facing: this is mandatory)
Before "done", every **region / GA / preview / pricing** claim MUST be verified against live authoritative docs
(not training data, not a stale reference deck). Every on-slide stat MUST carry an on-slide citation (`.src` / `.srcs`).
Run `utils/verify_html_deck.py` (see the verification-gate skill): it flags every region/GA/$ token for
live-doc verification and catches uncited stats. This keeps every claim current and correct before a customer
sees it, e.g. a stale region count or a wrong "not supported".

**Anti-fabrication: FIRST engagement = ASK don't ASSERT (checklist I2).** On a first engagement you do NOT
know the customer's codebase. NEVER put specific estate details on a slide from an unverified brain card
(named systems, VM counts, DC-exit programmes, tech-stack specifics). Use generic archetypes + discovery
questions ("where does YOUR lifecycle wait? we map it together"). `deck_scorecard._no_fabrication` greps a
configurable stale-name list; aletheia owns the judgment. Why: every customer fact on a slide is one the customer has confirmed.

**Don't promise another team's services (checklist I4).** Don't present another team's paid engagement
as your own free offer. Offer it as an optional deeper path, never lead with it. chiron/themis own
this judgment.

## Teleprompter pairing
HTML decks pair with a BroadcastChannel-synced `teleprompter.html`. The channel name AND the `<title>` MUST be
driven from a single `DECK CONFIG` constant so they can't drift (a channel/title mismatch otherwise breaks sync).
Regenerate the teleprompter from the slides' `data-notes` after any slide edit (bring your own generator).
Start from `visual-system.css` in this skill.

**Suggested note conventions** (all optional):
- `LEAD:` the lead line · `SAY:` a spoken-narrative block ·
  `KNOW:` tech/glossary detail (for the deep slides) ·
  `WARN:`/`INFO:`/`Q:`/`A:`/`ACRO:`/`TIME:` · `-> NEXT:` the transition bridge.
- **Presenter controls** can run FROM the teleprompter: Prev/Next broadcast `nav` (the deck receives it:
  bidirectional), plus reset-timers (`reset`) and a laser toggle (`laser`). Drive the elapsed clock's
  warn/over thresholds from `DECK_BUDGET_MIN`.

## Execution
1. Read `references/components.md` for the block you need; paste its markup + CSS.
2. Paste `visual-system.css` tokens/primitives into the deck `<style>` (once).
3. Apply the energy arc; keep hero/calm discipline.
4. Wire the reduced-motion + count-up guarantees.
5. Pair the teleprompter (single DECK CONFIG).
6. Run the accuracy gate + `verify_html_deck.py` before calling it done.

### Deck keyboard reference (presenter)
`←/→` nav · `L` laser (cross-window + teleprompter-mirrored) · theme toggle top-right (auto/light/dark).

### PDF/PNG export
Do NOT rely on Chrome's `--print-to-pdf` for a deck: it captures only the active absolutely-positioned
slide, so you get 1 page. Export slide by slide with your own headless-browser script. A `@media print`
block in the deck still helps for Cmd-P from the browser.

### Reviewing the exported PNGs (keep the session fast)
Review slide PNGs with `utils/image_analysis.py` (skill `image-analysis`) or hand them to a subagent
(apelles). Do NOT `read_file` PNGs in the main session: every inline image stays in the conversation
and is re-sent on every later turn, so a long review session grows large and slow. One
`image_analysis.py --images-glob 'out/*.png' --max 6` call returns text only.
