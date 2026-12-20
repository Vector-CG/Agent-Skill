# Graphics test plan

Every graphic is tested against this plan before hand-off. The results go back to the user as a **contact sheet**: one picture of every state and every test value, each marked PASS, WARN or FAIL.

[`scripts/graphic_test.py`](../scripts/graphic_test.py) runs the plan and makes the contact sheet. It has two renderers:

| Mode | Renderer | Time | Use it |
|---|---|---|---|
| default | Rive CLI, headless | ~20 s, or 2–3 min with many fields | Once the graphic is confirmed, and after fixing what it found |
| `--engine` | VECTOR CG **test** engine, over its REST API | ~2 min | Sign-off: the contact sheet that goes to the user. Ask before running it |

**Run the plan only on a confirmed graphic,** meaning the user has approved the look and the animation, or said it's ready for testing. Don't run it after every iteration: while the design is still changing, each run is stale by the next change. Check iterations with `--verify`, `inspect` and captures of what changed ([testing.md](testing.md), steps 2–3). Once the full plan has run, a later small fix needs only the cases it could affect, then one final full run before hand-off.

```
python <skill-dir>/scripts/graphic_test.py <project dir>            # CLI  -> <project>/build/graphic_test/
python <skill-dir>/scripts/graphic_test.py <project dir> --engine   # engine -> <project>/build/graphic_test_engine/
```

**Engine mode:**
- **Setup:** it publishes the project from a copy, so the CLI must be signed in, and sends each `.riv` to the engine as its bytes (LOAD with `"data"`), so nothing lands in the graphics folder. An older engine without uploads gets copies in `graphics/test/`, removed at the end. An engine with `mcp.onAirLock` set is on air: the script exits before sending it anything. Don't work around that or reach the engine another way (SKILL.md, "Locked engines"): ask the user for a test engine.
- **Rendering:** for each step it does one LOAD and takes the graphic to air. Every case after that is an **UPDATE on air**:
  - every field and memory map key goes back to its default, then the case's values are applied (`PATCH /api/graphic/fields`, `PATCH /api/memory-map`);
  - triggers are fired on air;
  - one snapshot is taken per case.
- **Blank checks** use the engine's real alpha.
- **Clean-up:** at the end it unloads, and restores the memory map keys it touched. LOAD replaces whatever is loaded, so **never point it at an engine that is on air**.
- **Geometry:** the CLI still provides the plan, the text-box geometry and which steps each field shows at.

**Trigger map** (`--in-trigger X --out-trigger Y`). For a graphic that goes in and out on triggers instead of `onAir`, as memory-map-driven score graphics do (In/Out keys such as `Bout/in`, `Score/BUG_IN`):
- `X` and `Y` are memory map keys (`Bout/in`, fired with `PATCH /api/memory-map`) or bare names of triggers in the graphic's view model (fired with FIRE). Both must be triggers of the graphic, or the script stops and lists the ones it has.
- The CLI fires them where it would set `onAir`. The engine sends CONTINUE and then fires the In trigger (CONTINUE only moves the engine's own state, so later CONTINUEs still step), and fires the Out trigger and then OUT. The graphic should ignore `onAir`.
- They're saved in `test_plan.json` as `"transport": {"in": ..., "out": ...}`, so `--plan` reuses them, and both are left out of the field cases.
- Without the flags, a graphic with triggers named like in/out gets a hint printed at the start.

[`scripts/engine_check.py`](../scripts/engine_check.py) remains the quick transport check of a single published `.riv`: describe, LOAD, In, steps, an UPDATE, Out, second In and frame time.

`graphic_test.py` needs Pillow and fontTools (`python -m pip install pillow fonttools`). It exits 1 if anything failed.

## Contents

- [1. What is tested](#1-what-is-tested)
- [2. Tuning the plan](#2-tuning-the-plan)
- [3. The contact sheet](#3-the-contact-sheet)
- [4. Engine stage](#4-engine-stage)
- [5. Limits](#5-limits)

## 1. What is tested

### Transport states

| State | How it's reached | Pass when |
|---|---|---|
| Cued | LOAD, 30 frames | The frame is blank ([one exception](animation-patterns.md#a-full-screen-graphic-that-stays-up-from-load)) |
| In midway | `onAir=true`, half the `In` animation | Shown for review (INFO) |
| Step *n* settled | every step up to `stepCount`, settled | Something is on screen |
| Step *n* mid-change | 10 frames after `step=n` | Shown for review (INFO) |
| Out midway | `onAir=false`, half the `Out` animation | Shown for review (INFO) |
| Out | settled after the Out | The frame is blank |
| Second In | `onAir=true` again | Matches the first step 0 (under 0.5% of pixels differ) |

### Inputs

Every operator field and every memory map (global) field, except `onAir`, `step`, `stepCount` and `_`-prefixed fields. Each case sets one field, with every other field at its default. The CLI runs each case from a fresh load; the engine applies it as an UPDATE on air. Text fields are tested at each step where they show; the script finds these steps itself.

| Type | Cases |
|---|---|
| string | empty · very short (`J`) · long (34 characters) · very long (60) · wide (`WWW…`) · accented (`ÉMILIE NÚÑEZ-ØSTERGÅRD`) · lower case with descenders |
| number | 0, 1, 2, 3, 10, 99, 999, −1 (these also cover states driven by numbers, such as a round counter) |
| colour | black, white |
| enum | every value |
| boolean | true, false |
| trigger | fired, captured 3 frames later |

### All text together

Single-field cases can't show two fields running into each other, so every text field (strings, and numbers shown as text) is also set at once:

| Combination | Values |
|---|---|
| all very short | every string `J`, every number 0 |
| all default | the `Default` instance |
| all long / all very long / all wide | every string at that case; numbers 99 / 999 / 999 |
| all accents | every string accented; numbers 10 |
| random mix 1–6 | each field picks one of its own cases, seeded so a rerun is identical |

The combinations are written into `test_plan.json` (`combos`) so they can be edited or extended.

**How text is isolated.** To find one field's pixels, the script renders the same values again in a copy of the project where that field's text is painted fully transparent. The text still lays out, so a panel that hugs it (a layout) keeps its size, and the difference is exactly that field's glyphs. Blanking the field instead would shrink a hugging panel, and the panel's change would read as overrun. A second copy with *all* text transparent shows what the graphic itself covers for those values. It's used for "onto nothing", and to find the other texts where they actually sit in that layout for collisions.

To check a combination, the script renders it, then isolates each field's pixels this way. Each field is then checked for overrun and title safe, and every pair of fields is checked for touching. Combinations run at every step where text shows.

### Pass and fail rules for text

| Check | Result |
|---|---|
| Text draws outside its text box (fixed-size boxes, outlined in cyan on the sheet) by more than `overrun.overhangPx` (16), or onto nothing | **FAIL**: overrun |
| A glyph pokes just past its box but lands on the graphic (an italic `j`'s tail, a swash) | **WARN**: overhang |
| Text without a fixed box lands where the graphic has nothing behind it | **FAIL**: overrun |
| Text runs into another field's text | **FAIL**: collision |
| Text goes outside title safe (90% of frame) | **FAIL** |
| The font can't draw a standard English character in the value (printable ASCII, curly quotes, dashes, ellipsis) | **FAIL** |
| The font can't draw an accented or other non-English character in the value | **WARN** |
| A non-empty value draws nothing | **FAIL** |
| A field that never shows in the default state, but does once one of the graphic's triggers fires (a shot clock, an injury panel) | Tested with that trigger fired, noted "shows only once … fires" |
| A field that never shows, and no trigger shows it (hidden until another field turns it on) | **WARN**: fit not measured, check by eye. It's left out of the all-text combinations |
| Text fits but shrinks below 50% of its default size | **WARN**: check legibility |
| Colour, enum, boolean or trigger makes no visible change | **WARN** |
| A colour test value too close to the default to see (black on a near-black default) | INFO |
| A field (often a shared package global) that nothing in this graphic binds | INFO: not used, cases skipped |
| A panel that hugs its text leaves more space on one side than the other (more than `overrun.paddingTolerancePx`, 3) | **WARN**: padding |

Overrun is measured in a copy of the project with clipping and text truncation switched off. Text that a mask or a clipped box would hide still counts as overrun. On the sheet, the hidden part is tinted red over the real frame. In that copy only the text draws, in white: without its clips, a panel waiting behind a wipe would otherwise cover other text, and dark text would vanish against the backdrop.

### Engine compatibility

The RML is scanned for features the engine's immediate renderer draws differently (renderer contract §5.3):

| Found | Result |
|---|---|
| `LayerMask` | **FAIL**: the masked layer draws unmasked on air. Use a `ClippingShape` |
| `BitmapCache` (cache on) | **WARN**: check the engine snapshot |
| `Mesh` | **WARN**: nested artboards on meshes don't draw as authored |

The CLI's captures may look correct for all three, so engine-mode snapshots are the proof.

### Performance

**Engine mode.** After the cases, the graphic plays through once more with no snapshots taken. `/api/performance` (a half-second window) is sampled every 0.25 s through each phase:

| Phase | What happens |
|---|---|
| loaded, cued | LOAD with default data, off air |
| In | CONTINUE |
| on air, default data | holding on step 0 |
| step *n* change | each CONTINUE through the steps |
| all very long: the update lands | every text field changed to its very long value in one UPDATE: the frame that reshapes all the text |
| all very long: steady | holding with that data |
| trigger *x* | each trigger fired |
| Out | the last CONTINUE |
| LOAD | prepare-and-cue time of every LOAD in the run (INFO) |

| Rule | Result |
|---|---|
| A frame skipped in any phase | **FAIL**: visible on air |
| A frame's CPU or GPU time over the frame budget, nothing skipped | **WARN**: the engine absorbed it, but there's no headroom |
| Average CPU or GPU time over 50% of the budget | **WARN**: little room for anything else |

The thresholds are `performance.warnPct` and `failPct` in the plan. Figures depend on the engine build and the machine. **Sign off on a release engine** (a downloaded release, not a developer's Debug build or a pre-release's `-debug.zip` package). A Debug build's CPU times are several times higher, so a WARN there may disappear in a release. The GPU is named on the sheet.

**CLI mode.** `rive --bench=300` with default data and with all-very-long data gives headless render times on this machine (INFO, indicative only). It is the quick check while building; the engine numbers are the ones that count.

### Fonts

Every font bound to a text field is checked against Latin-1 and Latin Extended-A plus typographic quotes and dashes. The sheet's first page lists, for each font:

- **missing** characters, which render as nothing;
- characters **Rive draws without their accent**: glyphs built from a nested composite whose part is mirrored (a reflection). Nohemi's acute is a mirrored grave, so É Ú Á Ó Í Ý Ć Ń Ś Ź lose their accents in Rive (CLI 1.14.1). These are fine: plain nested composites (Montserrat's accents), nested 180° turns (Nohemi's quotes) and one-level mirrors (Nohemi's `)`).

A test value that uses a flagged character fails if the character is standard English, and warns otherwise (accents and other non-English letters). The fix is a different font, or a font build from the foundry with its composites flattened. Don't edit a licensed font yourself.

## 2. Tuning the plan

The first run writes `build/graphic_test/test_plan.json`. To tune it, copy it next to the project (for example `<name>.plan.json`, and add it to `exclude:` in `rive.yaml`), edit it and run with `--plan`.

- `fields[].cases`: replace the generic cases with the job's real extremes. Examples: the longest name on the entry list, a three-letter country code field limited to three characters, a score field that can't go past 99.
- `fields[].box: [x, y, w, h]`: the area a field's text must stay in, in output pixels. Use it when text has no fixed box but must stay inside a smaller panel than the whole graphic.
- `timing`: `inMidFrames` and `outMidFrames` default to half the `In`/`Out` animation, `settle` to 2 s.
- `overrun.shrinkWarn`: the legibility threshold (0.5).
- `overrun.overhangPx`: how far a glyph may poke out of its box onto the graphic and still be only a WARN (16).
- `overrun.paddingTolerancePx`: the allowed difference between left and right padding of a text-hugging panel (3). The padding check measures the panel edge and the ink at the middle of the text, at the default value, and runs only where the panel's width follows the text.

A WARN for a country code shrunk to 8% by a 60-character test string is expected. Either limit that field in the plan or accept it. An overrun never passes.

## 3. The contact sheet

`build/graphic_test/` holds:

| File | Contents |
|---|---|
| `contact_sheet.pdf` | Page 1: totals, overall verdict, what was tested, fonts, every FAIL and WARN. Then one tile per capture, grouped by state and field, with the value, the badge and the reason |
| `contact_sheet_N.png` | The same pages as images |
| `results.md`, `results.json` | Every case as a table, plus the text boxes found and the font report |
| `frames/` | Every capture at full size |
| `test_plan.json` | The plan that ran |

Hand the PDF back to the user with the verdict and the failures in a few lines. Look at the sheet yourself first: the script checks layout and fonts, not design.

## 4. Engine stage

After the plan passes, publish and run `engine_check.py`. It covers:

- the contract checks in `describe`;
- cued and Out fully transparent (alpha 0) in the real renderer;
- an on-air UPDATE;
- the second In;
- frame time.

It also tests what the CLI can't: memory map writes through `PATCH /api/memory-map`, and the engine's own font rendering.

## 5. Limits

- The CLI clears captures to `#1D1D1D`, so graphic pixels of exactly that colour count as "nothing behind".
- Text boxes are found by drawing over them, so a box partly hidden by a layer above it may measure smaller than it is. Set `box` in the plan if a correct value is reported as overrun.
- Panels sized to text by a layout aren't modelled. Text inside them is checked against the graphic as a whole.
- Steps a field never shows at are not tested for that field. A field that never shows is reported.
