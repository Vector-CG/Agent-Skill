# Workflow test log

Test of the RML + Rive CLI workflow against the VECTOR CG contract (v1.8), 11 Dec 2026. Rive CLI 1.14.1 on Windows 11; engine `VectorCG.exe` (debug build, 1080p59.94).

## Contents

- [The test graphic: templates/lower_third](#the-test-graphic-templateslower_third)
- [Results in the CLI runtime (headless captures)](#results-in-the-cli-runtime-headless-captures)
- [Results in the engine](#results-in-the-engine)
- [Also found](#also-found)
- [Second test: combat-sports score bug from a design image (tests/scorebug)](#second-test-combat-sports-score-bug-from-a-design-image-testsscorebug)
- [Third test: round trip through the Rive editor (tests/scorebug_roundtrip)](#third-test-round-trip-through-the-rive-editor-testsscorebug_roundtrip)
- [Fourth test: swapping in the package's logo and fonts (tests/scorebug)](#fourth-test-swapping-in-the-packages-logo-and-fonts-testsscorebug)
- [Fifth test: the graphics test plan and contact sheet](#fifth-test-the-graphics-test-plan-and-contact-sheet)
- [Sixth test: engine mode, all text together, accent rule](#sixth-test-engine-mode-all-text-together-accent-rule)
- [Seventh test: performance in the plan](#seventh-test-performance-in-the-plan)
- [Eighth test: uploads instead of copies](#eighth-test-uploads-instead-of-copies)
- [Ninth test: a memory-map-driven graphic](#ninth-test-a-memory-map-driven-graphic)
- [Tenth test: image fields (flags on the score bug)](#tenth-test-image-fields-flags-on-the-score-bug)
- [Eleventh test: the technique examples and the Sports Talk package (12/14)](#eleventh-test-the-technique-examples-and-the-sports-talk-package-1214)
- [Twelfth test: design_compare.py and equal_row (12/15)](#twelfth-test-design_comparepy-and-equal_row-1215)
- [Not yet tested](#not-yet-tested)

## The test graphic: `templates/lower_third`

A two-step lower third that uses every scalar part of the contract:

| Field | Type | Default | Tests |
|---|---|---|---|
| `onAir`, `step` | boolean, number | `false`, `0` | Transport |
| `stepCount` | number | `2` | Step 0 title, step 1 handle |
| `name`, `title`, `handle` | string | sample text | Bound text inside a nested component |
| `accentColor` | colour | `FFE63946` | One colour bound to three paints |
| `side` | enum `Side`: left, right | `left` | Placement variant on `Main`'s state machine |
| `flash` | trigger | | One-off layer |
| `Show/tag` | global string (memory map) | `LIVE` | Global view model |

Structure: as in `RIVE_GRAPHICS_GUIDE.md`. `Main` places the component artboard `Lower Third` (data context inherited). The component's state machine has layers `Main` (Hidden/In/Out), `Steps` and `Flash`. The In is a 40-frame clip-mask wipe plus a growing accent bar. The Out is the In backwards.

## Results in the CLI runtime (headless captures)

| Check | Result |
|---|---|
| `--verify`, `inspect` problems | Clean (after giving the artboards positions) |
| Cued (`--advance=30`) | Nothing drawn: probes return the backdrop |
| `onAir=true`, +15 frames | Wipe partway, as designed |
| `onAir=true`, +1 s | Full step 0 look; every bound text shows its view model value, not its literal |
| `step=1` | Title crossfades to handle |
| `side=right`, `name`, `accentColor` | Moves right, new name and colour |
| `onAir=false`, +1 s | Nothing drawn |
| `flash=true` | Panel lightens (probe `FF101723` → `FF9FA2A7` 5 frames later) |
| Global `Show/tag` | Shows the global's `Default` value (`LIVE`) |

**Confirmed:** absolute bind paths into the main view model resolve inside a nested component artboard that inherits `Main`'s data context. This is what makes the guide's structure possible without the editor's relative binds.

**Found:** Montserrat (a variable font) renders at Thin until a `wght` axis is set. The CLI docs warn about this.

## Results in the engine

Published with `rive <dir> --publish`, signed in and counted against the paid "CG Graphics" workspace. With no scripts the CLI writes an unsigned `.riv`, byte-for-byte the size of the local build, with **no watermark** (checked in the snapshots).

`engine_check.py` passed every check. `describe` listed all six fields with the right types (enum `side`, trigger `flash`), plus the memory map key `Show/tag`, with no warnings. Cued and Out are fully transparent. Step 0 and step 1 render as in the CLI, and the second In is byte-identical to the first. CPU 0.8 ms and GPU 0.7 ms per frame.

**Confirmed in the engine's pinned runtime:** files built by Rive CLI 1.14.1 load and play. Absolute binds resolve through the nested placement, and the global binds too.

## Also found

- `graphics/test/lower_third_name.riv` in the engine's graphics folder covers the whole frame while cued (`engine_check.py`: cued and out 100% alpha). Its `Main` artboard still has the design draft's backdrop photo, and `describe` and LOAD report no warning about it.
- `engine_check.py` passes `graphics/test/videobox.riv`. Its second In differs by pixels because the graphic loops, which is why the script compares coverage rather than bytes.

## Second test: combat-sports score bug from a design image (`tests/scorebug`)

Built only from a 1920×1080 design frame, with no source assets. Two lines across the top (names with countries, logo), a middle row (scores in team-colour chevrons, clock, three round pills) and a weight-class bar. It took about 15 minutes of agent time and three render passes.

| Data | Where | Tests |
|---|---|---|
| `leftName`, `leftCountry`, `rightName`, `rightCountry`, `title` | Operator fields | Fixed boxes with `fitFontSize` |
| `leftColor`, `rightColor` | Operator fields | Each binds the stripe and the score panel |
| `Bout/clock` | Global (memory map), string | |
| `Bout/leftScore`, `Bout/rightScore` | Global, number | `DataConverterToString` into text |
| `Bout/round` | Global, number | A `Round` layer of 4 colour-pose states on conditions over the global |

Results in the CLI runtime: compiles with no problems on the first pass. Cued and Out are empty at three probe points. The In opens from the centre and then the logo pops in. On air it matches the design's layout. A long name (`KOWALCZYK-WISNIEWSKA`) shrinks to fit and a short one stays at full size. `leftColor` recolours both of its shapes. Rounds 0 / 1 / 2 / 3 light 0 / 1 / 2 / 3 pills (probed).

Gaps it exposed:

| Gap | Effect | Fix |
|---|---|---|
| No package fonts | Archivo Black, Oswald and Russo One (OFL, from Google Fonts) stand in; names and clock are wider than the design | Supply the show's fonts |
| No logo artwork | The first pass redrew the logo mark without the star in the "A" | **Fixed:** the supplied `logo.svg` went through `rive svg --fragment` and its shapes were pasted in, recoloured white and scaled. The SVG's `clip-path` came through as a `ClippingShape` pointing at a node outside the pasted part, which builds clean and silently breaks the render. Delete such clips |
| `--data` can't set globals | Clock, scores and round can't be driven in one CLI run | Edit the `Default` value per capture; test for real in the engine |
| `fitFontSize` sizes against the box | The first pass rendered the scores and clock about 35% small | Rule added to contract-rules.md |
| The image has no motion | The In (centre wipe plus logo pop) is invented | Get a motion reference or a designer's timing |
| Engine | | **Passed.** `engine_check.py` (with an on-air UPDATE to a long name and a green `leftColor`) passed every check. `describe` lists the seven fields and the four `Bout/*` keys. On air, one `PATCH /api/memory-map` (`clock 04:12, round 3, leftScore 10, rightScore 7`) updated all of them in one frame, including a two-digit score. A wrong type (`"Bout/round":"three"`) is skipped and reported, and the picture keeps its last value |

## Third test: round trip through the Rive editor (`tests/scorebug_roundtrip`)

A copy of the score bug, with the Rive desktop app (1.9.1088) and its MCP driven directly over JSON-RPC:

| Step | Result |
|---|---|
| `rive push --project=<Personal Files> --yes` | New cloud file 2791577: 442 objects created. Ids written into every RML element |
| Open in the editor | `rive open` opened the web editor in Chrome; the user opened it in the desktop app instead |
| Editor MCP inspection | `validate_structure` reports no violations. Both artboards, both view models, the `Default` instance with every value, every keyframe and its easing |
| Editor edits (MCP) | Clock panel fill → `#FFEDEEF2`; the In's wipe keyframe moved from frame 24 to 30. No stray keys |
| `rive pull --yes` | Both edits arrived as one-attribute changes. The rest of the diff is noise: formatting, default-valued attributes omitted, float32 rounding, font family names, font files renamed |
| Rebuild | Clean. `--compare` against the original render: only the clock panel differs (4.5% of pixels). A probe at frame 12 confirms the slower wipe |
| Engine | `engine_check.py` passes; the second In is byte-identical |
| Editor makes a bind **relative** (`modifyDataBind isRelative`) and pull | Comes back as `nameBased="true"`. It builds, `--data=title=…` drives it, and in the engine LOAD and on-air UPDATE both change the title |

`capture_artboard` in the editor shows the authored literals (`LNAME-LITERAL`, `9`), not data, so a file handed to a designer should carry realistic literals.

## Fourth test: swapping in the package's logo and fonts (`tests/scorebug`)

The package supplied `logo.png` (512×512, white on transparent) plus `WinnerSans-NarrowExtraBold.otf`, `WinnerSans-NarrowMedium.otf` and `Nohemi-VF.ttf` (variable, `wght` 100–900). These replaced the drawn logo and the OFL stand-in fonts.

| Change | Result |
|---|---|
| Logo: drawn star, stripes and SVG wordmark → `<ImageAsset file="logo.png">` with an `<Image assetId>` in the existing `Logo` node | One element instead of about 100 lines. The In's logo pop still works because it keys the parent node. Renders in the CLI and the engine |
| Fonts: three `FontAsset` lines changed (`.otf` works as well as `.ttf`) | Compiled clean on the first try |
| Countries no longer use Oswald with a `wght` axis | Removed the axis: Winner Sans Medium is a static font |
| Font roles | I guessed Winner Sans ExtraBold for the names and Nohemi (`wght 700`; variable fonts default to their lightest weight) for the title. The client corrected it: names and title share **Nohemi Bold**; Winner Sans ExtraBold stays on scores and clock, Winner Sans Medium on countries. Confirm font roles with the client rather than inferring them from a screenshot |
| **Re-tuning** | Winner Sans has a much taller cap height than Russo One: at the same `fontSize` the scores overflowed their panels. Scores 330 → 220 (box 290 tall), clock 176 → 160, logo scale tuned by eye. Swapping fonts always needs a fresh look at a capture |
| Checks | Cued is blank (probe). A long name and a long title shrink to fit. Engine check passes: cued and Out blank, on-air UPDATE works, two-digit scores from the memory map fit. About 2 ms CPU per frame |

The old fonts go in `exclude:` in `rive.yaml`; undeclared files would otherwise be swept in as blob assets. Winner Sans is a commercial font: embedding it in the `.riv` redistributes it, so the licence must allow embedding.

## Fifth test: the graphics test plan and contact sheet

`scripts/graphic_test.py` runs [test-plan.md](test-plan.md) through the CLI's `--commands` mode: one build, a `reload` between cases, about 20 s per graphic.

| Graphic | Result | What it found |
|---|---|---|
| `tests/scorebug` | 3 FAIL, 15 WARN | **Nohemi drops the acute** on É and Ú in names and title (it does have the glyphs). Long, very long and wide strings shrink to 8–31% (WARN). No overrun: every text box is fixed with `fitFontSize` |
| `templates/lower_third` | 16 FAIL | Long names **overrun the fixed-width panel**: the panel clips them, so the end of the name is silently cut off. They also **collide with the LIVE tag**, even the 22-character accented name. A long tag runs into the name. A very long title or handle overruns |

How the checks were made sound:

- Text boxes are measured by rendering a copy with a coloured rectangle over every fixed-size bound text box. The boxes found matched the RML exactly.
- The first version passed the lower third's long names, because clipping hid the overrun. Measuring in a copy with `ClippingShape`s removed and truncation off fixed it.
- The first font rule ("nested composite") also flagged Montserrat, which renders fine. Rendering test characters narrowed it to a nested composite with a mirrored part: transform determinant below 0. Nohemi's quotes are nested 180° turns and render fine.
- `--data=globals/…` sets globals. The skill's earlier note that it can't was wrong.
- On Windows, command-line `--data` turns accented letters into missing-glyph boxes; `--commands` files don't.

## Sixth test: engine mode, all text together, accent rule

| Change | Result |
|---|---|
| `graphic_test.py --engine` renders every state and case in the VECTOR CG test engine | Score bug and lower third give **exactly the same verdicts as the CLI** (0/21/61/6 and 31/0/40/8), and the same shrink percentages, so text layout matches. The engine also drops Nohemi's acute (É → E). Engine colours are a shade lighter than the CLI's |
| Cases as UPDATEs on air (one LOAD and one take per step) instead of a LOAD and In per case | Score bug 269 s → 123 s, even with the combinations added. Verdicts unchanged |
| All text together: 6 fixed combinations and 6 seeded random mixes, per-field pixels isolated by blanking each field in turn | Score bug: no collisions. Lower third: 15 combinations fail. Even an accented name with a one-letter tag runs into the LIVE corner |
| Non-English glyph problems are a WARN; standard English ones stay a FAIL | Score bug's 3 accent FAILs became WARNs. A collision or overrun is still a FAIL whatever the accent rule says |

## Seventh test: performance in the plan

On the user's Debug engine (RTX A6000):

| Graphic | Steady on air | Worst-case update | LOAD |
|---|---|---|---|
| Score bug | 2.8 ms CPU, 0.8 ms GPU | **WARN**: the frame where all nine fit-to-box texts change to very long values takes 24–30 ms CPU, every time (3 repeats). Steady with that data: 5.6 ms. One of the first runs skipped a frame; the repeats absorbed it | 123 ms |
| Lower third | 1.2 ms CPU, 0.7 ms GPU | 11 ms peak: PASS | 45 ms |

The spike is likely the text re-fitting (`fitFontSize` shapes each text at several sizes); that is an inference, not profiled. It needs re-measuring on a Release engine build, which isn't compiled on this machine.

## Eighth test: uploads instead of copies

The engine's LOAD and DESCRIBE now take a graphic as its bytes (`"data"`, base64, with `"name"`), held in memory as `upload:<name>`, and the guide says drafts no longer go in the graphics folder. Both scripts now upload, falling back to a copy in `graphics/test/` when the engine answers `POST /api/graphic/describe` with 404/405 (an older build); a new engine answers an empty body with 400. Both also stop if `/api/status` shows `app.mcp.onAirLock`.

- `engine_check.py` on the score bug: PASS, shown as `upload:scorebug.riv`. Nothing was added to `graphics/test/`.
- `graphic_test.py --engine` on the score bug: 0 FAIL, 22 WARN, 67 PASS, 7 INFO in 131 s, the same verdicts as the copy-based run. Uploads aren't shader-warmed, but no frame was skipped (the performance phases run after the graphic has already played). LOAD median 141 ms (123 ms from a file).
- The engine was left empty with the memory map clear.

## Ninth test: a memory-map-driven graphic

The combat-sports score bug (`tests/scorebug/`) was converted so the memory map drives it entirely. All values are in the global `Bout`, and In/Out fire on the triggers `Bout/in` and `Bout/out`. The contract view model keeps only `onAir`/`step`/`stepCount`.

- **CLI:** the graphic is blank at load, and `onAir=true` changes nothing. The In plays on `Bout/in`, updates apply on air, `Bout/out` leaves it blank, and a second In works.
- **Engine (REST):**
  - `describe` reports the contract met, `fields: []` and 13 memory map keys.
  - CONTINUE shows nothing, and `PATCH /memory-map {"Bout/in":true}` shows the graphic.
  - The update applies, `Bout/out` returns alpha 0 and a second In works.
  - The triggers aren't stored in the memory map.
- **Trigger map:**
  - `engine_check.py --in-trigger Bout/in --out-trigger Bout/out` passes and restores the map.
  - `graphic_test.py` with the same flags (CLI) gives 0 FAIL, and every transport check passes.
  - Without the flags, `graphic_test.py` prints a hint naming the in/out triggers. A misspelt trigger stops it with the list of real ones.


## Tenth test: image fields (flags on the score bug)

The combat-sports score bug's flags are image fields `leftFlag` / `rightFlag` on the graphic's own view model (`ScoreBug`), not on the global `Bout`. At the time (12/11) the engine's memory map didn't write images. **Update 12/14:** contract 1.9 does: an image property of a global is set with `PATCH /api/memory-map {"<VM>/<prop>": {"image": ...}}`, verified on the Sports Talk package.

- **Build:** each flag is an `ImageAsset` embedded as the default (432×216, cover-cropped like Viz). It is drawn by an `Image` with `assetId` set to that default and `<DataBindContext sourcePathIds="1:1-1:13" propertyKey="206"/>`. The `Default` instance holds `ViewModelInstanceAssetImage propertyValue="<asset id>"`.
- **Engine:** `describe` lists `leftFlag` and `rightFlag` as type `image`. `PATCH /graphic/fields {"rightFlag": "data:image/png;base64,..."}` swapped the right flag on the next In. So the binding reaches an `Image` inside a nested artboard (a placement with a nested state machine) from the root's view model.
- **Size:** a bare `Image` draws the asset at its own pixel size, with no fit, so here a replacement must be 432×216. **Update 12/14:** an `Image` with `fit="contain"` and a `fill`/`fill` participant inside a fixed `LayoutComponent` fits any size, verified in the engine with a replacement of another aspect ratio (Sports Talk). See [layout-recipes.md](layout-recipes.md).


## Eleventh test: the technique examples and the Sports Talk package (12/14)

The layout and data techniques found while building the Sports Talk package (`tests/sports_talk`) were rebuilt as minimal examples in [`examples/`](../examples/README.md), one technique each, on grey shapes.

- **CLI:** all 14 build clean, and each was rendered with the field values in its header comment. Measured with `--data-dump`:
  - Formulas use normal precedence (`input + 3 * 4` is `input + 12`).
  - A register clamps negatives to 0 and keeps fractions.
  - `ToNumber` of `"-5.5"`, `"abc"` and `""` gives 0; `" 7"` gives 7.
  - `ToString` prints `2.000000` unless `round="true"`.
  - An enum default is the `DataEnumValue`'s id.
- **Engine (contract 1.10, REST uploads):** all 14 load with no warnings and draw as in the CLI, for every field case:
  - images sent as data URIs to an image field, and to a global through `PATCH /api/memory-map`;
  - a list replaced on air (5 slots; 3 rows flagged counted as 3);
  - steps through a list with `stepCount` computed as 3.
- **Memory map images:** `{"image": ""}` empties the slot; it doesn't bring back the embedded default. `null` removes the key, and a loaded graphic keeps what it showed.
- **engine_check.py:**
  - `--update` with a fourth headline raised `stepCount` from 3 to 4 on air, and the new step played before the Out.
  - `--layer 6 --with up_next@4 --memory-map '{"Brand/accent":"#FF3366"}'` passed, showing both graphics with the new accent; the map was empty again afterwards.
  - Its text check failed, as it should, a copy of `hug_panel` with a referenced font, whose text the engine doesn't draw.

## Twelfth test: design_compare.py and equal_row (12/15)

- **Known offsets:** a design with five cards on a noisy background, against a render on the CLI's dark backdrop with cards moved by +7, −18/+12 and −5 px and one 9 px too wide. `compare` reported every offset exactly, and the untouched card as 0. A card moved 40 px, past the 24 px search range, came back "unclear", not as a number.
- **A real mock-up** (2752×1536, a five-card lineup in a venue): `edges` put the five name plates' left edges 305 to 311 px apart. One equal step between the outer two fits the others within 3 px.
- **`equal_row` in the CLI:** edges measured at exactly 288 px cards and 40 px gaps. Changing the row's width and gap, and turning it into a column, kept the spacing equal. With plain `NestedArtboard`s all five cards landed on the first.
- **A real insert** (1672×941, a player with a column of stats): five stat rows, each within 2 px of an equal slot. The line of small stats below has items of different widths, with 35 to 47 px either side of its dividers, so it is an equal-gap row.
- **Content-width instances (CLI):** `equal_row` with `hug` in place of `fill` kept 40 px between every pair with labels of different lengths.
- **A full-frame design with 3D elements** (2752×1536, a head-to-head with five stat rows): the rows start 117 to 120 px apart, so they are equal, but widen from 710 to 729 px down the frame, which is the render's camera and not copied.
- **A mirrored pair (CLI):** a component with converging sides, placed twice with `scaleX="-1"` on the second, drew as an exact mirror pair, with rotated text outside it still readable.
- **Slanted pictures and text (CLI):** an image on an 8 × 8 mesh drew in clean perspective; on a 4-corner mesh it kinked along the diagonal. A 16:9 image on a 3:4 mesh was stretched to fit. Two nested nodes (rotation and unequal scale, then rotation) slanted an image and text exactly.
- **Engine (remote test engine, REST uploads):**
  - The slanted images and text loaded with no warnings and drew with the CLI's geometry. A bound image on the 8 × 8 mesh was swapped on air, and stretched to the mesh as expected. About 0.9 ms CPU and 2.4 ms GPU a frame.
  - `equal_row`: `card2/photo` and `card4/label` changed on air, each on its own card only.
  - Greys came back lighter than in the CLI (`3A` as `44`, `5A` as `63`), for fills and images alike. That is the snapshot's BT.1886 output encoding.
- **Faux 3D text (CLI and engine):** a stack of bound `Text` copies (gradient face with a light stroke, eight offset copies, a feathered shadow) kept its look when the name changed on air. With `fitFontSize`, a long name shrank but its gradient didn't, and the metal look washed out; scaling the stack from the text's `computedWidth` kept it right from 2 to 34 characters ([`faux_3d_text`](../examples/faux_3d_text/main.rml)).
- **`cutout_in_frame` and `stat_line` (CLI and engine):** loaded with no warnings and updated on air. `stat_line` runs off its area with very long text, because it has no width cap (its header says so).
- **`head_to_head` (CLI and engine):** photos and names slant with their frames, and each update changed only its own side. Its stats list, measured:
  - 1 to 7 lines are centred exactly; 8 and 10, or 7 with drop lines, are scaled to fit the 720 px area.
  - A drop line opened on air moved every stat below it down 44 px and none above it; closing it moved them back. The first version centred the whole stack, so a drop line also pushed the stats above it up: hence the spacer capped from the list's length.
  - Highlights on one value and on the whole line, and lists of 5, 7 and 3 stats, sent on air with `PATCH /api/graphic/fields`.
- **GPU time compared back to back (three rounds):** `equal_row` 5.2 ms, `faux_3d_text` 5.4 ms, `stat_line` 4.2 ms. Compare figures only within one session: the slanted test above measured 2.4 ms in an earlier one.
- **Two script faults found with nested fields, both fixed:** `engine_check.py --update` sent `card2/photo` to the memory map, because of its `/`; `graphic_test.py` left fields of nested view models out of the plan without saying so, so their text was never tested.
- **Images per instance (CLI):** a hidden `Image` relaying a flat field into the component (206 forward, 206 with `direction="true"`) drew nothing, while an image held in each card's own nested view model drew correctly, so `equal_row` uses `card1/photo`.

## Not yet tested

`design_compare.py` through a whole build from a design image.

Interlaced output, and a new bind *created* in the editor (rather than an existing one switched to relative).
