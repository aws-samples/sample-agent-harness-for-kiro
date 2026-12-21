---
pii: none
---
<!-- SAMPLE CODE - for instruction purposes only. Not for production use. -->
<!-- Copyright (c) 2026 Amazon.com, Inc. or its affiliates. All Rights Reserved. -->
<!-- SPDX-License-Identifier: MIT-0 -->

# Presentation component library

Copy-paste, in-design-system blocks proven on a reference deck. All use tokens/primitives from
`../visual-system.css`: paste that once into the deck `<style>`, then drop a component in. No restyle needed.
Each block: **when to use · restraint note · markup (+ any extra CSS)**.

Fire animations by wrapping the SVG/element in `data-anim` and letting `show()` add `.play` on the active slide.

---

## 1. Heartbeat bookend (title + closing slides)
**Use:** signature open/close. **Restraint:** one per bookend, nowhere else. **Why this technique:** one wide-viewBox
SVG with `preserveAspectRatio="xMidYMid meet"` keeps the ECG spike shape at any width; a single dash on
`pathLength=100` (dash+gap = 2× pathLength) means exactly ONE pulse traverses the path. Do NOT use
`preserveAspectRatio="none"` (flattens spikes) or a stretched approach (wraps into "two pulses"). Got this wrong twice.
```html
<div class="heartbeat" aria-hidden="true">
  <svg viewBox="0 0 1000 48" preserveAspectRatio="xMidYMid meet">
    <path class="hb-base"  pathLength="100" d="M0,24 L455,24 L468,24 L474,16 L482,24 L492,24 L502,3 L514,45 L524,24 L536,24 L542,17 L550,24 L1000,24"/>
    <path class="hb-pulse" pathLength="100" d="M0,24 L455,24 L468,24 L474,16 L482,24 L492,24 L502,3 L514,45 L524,24 L536,24 L542,17 L550,24 L1000,24"/>
  </svg>
</div>
```

## 2. Architecture hero SVG (the technical centerpiece)
**Use:** the "how it works" slide. **Restraint:** ONE hero per agent/topic; reuse the same scaffold for a paired
"evolution" slide (same node positions, new layers `.draw` in). Nodes `.rise` staggered; edges `.draw`; one
`.token-flow` traverses the signal path.
```html
<svg class="viz viz-wide" viewBox="0 0 1040 250" data-anim aria-label="Signal → agent → root cause → approve">
  <defs><marker id="ah" markerWidth="9" markerHeight="9" refX="7" refY="3" orient="auto"><path d="M0,0 senior,3 L0,6" fill="var(--accent)"/></marker></defs>
  <path class="draw edge-accent" style="--len:130" d="M170,80 H298" marker-end="url(#ah)"/>
  <g class="rise" style="animation-delay:.05s"><rect class="box-bad" x="40" y="45" width="130" height="70" rx="10"/><text class="lbl-k" x="105" y="72" text-anchor="middle">Signal fires</text></g>
  <g class="rise" style="animation-delay:.35s"><rect class="box-accent" x="300" y="40" width="170" height="80" rx="10"/><text class="lbl" x="385" y="72" text-anchor="middle" font-weight="800">Agent investigates</text></g>
  <!-- …more nodes… -->
  <circle class="token-flow" r="5" fill="var(--accent)" style="offset-path:path('M105,80 H385 H685 H960');offset-rotate:0"/>
</svg>
```

## 3. SDLC coverage matrix (`.sdlc`): "where the agents fit the lifecycle"
**Use:** map tools/agents across Plan→Design→Build→Deploy→Operate; show coverage vs gaps. **Restraint:** replaces
a redundant capability-card row: don't run both. Status cells: `.sec`/`.ops` (GA, solid), preview via a `.spd`
badge, `.road` (hatched roadmap), `.nocov` (gap). **Do NOT copy stale statuses: re-map to current GA/preview.**
```html
<div class="sdlc">
  <div></div>
  <div class="stagehd">Plan</div><div class="stagehd">Design</div><div class="stagehd">Build &amp; Test</div><div class="stagehd">Deploy</div><div class="stagehd">Operate</div>
  <div class="rowlbl">Traditional</div>
  <div class="cell nocov"><span class="x">&times;</span>no native tool</div>
  <div class="cell nocov"><span class="x">&times;</span>no native tool</div>
  <div class="cell trad">SAST · SCA</div><div class="cell trad">DAST · manual pentest</div>
  <div class="cell nocov"><span class="x">&times;</span>no native tool</div>
  <div class="rowlbl" style="color:var(--accent-deep)">Agent A</div>
  <div class="cell road">Roadmap item<span class="rn">Roadmap</span></div>
  <div class="cell sec">Design Review<span class="spd">Minutes</span></div>
  <div class="cell sec">Code Review<span class="spd">Every PR</span></div>
  <div class="cell sec">Pen Testing<span class="spd">Hours</span></div>
  <div class="cell road">Roadmap item<span class="rn">Roadmap</span></div>
</div>
<div class="sdlc-legend">
  <span class="k"><span class="sw sec"></span> Agent A (GA)</span>
  <span class="k"><span class="sw ops"></span> Agent B (GA)</span>
  <span class="k"><span class="sw road"></span> Roadmap</span>
  <span class="k"><span class="sw trad"></span> Traditional</span>
</div>
```
```css
.sdlc{display:grid;grid-template-columns:132px repeat(5,1fr);gap:.5rem;margin:1.4rem 0 .8rem;align-items:stretch}
.sdlc .rowlbl{font-size:.74rem;font-weight:800;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);display:flex;align-items:center;justify-content:flex-end;text-align:right;padding-right:.5rem}
.sdlc .stagehd{font-size:.8rem;font-weight:800;color:var(--ink);text-align:center;padding:.45rem .3rem;border-bottom:2px solid var(--accent);display:flex;align-items:center;justify-content:center;min-height:3em}
.sdlc .cell{border-radius:9px;padding:.55rem .5rem;text-align:center;font-size:.82rem;font-weight:600;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:.2rem;min-height:3.2rem}
.sdlc .cell .spd{font-family:var(--mono);font-size:.58rem;font-weight:700;letter-spacing:.05em;text-transform:uppercase;border-radius:999px;padding:.1rem .45rem}
.sdlc .cell.sec{background:var(--accent-soft);color:var(--accent-deep);border:1px solid rgba(255,138,42,.4)}
.sdlc .cell.sec .spd{background:rgba(52,211,153,.16);color:var(--ok);border:1px solid rgba(52,211,153,.35)}
.sdlc .cell.ops{background:rgba(56,189,248,.10);color:var(--teal-2);border:1px solid rgba(56,189,248,.4)}
.sdlc .cell.road{background:repeating-linear-gradient(45deg,rgba(255,138,42,.05),rgba(255,138,42,.05) 6px,rgba(255,138,42,.10) 6px,rgba(255,138,42,.10) 12px);border:1px dashed rgba(255,138,42,.4);color:var(--accent-deep)}
.sdlc .cell.road .rn{font-size:.58rem;letter-spacing:.06em;text-transform:uppercase;color:var(--faint);font-weight:700}
.sdlc .cell.trad{background:rgba(148,161,188,.10);color:var(--ink-2);border:1px solid var(--line)}
.sdlc .cell.nocov{background:rgba(148,161,188,.05);border:1px solid rgba(148,161,188,.16);color:var(--faint);font-weight:500;font-size:.72rem}
.sdlc-legend{display:flex;gap:1.3rem;flex-wrap:wrap;font-size:.76rem;color:var(--muted);align-items:center}
.sdlc-legend .sw{width:24px;height:13px;border-radius:4px;display:inline-block}
.sdlc-legend .sw.sec{background:var(--accent-soft);border:1px solid rgba(255,138,42,.4)}
.sdlc-legend .sw.ops{background:rgba(56,189,248,.10);border:1px solid rgba(56,189,248,.4)}
.sdlc-legend .sw.road{background:repeating-linear-gradient(45deg,rgba(255,138,42,.05),rgba(255,138,42,.05) 4px,rgba(255,138,42,.12) 4px,rgba(255,138,42,.12) 8px);border:1px dashed rgba(255,138,42,.4)}
.sdlc-legend .sw.trad{background:rgba(148,161,188,.10);border:1px solid var(--line)}
```

## 4. Autonomy spectrum (gradient bar + position markers)
**Use:** "you dial the autonomy" / any left-to-right maturity axis. **Restraint:** make it the hero (2× width);
compress any redundant cards to one-liners. Segments `.rise` L→R; markers `.rise` last.
```html
<svg class="viz viz-wide" viewBox="0 0 1040 170" data-anim aria-label="Autonomy spectrum">
  <defs><linearGradient id="sg" x1="0" x2="1"><stop offset="0" stop-color="var(--teal)"/><stop offset="1" stop-color="var(--accent)"/></linearGradient></defs>
  <rect class="draw" style="--len:920" x="60" y="70" width="920" height="10" rx="5" fill="url(#sg)" stroke="none"/>
  <g class="rise" style="animation-delay:.15s"><text class="lbl-k" x="175" y="106" text-anchor="middle">Notify</text></g>
  <!-- …Recommend / Act w-approval / Autonomous… -->
  <g class="rise" style="animation-delay:1s"><circle cx="290" cy="75" r="10" fill="var(--teal)" stroke="var(--paper)" stroke-width="2"/><text class="lbl-sm" x="290" y="52" text-anchor="middle" fill="var(--teal-2)" font-weight="800">Agent A</text></g>
</svg>
```

## 5. Trust band (3 checkmark pillars)
**Use:** answer the autonomy/anxiety question ("is it safe?"). **Restraint:** 3 pillars max, short.
```html
<div class="trust" data-anim>
  <div class="tp"><span class="ck">&#10003;</span><span class="tt"><b>Validated, not guessed</b>proven by real evidence, no hallucinated results</span></div>
  <div class="tp"><span class="ck">&#10003;</span><span class="tt"><b>Shows its reasoning</b>every step transparent and auditable</span></div>
  <div class="tp"><span class="ck">&#10003;</span><span class="tt"><b>You hold the gate</b>the agent proposes; a human approves</span></div>
</div>
```
```css
.trust{display:grid;grid-template-columns:repeat(3,1fr);gap:1rem;margin:1rem 0 .4rem}
.trust .tp{display:flex;align-items:flex-start;gap:.7rem;background:rgba(52,211,153,.06);border:1px solid rgba(52,211,153,.25);border-radius:12px;padding:.8rem 1rem}
.trust .tp .ck{flex:0 0 auto;color:var(--ok);font-weight:800;font-size:1.05rem}
.trust .tp .tt{font-size:.95rem;line-height:1.3;color:var(--ink-2)}
.trust .tp .tt b{color:var(--ink);font-weight:700;display:block}
```

## 6. Pricing table (`.ptable`)
**Use:** commercials slide, worked examples. **Restraint:** NEVER animate pricing; no count-up on a price. Always cite the source.
```html
<table class="ptable">
  <tr><th>Tier</th><th>Time</th><th>Units</th><th style="text-align:right">Cost</th></tr>
  <tr><td class="sz">Small</td><td>&lt;time&gt;</td><td>&lt;units&gt;</td><td class="cost">&lt;$ cost&gt;</td></tr>
  <tr><td class="sz">Medium</td><td>&lt;time&gt;</td><td>&lt;units&gt;</td><td class="cost">&lt;$ cost&gt;</td></tr>
</table>
<p class="src"><b>Source:</b> …verified &lt;date&gt;.</p>
```
```css
.ptable{width:100%;border-collapse:collapse;font-size:.9rem;margin:.3rem 0}
.ptable th{color:var(--accent-deep);font-size:.72rem;text-transform:uppercase;letter-spacing:.06em;text-align:left;padding:.3rem .5rem;border-bottom:1px solid var(--line)}
.ptable td{padding:.3rem .5rem;border-bottom:1px solid rgba(40,54,90,.5);color:var(--ink-2)}
.ptable .cost{text-align:right;font-weight:800;color:var(--ink)}
```

## 7. Before/after bar chart (SVG, `scaleY` grow)
**Use:** impact/evidence slide: "read 3 bullets + do math" → "see the gap." **Restraint:** label both bars; count-up the delta only (never a price). Bars `class="bar-grow"` with `transform-origin:bottom`.
```html
<svg class="viz viz-wide" viewBox="0 0 1040 130" data-anim aria-label="MTTR down 64%">
  <g><text class="lbl-sm" x="150" y="118" text-anchor="middle">MTTR &minus;64%</text>
    <rect x="90" y="20" width="46" height="80" fill="var(--faint)" opacity=".45" style="transform-box:fill-box;transform-origin:bottom" class="bar-grow"/>
    <rect x="150" y="50" width="46" height="50" fill="var(--ok)" style="transform-box:fill-box;transform-origin:bottom" class="bar-grow"/>
    <text class="lbl-sm" x="113" y="14" text-anchor="middle">9.07h</text><text class="lbl-sm" x="173" y="44" text-anchor="middle" fill="var(--ok-2)">3.25h</text></g>
</svg>
```

## 8. Circular lifecycle (4 arcs + pulsing core + orbiting token)
**Use:** "day in the life" / build→test→operate→optimise operating model. **Restraint:** the emptiest slide becomes a hero; one orbiting token only.
```html
<svg class="viz" viewBox="0 0 480 320" data-anim style="max-width:440px" aria-label="Lifecycle around a core">
  <circle class="draw" style="--len:565;stroke:var(--teal)"   cx="240" cy="160" r="90" fill="none" stroke-width="12" stroke-dasharray="130 435" transform="rotate(-90 240 160)"/>
  <circle class="draw" style="--len:565;stroke:var(--accent)" cx="240" cy="160" r="90" fill="none" stroke-width="12" stroke-dasharray="130 435" transform="rotate(0 240 160)"/>
  <circle class="draw" style="--len:565;stroke:var(--ok)"     cx="240" cy="160" r="90" fill="none" stroke-width="12" stroke-dasharray="130 435" transform="rotate(90 240 160)"/>
  <circle class="draw" style="--len:565;stroke:var(--warn)"   cx="240" cy="160" r="90" fill="none" stroke-width="12" stroke-dasharray="130 435" transform="rotate(180 240 160)"/>
  <circle class="ring"  cx="240" cy="160" r="48" fill="none" stroke="var(--accent)" stroke-width="1.5"/>
  <circle class="alive" cx="240" cy="160" r="36" fill="var(--accent-soft)" stroke="var(--accent)" stroke-width="1.5"/>
  <text x="240" y="164" text-anchor="middle" font-weight="800" font-size="15" fill="var(--accent-deep)">Core</text>
  <circle class="token-flow" r="5" fill="var(--accent)" style="offset-path:path('M240,70 A90,90 0 1,1 239,70')"/>
</svg>
```

## 9. Card with line-icon glyph
**Use:** a "family" / roster slide. Icons make it scannable in 2s. **Restraint:** 24px stroke glyphs, `currentColor` inherits the accent.
```html
<div class="ragent"><h3><span class="ic" style="color:var(--accent-deep)">
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="12" r="3.2"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3"/></svg>
</span>Item name <span class="tag tag-ga">GA</span></h3><p>One-line description.</p></div>
```

---
**Reminder:** after dropping any component, run the accuracy gate + `utils/verify_html_deck.py`, and confirm the
reduced-motion + count-up guarantees are wired (see SKILL.md). Cite every stat on-slide.

---

## More components

Full working markup lives in `$DECKS_HOME/<deck>/slides.html`.
Copy the slide, re-theme via `:root`, keep the reduced-motion + count-up guards.

### All-services overview hero
N service boxes grouped by the vendor's own framing, arranged around a central `.alive` node.
**Load-bearing rule:** draw a faint connector `edge` from EVERY box to the center. The "grouped around X"
claim must be visually true, or drop the framing and present as labeled columns.

### Two-plane band diagram
Two stacked full-width `<rect>` bands (define-plane on top, enforce-plane below), one arrow between them,
one tagline ("X defines what's allowed; Y applies it in real time"). Any control-plane/enforcement-plane
story.

### "Pieces come together" assembly hero (before a demo)
Number the pieces 1→N left-to-right; animate ONE `.token-flow` dot along the full path; add a full-width
rail beneath for the cross-cutting property; land one thesis line about how the pieces compose.
A strong "how it solves the problem" slide.

### Demo "what we built + take the code"
Two columns: left = the deployable artifact (IaC component list); right = a `.callout` offering the sample
code. Headline must carry the honest qualifier ("deployable **reference** infrastructure"), not just fine print.

### CTA timeline
Three `.card`s (for example: start / first weeks / output) + a single bold callout naming the decision you are asking for.

### Teleprompter generator (not a visual, but ship one with every deck)
Your generator should extract `data-notes` from slides.html → teleprompter.html. Single source of truth;
parses DECK_SYNC_CHANNEL/DECK_TITLE from the slides; emits MAIN_COUNT/TOTAL_COUNT; handles `data-shed="true"`
appendix slides. **After inserting any slide, re-verify the `-> NEXT` pointer chain**: the prior slide's
pointer now names the slide that got pushed down. Rerun the generator after every edit.

### Structured speaker notes: the two-column presenter aid
The failure mode is a `data-notes` blob that MIXES spoken script, stage directions, and reference facts:
hard to present from. Fix: a line-based convention that `render_notes()` splits into a **two-column card**
(spoken script LEFT, reference rail RIGHT). This is the standard: adopt it on every presenter deck.

| Prefix | Renders as | Use |
|--------|-----------|-----|
| `LEAD:` | big narrative block, left, orange bar | the **spoken script**: flowing prose, NOT bullets. Keep the presenter's voice. |
| `• ` | bulleted beat, left | optional spoken step-list, used sparingly (narrative LEAD is the default) |
| `WARN:` | red box, left | a delivery **don't** / stage direction (pause, go-dark, "say X plainly"): pulled OUT of the script |
| `INFO:` | blue "for reference · if asked" rail, right | facts/numbers/sources the presenter glances at |
| `Q:` / `A:` | **"💬 If they ask"** block, right | **anticipated audience question + crisp cited answer** (the differentiator. Seed on key slides) |
| `ACRO:` | glossary rail, right | terms to define live (e.g. service or API names the audience may not know) |
| `TIME:` | pacing hint, right | per-slide budget (sum to the slot; the clock warns/caps against it) |
| `-> NEXT:` | green transition box | the up-next pointer (also drives the generator's NEXT-chain) |

Parsing + render: extend `render_notes()` to collect `qa=[{q,a}]` and `acros=[]`; render a `.qa-box`
("💬 If they ask", `.qa-q`/`.qa-a`) and `.acro-box` into the right rail. CSS: `.qa-q::before{content:"Q "}`,
`.qa-a::before{content:"A "}`. Retune the elapsed-clock `WARN_MS`/`OVER_MS` to the real slot (e.g. 25/30 min).
**Why it works:** the presenter reads the narrative, never hunts for a fact mid-sentence, and Q&A is pre-answered.

### Refresh-all button + deep-links (presenter QoL)
- **Refresh-all:** a teleprompter button `refreshAll()` that broadcasts `{type:'reload'}` on the shared
  channel then self-reloads 150ms later; add `else if(d.type==='reload')location.reload()` to the
  `bc.onmessage` of BOTH the deck and the teleprompter. One click brings every open window to the latest.
- **Deep-links:** `?slide=N` (deck) and `?card=N` (teleprompter), 1-based. Invaluable for headless
  per-slide review screenshots and for jumping straight to a slide mid-session.

### Crispness discipline: MOVE to appendix, don't delete
When a slide is repetitive/plateauing (a feature-recap after the demo peak; a second climax that re-tells
an earlier beat), the fix is almost always: **move it to the appendix** (`data-shed="true"`, renumber the
`Appendix An` eyebrows, bump `MAIN_COUNT`) and fold its one unique point into a neighbour, OR **refocus** it
onto a distinct angle: NOT cut it. A reviewer (orpheus) flagging a "double-climax plateau" is the signal.
Keep the main spine tight (≈18-19 slides, ~30 min incl. demo); the appendix is the Q&A safety net.

### Laser pointer (cross-window, dimension-independent): ship on every presenter deck

**The hard constraint (researched, load-bearing):** a browser page CANNOT read the OS cursor when it is over
another window or a different monitor: `mousemove` only fires while the pointer is over the page (security).
So a literal "laser that follows my cursor regardless of which screen it's on" is impossible for foreign windows.
`getScreenDetails()` / `screenX` give screen *geometry*, never the cursor. **Do not promise the literal ask.**

**What works (element-anchored: the ONLY approach that survives a responsive deck):** viewport/stage
fractions DRIFT because a responsive deck (vw/vh + `clamp()` caps) reflows differently in two windows, even
at the same aspect ratio, a title wraps 1 vs 2 lines and everything shifts. Do NOT map by viewport or a fake
16:9 stage. Instead anchor to the DOM: on `mousemove`, `document.elementFromPoint(x,y)` → the element under
the cursor; compute its **child-index path from the active slide** (identical tree in both windows) + the
cursor's **fraction within that element's bounding box**; relay `{path,fx,fy}`. The receiver resolves the same
path in ITS layout, reads that element's rect, and places the dot at `rect.left+fx*rect.width`. Proven correct
by construction: the index path round-trips to the same element regardless of layout, and `fx,fy∈[0,1]` always
lands inside the box. Works at ANY window size / aspect / partial screen, no deck-layout change. Draw locally
at the true cursor for the presenter's own screen; the relayed anchor is what the shared window renders. Toggle `L`.

DOM (after `<body>`): `<div id="laser"></div>`: CSS as the red-dot block above (`pointer-events:none` so it's
transparent to `elementFromPoint`).

JS (deck; uses the existing `bc` channel and `slides`/`i`):
```js
const laser=document.getElementById('laser'); let laserOn=false;
function activeSlide(){return slides[i];}
function elPath(el){const root=activeSlide(),p=[];while(el&&el!==root){const par=el.parentNode;if(!par)break;p.unshift([].indexOf.call(par.children,el));el=par;}return el===root?p:null;}
function elFromPath(p){let el=activeSlide();for(const k of p){if(!el||!el.children[k])return null;el=el.children[k];}return el;}
function drawAt(px,py){laser.style.left=px+'px';laser.style.top=py+'px';laser.classList.add('on');}
function placeFromPath(p,fx,fy){const el=elFromPath(p);if(!el){laser.classList.remove('on');return;}const r=el.getBoundingClientRect();drawAt(r.left+fx*r.width,r.top+fy*r.height);}
function hideLaser(){laser.classList.remove('on');}
function toggleLaser(){laserOn=!laserOn;if(!laserOn){hideLaser();bc&&bc.postMessage({type:'laser',on:false});}}
addEventListener('mousemove',e=>{if(!laserOn)return;drawAt(e.clientX,e.clientY);
  let el=document.elementFromPoint(e.clientX,e.clientY);const root=activeSlide();
  while(el&&el!==root&&!root.contains(el))el=el.parentNode;
  if(!el||!root.contains(el)){const r=root.getBoundingClientRect();bc&&bc.postMessage({type:'laser',on:true,path:[],fx:(e.clientX-r.left)/r.width,fy:(e.clientY-r.top)/r.height});return;}
  const r=el.getBoundingClientRect(),path=elPath(el);
  if(bc&&path)bc.postMessage({type:'laser',on:true,path,fx:(e.clientX-r.left)/r.width,fy:(e.clientY-r.top)/r.height});
},{passive:true});
// keydown: else if(e.key==='l'||e.key==='L'){toggleLaser();e.preventDefault();}
// bc.onmessage: else if(d.type==='laser'){ if(!d.on)hideLaser(); else if(d.path&&d.path.length===0){const r=activeSlide().getBoundingClientRect();drawAt(r.left+d.fx*r.width,r.top+d.fy*r.height);} else placeFromPath(d.path,d.fx,d.fy); }
```
Notes: keep the laser OFF the teleprompter (speaker view is not the shared output). Pointer feature → no
reduced-motion concern. Also ship a `?slide=N` (1-based) deep-link: invaluable for headless per-slide review.


---

## Teleprompter Q&A "If they ask" + ACRO glossary rails
**Use:** a hands-on/workshop deck where the presenter needs pre-answered audience questions + a term
glossary in the reference rail. **Restraint:** reference-rail only (right column), never on the slide.
**How:** have your teleprompter generator parse three more line prefixes from `data-notes`:
`Q:` / `A:` (paired into a `.qa-box`) and `ACRO:` (into an `.acro-box`), rendered in the reference aside.
Refcard CSS: `.qa-q::before{content:"Q "}` (accent) / `.qa-a::before{content:"A "}` (ok-green); `.acrow`
muted small. **FOOTGUN (fixed in production):** the section regex MUST tolerate `>` inside
`data-notes` (e.g. `-> NEXT:`). Use `section_re = <section\s+class="slide([^"]*)"(.*?")\s*>\s*(.*?)</section>`
and an `attr()` lookahead `{name}="(.*?)"(?=\s|$)`: a naive `([^>]*)` attrs group truncates at the first
`>` and silently EMPTIES every notes body downstream of a slide that has Q:/A: notes.

## Interactive scope/mode toggle
**Use:** a "pick a mode, see what's in/out" slide (e.g. AI-DLC scope → which phases run). **Restraint:**
NOT an animation (no reduced-motion concern) but SHIP A STATIC-READABLE DEFAULT (one mode pre-selected).
**How:** a `.scopebtn` button group + a data map + a content swap; clicking a button toggles `.on` on it,
`.off` on the non-selected content columns, and rewrites a "why" line. Pattern (self-contained inline
`<script>` in the section):
```js
var MAP={express:{on:['inception','construction'],cnt:'10 / 33',why:'…'}, mvp:{…}, …};
bar.addEventListener('click',e=>{var b=e.target.closest('.scopebtn');if(b)apply(b.dataset.scope);});
function apply(k){var s=MAP[k];btns.forEach(b=>b.classList.toggle('on',b.dataset.scope===k));
  cols.forEach(c=>c.classList.toggle('off',s.on.indexOf(c.dataset.phase)<0));why.innerHTML=s.why;}
apply('express'); // static default
```
CSS: `.scopebtn.on{border-color:var(--accent);background:var(--accent-soft)}` ·
`.phasecol.off{opacity:.3;filter:grayscale(.8)}`. Node-syntax-check the inline JS before shipping.

## Count-up on a proof/stat slide (mandatory guard)
**Use:** add crescendo to ONE stat on a proof slide. **Restraint:** never on a price; one per slide.
Ship the canonical guarded JS (reduced-motion short-circuit + `setTimeout(final,dur+250)`) and call it
from `render()`/`show()` on the active slide. `[data-count="5"] [data-suffix="+"]`. `verify_html_deck.py`
FAILS if the guard is missing.

## Refresh-all button (presenter QoL)
**Use:** one click reloads the deck + every open teleprompter window. **How:** `refreshAll(){ if(ch)
ch.postMessage({type:'reload'}); setTimeout(()=>location.reload(),150); }` + handle `{type:'reload'}`
in BOTH the deck's and teleprompter's channel `onmessage` → `location.reload()`. Pair with `?slide=N` /
`?card=N` deep-links.

> **Reusable generator:** keep one generator as the single-source-of-truth template. It should parse
> `DECK_SYNC_CHANNEL` + `<title>` from the deck (can't drift), emit `MAIN_COUNT`/`TOTAL_COUNT`, and
> render LEAD/•/WARN/INFO/TIME/Q:/A:/ACRO:/→NEXT. Rerun after ANY slide edit; re-verify the →NEXT chain
> after any insertion.

---

## Auto-animate (opt-in, matched-element tween across adjacent slides)

**Use:** an "evolution" pair where slide N+1 is slide N with elements moved/resized/added. The shared
elements smoothly tween instead of hard-cutting (reveal.js's data-auto-animate, done with no library).
**Restraint:** opt-in per slide-pair; one evolution pair per concept; reduced-motion disables it (hard cut).
**How it works:** give matching elements the SAME `data-id` on both slides. On nav into the target slide,
for each `data-id` present on BOTH the previous and current slide, FLIP-tween: measure the previous
element's rect, set the current element to start from that rect (translate+scale), then release to its
natural position in one transition. Elements with a `data-id` only on the new slide just rise-in normally.

Mark the pair:
```html
<section class="slide" data-auto-animate><!-- slide N -->
  <div class="box" data-id="hero" style="left:40px;top:120px">Agent</div>
</section>
<section class="slide" data-auto-animate><!-- slide N+1: same data-id, new position/size -->
  <div class="box" data-id="hero" style="left:420px;top:60px;transform:scale(1.4)">Agent</div>
  <div class="box rise" data-id="new">+ Guardrail</div>  <!-- only here: normal rise-in -->
</section>
```

JS (ship verbatim; uses the existing `slides`/`i` + `show()`), reduced-motion-guarded:
```js
const _reduceAA = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
function autoAnimate(prevIdx, curIdx){
  if(_reduceAA) return;                                   // reduced motion: no tween, hard cut
  const prev=slides[prevIdx], cur=slides[curIdx];
  if(!prev||!cur||!prev.hasAttribute('data-auto-animate')||!cur.hasAttribute('data-auto-animate'))return;
  const prevById={};
  prev.querySelectorAll('[data-id]').forEach(el=>{prevById[el.getAttribute('data-id')]=el.getBoundingClientRect();});
  cur.querySelectorAll('[data-id]').forEach(el=>{
    const from=prevById[el.getAttribute('data-id')]; if(!from)return;      // new element -> normal reveal
    const to=el.getBoundingClientRect(); if(!to.width||!to.height)return;
    const dx=from.left-to.left, dy=from.top-to.top, sx=from.width/to.width, sy=from.height/to.height;
    el.style.transformOrigin='top left';
    el.style.transition='none';
    el.style.transform=`translate(${dx}px,${dy}px) scale(${sx},${sy})`;    // start at prev rect
    requestAnimationFrame(()=>requestAnimationFrame(()=>{                   // release -> natural pos
      el.style.transition='transform .5s cubic-bezier(.2,.8,.2,1)';
      el.style.transform='';
    }));
  });
}
// in show(n): remember the slide you're leaving, then call autoAnimate(prevIdx, i) AFTER activating i.
```
**Footgun:** auto-animate reads `getBoundingClientRect()`, so BOTH slides must be laid out. Call it
*after* the new slide gets `.active` (so `cur` has real rects) but keep the previous slide in the DOM
(don't `display:none` it until after you've measured). `verify_html_deck.py` treats `data-auto-animate`
as motion → it must carry the reduced-motion short-circuit (above) or the accuracy gate warns.

## Interactive components: canonical markup lives in your latest deck

To avoid CSS drift, these are documented in the SKILL (patterns) with their canonical markup in the most
recent deck (`$DECKS_HOME/<deck>/slides.html`). Copy from there:
- **`.pdrawer`**: fixed-right slide-in drawer for depth-on-demand (per-phase detail, checklists, a full
  stage list). Static-first, reduced-motion instant, Esc + backdrop close, cross-window `pdraw` sync. Shared
  `PHASES{}` data + `openDrawer/closeDrawer/_renderDrawer`. Triggers carry a `›` affordance (`.pdopen`).
- **`.isnot2`**: balanced two-column "what it IS (green ✓) / what it is NOT (red ✗)" summary; pairs under a
  hero visual (e.g. `.eqn`) so one slide answers is + isn't without two slabs.
- **`.notrow`**: compact full-voice negation chips (lighter alternative to `.isnot2` when space is tight;
  keep legible: objection-handling, never muted to silence).
- **`.stepstages` / `.stchip`**: the `.smatrix` stage-chip look ported INTO other slides (e.g. lifecycle
  phase boxes) to add "visual magic" with the real stage ids, rendered from the shared data object.

## More patterns

Canonical markup in `$DECKS_HOME/<deck>/slides.html`. Copy from there.
- **`.lxpanel`: inline phase-expand** (distinct from `.pdrawer`). Click a lifecycle/step box and the real
  stages reveal *inline below the row* (not a drawer). Use when the depth is light enough to stay on-slide
  and the user benefits from seeing it in the flow; use the drawer when the depth is heavy or would push the
  slide over. Reuses the shared `PHASES{}` data; cross-window `lxstate` sync + hello-replay. `applyLx/lxpick`.
- **M1: static architecture pipeline (appendix complement, NOT a second centerpiece).** When the deck
  already has an animated "whole machine / compounding loop" centerpiece, do NOT build a second from-scratch
  architecture SVG that competes with it (apelles: `second-architecture-svg-competes-with-centerpiece`).
  Instead add a *static* left-to-right pipeline in the appendix: e.g. input → step A → step B → review →
  output, with a dashed return-path for the feedback loop.
  It answers "how does it actually work?" as a reference view without stealing the hero's thunder.
- **M2: engine-topology as appendix.** "How is it built?" → a 2×2 of the main building blocks.
  Keep COUNTS
  (agent totals, stage counts) in the teleprompter `KNOW:` note with a "re-verify live" flag, NOT on-slide
  (Brain Trust rule: perishable numbers off the slide). Appendix, never main-line dense.
- **Fold-not-add (card-grid clutter guard).** When a card grid is a composed `2×2 + callout` (e.g. `.r22` +
  `.r22-so`), do NOT append a 5th card: it breaks the grid geometry. Fold the new concept into an existing
  card's title/subtitle + its reveal-panel content instead (fingerprint: `card-append-breaks-four-card-grid`).

## Terminology-collision audit (ship-blocker discipline)
Before shipping, AUDIT any load-bearing term for conflicting meanings across slides. Example (synthetic):
one term used for a *bad* path on an early slide AND for the *good* top rung of a maturity ladder later:
opposite meanings, same term, same deck. Fix: rename the non-canonical use and add a one-line
disambiguation in the teleprompter `KNOW:` note. Grep the term across the deck + remember interactive JS
state strings are a surface too.
