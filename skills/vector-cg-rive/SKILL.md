---
name: vector-cg-rive
description: Build, check and hand off broadcast graphics for the VECTOR CG engine as Rive files written in RML with the Rive CLI, no Rive editor needed. Use when asked to create or change a CG graphic, lower third, bug, ticker, scoreboard, topic bar or any .riv for VECTOR CG / Rive-CG; to convert a design into a contract graphic; or to test a .riv against the engine (LOAD / CONTINUE / OUT, fields, memory map, triggers).
---

# VECTOR CG graphics with the Rive CLI

You write the graphic as RML (Rive's XML markup), compile it with the `rive` CLI, rehearse the CG transport headlessly, then prove it in a running VECTOR CG test engine. The engine plays any file that meets the **renderer contract** with LOAD / CONTINUE / OUT and needs no graphic-specific code.

The authoritative docs are in the engine repo (`Rive-CG/docs/`): `RENDERER_CONTRACT.md` (what a file must contain), `RIVE_GRAPHICS_GUIDE.md` (how graphics are structured) and `CONTROL_API.md` (REST and MCP). Read the contract before your first graphic. For RML itself, use the CLI's own reference rather than memory: `rive docs <topic>`, `rive schema <Type>`, `rive docs gotchas` (`rive docs --search <text>` greps every topic).

**Searching Rive's website.** For anything the CLI docs don't cover (editor features, runtime APIs, concepts such as data binding or layouts), search rive.app's docs through its agent search API rather than crawling pages:

```
GET https://rive.app/docs/.well-known/search?q=<keywords or a natural-language question, URL-encoded>
```

It returns ranked results as Markdown, each with its `Source:` URL. Fetch a source page only if the excerpt isn't enough. Much of the site is about the editor and the app runtimes (Android, iOS, web), so check that a result applies to RML and the C++ runtime the engine uses before relying on it. Search with generic Rive terms, never the user's names, project or show details. (Endpoint published by rive.app per [Cloudflare AI Search for agents](https://developers.cloudflare.com/ai-search/how-to/search-for-agents/).)

## Before you start

- `rive --version` (installed in `~/.rive/bin`; on Windows add it to `PATH` for the shell if needed). `rive doctor` checks the install. If the CLI isn't there, see **Installing the Rive CLI** below.
- **A `.riv` needs a signed-in CLI.** Signed out, `--verify`, `inspect` and `--screenshot` all work, but nothing is written to disk. The user runs `rive login` once (it opens a browser). Then `rive <dir> --publish` writes `build/<name>.riv`.
- **Workspace and watermark:** `--publish` asks which workspace to count against when the account has several. Ask the user which one, then set it with `rive workspace <id>` (it's remembered). A workspace below the Cadet plan adds a Rive watermark. A watermarked file must never go to air, so check the first engine snapshot. A file without scripts publishes unsigned, the same size as the local build.
- On Windows the installer's `PATH` change only reaches new terminals (VS Code keeps the PATH it started with). Until then, use `& "$env:USERPROFILE\.rive\bin\rive.exe"`.
- The engine (`VectorCG.exe`) must be a **test engine**, never one on air: LOAD replaces whatever is loaded. See **Locked engines** below.
- **Don't put drafts in the engine's graphics folder.** The scripts send the `.riv` as its bytes (`POST /api/graphic/load` and `/api/graphic/describe` with `"data"` base64 and `"name"`); the engine keeps them in memory only, as `upload:<name>`. Uploads aren't shader-warmed, so their first frames may hitch. Only an older engine without uploads gets a copy in `graphics/test/`.

## Installing the Rive CLI

Look for it first: `rive --version`, then `~/.rive/bin/rive` (`%USERPROFILE%\.rive\bin\rive.exe` on Windows), since a fresh install may not be on this shell's `PATH` yet. If it isn't installed, **ask the user before installing**, because the installer downloads and runs a script from Rive. Then use Rive's official installer (from `rive docs getting-started`):

| Platform | Command |
|---|---|
| Windows x64 (PowerShell) | `irm https://releases.rive.app/cli/install.ps1 \| iex` |
| macOS (Apple Silicon) / Linux x64 | `curl -fsSL https://releases.rive.app/cli/install.sh \| sh` |

- **Windows:** use the PowerShell installer, even from Git Bash, where `install.sh` stops and points to `install.ps1`. The installer adds `%USERPROFILE%\.rive\bin` to the user `PATH` and to the current session. Other terminals, and VS Code until it restarts, keep their old `PATH`, so call the CLI by its full path there.
- **macOS / Linux:** the installer prints an `export PATH=...` line if `~/.rive/bin` isn't on `PATH`. Add it to the shell profile.
- **Platforms:** releases ship only for Windows x64, macOS on Apple Silicon and Linux x64.
- **After installing:** run `rive --version` and `rive doctor`. The user then runs `rive login` themselves, because it opens a browser to approve. Without it, nothing is written to disk.
- **Updates:** `rive update` installs the latest release. A build below the required minimum exits with code 8 until it's updated.

## Locked engines: do not touch

An engine that is on air has `mcp.onAirLock` set in its config. It shows as `app.mcp.onAirLock: true` in `GET /api/status`, and its MCP server refuses every tool call with a message saying the engine is on air.

**A locked engine is off limits. Stop and tell the user.** Never work around the lock:

- Don't use the REST API (`/api/...`), the console, UDP memory map datagrams or any other route to reach it. The lock only blocks the MCP, but it marks the whole engine as on air: the REST API still works only so the operators' own tools keep running.
- Don't edit its config, restart it, or stop it to clear the lock.
- Don't change `engine_check.py` or `graphic_test.py` to skip their lock check, and don't call the engine by hand in their place.
- Don't send it even read-only requests beyond the status check that found the lock.

Both engine scripts read `/api/status` first and exit before sending anything if the lock is set. If they refuse, or an MCP tool answers that the engine is locked, ask the user for a test engine (or permission to start one), and do the rest of the work with the CLI meanwhile. Only the user can decide an engine is safe to use, by turning the lock off themselves.

## Workflow

1. **Start from the template.** Copy `templates/lower_third/` to a new project folder, rename `name:` in `rive.yaml`, and keep its skeleton: `Main` artboard + `Main` state machine (placement), a component artboard with layers `Main` (Hidden/In/Out) and `Steps`, a view model with instance `Default`. Change the art, fields and timelines. Read [references/rml-contract-recipes.md](references/rml-contract-recipes.md) for each contract construct.
   - An editor-made design (`.rev`) can be brought in with `rive create <dir> --from-rev=<file.rev>`. Its binds are name-based (relative); check they still drive something before building on them (`rive docs gotchas`, "Bind paths you author here are absolute").
2. **Compile and inspect** after every edit:
   ```
   rive <dir> --verify
   rive inspect <dir> --summary        # "problems" must be empty
   ```
3. **Rehearse the transport headlessly.** `--data` sets view model properties by name, `--advance` steps time and `--probe` reads a pixel. This is the engine's CONTINUE/OUT done by hand:
   ```
   rive <dir> --screenshot=shots/cued.png  --advance=30                                   # must show only the backdrop
   rive <dir> --screenshot=shots/in.png    --data=onAir=true --advance=15                 # In partway
   rive <dir> --screenshot=shots/step0.png --data=onAir=true --advance=1s
   rive <dir> --screenshot=shots/step1.png --data=onAir=true --advance=1s --data=step=1 --advance=30
   rive <dir> --screenshot=shots/out.png   --data=onAir=true --advance=1s --data=onAir=false --advance=1s
   rive <dir> --screenshot=shots/x.png     --data=onAir=true --advance=1s --data=flash=true --advance=5 --probe=600,900
   ```
   Look at every PNG (`--scale=0.5` keeps them small). Captures are over an opaque backdrop (`FF1D1D1D`); a probe returning that colour means nothing is drawn there. Probe the cued and Out frames at points where the graphic would be.
   Literal probe: give every bound text run an unmistakable authored literal (`NAME-LITERAL`). If it ever shows in a capture, that bind is inert.
4. **Run the test plan** ([references/test-plan.md](references/test-plan.md)). It covers every transport state, and every field and memory map field with empty, very short, very long, wide and accented values, numbers, colours, enums and triggers. It also checks text overrun, collisions and font coverage:
   ```
   python scripts/graphic_test.py <dir>            # Rive CLI, ~20 s; needs: python -m pip install pillow fonttools
   python scripts/graphic_test.py <dir> --engine   # the same plan in the VECTOR CG test engine, ~2 min
   ```
   **Trigger map.** A graphic driven entirely from the memory map ([see below](#memory-map-driven-graphics-inout-on-triggers); score graphics such as the UFC scoreboard and the RAF score bug) goes in and out on triggers, not `onAir`. Tell both scripts which ones: `--in-trigger Bout/in --out-trigger Bout/out` (a memory map key, or a bare name for a trigger in the graphic's own view model). Without it the transport checks report the graphic never appearing; `graphic_test.py` prints a hint when it sees triggers named like in/out. The pair is saved in `test_plan.json` as `"transport"`.
   The plan also sets every text field at once (all long, all very long, random mixes) to catch fields running into each other. In the engine it also measures CPU and GPU frame time and skipped frames in each phase: In, on air, steps, the worst-case update, triggers and Out. A skipped frame is a FAIL. Any overrun or collision is a FAIL. An accent the font can't draw is a WARN; a standard English character it can't draw is a FAIL. The script exits 1 on a failure. Iterate with the CLI until it passes. Then run `--engine` on a test engine and look at `build/graphic_test_engine/contact_sheet.pdf` yourself: that PDF is what goes back to the user.
5. **Publish** the `.riv`: `rive <dir> --publish` (signed in). Output: `<dir>/build/<name>.riv`.
6. **Prove it in the engine** with [scripts/engine_check.py](scripts/engine_check.py) (standard-library Python):
   ```
   python scripts/engine_check.py <dir>/build/<name>.riv --fields '{"name":"JORDAN LEE"}' --update '{"name":"A MUCH LONGER NAME HERE"}'
   python scripts/engine_check.py <dir>/build/<name>.riv --in-trigger Bout/in --out-trigger Bout/out --update '{"Bout/leftName":"WOJCIECHOWSKA"}'
   ```
   `--update` keys with a `/` are memory map keys (restored afterwards); the rest are fields.
   It sends the file to the engine as bytes (nothing is copied into the graphics folder), runs `describe` (contract checks, fields, memory map keys), LOADs, snapshots cued / In midway / every step / Out / the second In, checks cued and Out are fully transparent (alpha 0) and steps show something, then unloads. PNGs and `report.json` go to `<dir>/build/engine_check/`. **Open the step PNGs and look at them**: the script checks transparency, not design.
   Also test by hand what the script doesn't: memory map keys (`PATCH /api/memory-map {"Show/tag":"REPLAY"}`), triggers (`POST /api/graphic/fire {"field":"flash"}`), every enum option, empty and very long strings. With the engine's MCP server (`http://127.0.0.1:8080/mcp`) the same is `describe_graphic`, `load_graphic`, `continue_graphic`, `set_fields`, `fire_trigger`, `snapshot` (use `count`/`intervalMs` to see an In).
7. **Hand-off.** Run the checklist in `RIVE_GRAPHICS_GUIDE.md` §8. Give the user the contact sheet, the verdict and any failures or warnings.

## Memory-map-driven graphics (In/Out on triggers)

Most graphics follow the operator contract: fields in the main view model, In and Out on `onAir` (CONTINUE/OUT), steps on `step`. Some, usually score graphics fed by a data system (the UFC scoreboard, the RAF score bug in `tests/raf_scorebug/`), are driven **entirely from the memory map** instead. That is a legitimate setup, not a mistake to fix. Build it only when the user asks for it, or the graphic will be fed by a scoring or data system rather than an operator.

- **Keep the contract view model.** `Main` still needs a view model with `onAir`, `step` and `stepCount` and a `Default` instance (the engine checks for them), but they drive nothing. No operator fields: `describe` lists `fields: []`.
- **Every value in one global view model** (`Bout`, `Score`): names, scores, clock, colours, round. The keys are `Bout/leftName` and so on.
- **In and Out are triggers in that global** (`Bout/in`, `Bout/out`). The component's `Main` layer goes Hidden → In on the in trigger, In → Out on the out trigger, Out → In on the in trigger, and Out → Hidden on exit time 100%. Leave exit time off In → Out so an Out sent during the In isn't dropped. Recipe: [rml-contract-recipes.md](references/rml-contract-recipes.md#memory-map-driven-inout).
- **What changes on air:**
  - The operator's CONTINUE and OUT show nothing. They only set the engine's on-air state; OUT still clears the output.
  - Triggers are never stored or replayed. After a LOAD, RELOAD or resync the graphic is hidden until the control system fires `in` again.
  - Values persist in the memory map and apply whether the graphic is in or out, so the data system can fill it before firing `in`.
- **Test it with a trigger map:** `--in-trigger Bout/in --out-trigger Bout/out` on both scripts (step 4). In the CLI, fire with `--commands` lines `data globals/Bout/in=true`. On the engine, `PATCH /api/memory-map {"Bout/in":true}`.
- A layer that should animate only while the graphic is up (a ticking element, a looping sheen) can read a hidden `_live` boolean in the global that the In and Out timelines set. The UFC graphic does this with `_bugLive`.

## Round trip with the Rive editor (verified)

Designers work in the editor and the agent works in RML, on the same file:

1. **Before handing over, set realistic authored text.** The editor's canvas and `capture_artboard` show the setup pose without data, so literal probes (`NAME-LITERAL`) are what the designer sees. Switch them to the `Default` values once the binds are proven.
2. **Commit the project to git**, then `rive push <dir> --project=<id> --yes --name="<label>"`. Ask the user which project. The first push creates a new file and records `push.fileId` in `rive.yaml`. It also writes an `id` into every RML element, so commit again after it.
3. **The user opens the file in the Rive desktop app.** `rive open <fileId>` opens the web editor in the browser instead. Check it's the active tab with the editor MCP's `session_info` before any edit.
4. **The editor's MCP** (`http://127.0.0.1:9791/mcp`, registered in the engine repo's `.mcp.json`) can inspect and edit the file: `validate_structure`, `list_artboards`, `viewmodel_editor` (`listViewModels`, `listDataBinds`, `modifyDataBind`), `find_objects`, `query_objects`, `set_property_values` (a `propertyValues` map), and `animation_editor` (`queryKeyFrames`, `modifyKeyFrames`). Keyframes move only through `modifyKeyFrames` `change`. After any write, `queryKeyFrames` to check no stray keys appeared.
5. **`rive pull <dir> --yes`** brings the editor's version back, file by file, with stable ids. `git diff` shows the real changes. Expect noise, not losses:
   - comments and blank lines are gone;
   - attributes at their default values are omitted;
   - numbers come back as float32 (`-2.44825` → `-2.4482501`);
   - text styles gain `familyName`/`styleName`;
   - font files are re-downloaded under their asset names (`Archivo Black.ttf`), and pull lists the old ones as "not in the remote file". Delete those.
6. **Rebuild and prove it:** `--verify`, `inspect`, `--screenshot --compare=<render from before>` (only the edited areas should differ), `--publish`, `engine_check.py`.

**Relative binds survive.** A bind the designer makes relative comes back as `nameBased="true"` with its id path intact. It builds, renders under `--data`, and plays and updates in the engine (tested on CLI 1.14.1). The CLI docs' warning applies to *hand-written* `nameBased` binds, which have no names table; leave the flag off in RML you write.

## Contract rules that bite in RML

- **Names are the contract:** artboard `Main` (1920×1080, no background `Fill`, so transparent), its `defaultStateMachineId` pointing at a state machine **named `Main`**, `viewModelId` on `Main`, a `ViewModelInstance` **named `Default`** (`exports="true"`) set as `defaultInstanceId`, `onAir` boolean `false`, `step` number `0`, optional `stepCount`. `main: Main` in `rive.yaml` makes `Main` the default artboard. Without that, a file with several artboards may export without `Main`.
- **Every artboard that binds data needs a default state machine.** Without one, binds never apply and nothing errors.
- **Binds are absolute paths** (`sourcePathIds="<viewModelId>-<propertyId>"`). The CLI can't author relative (`nameBased`) binds. A nested placement with no `dataBindPathIds` inherits `Main`'s instance, and absolute paths into the main view model resolve inside it (verified in the CLI runtime). Don't give the component artboard a `viewModelId` of its own.
- **Draw order is reversed from what you might expect:** the first declared child paints on top. Put the panel last.
- **Frame 0 of `In` shows nothing.** Use scale 0 or a zero-size clip mask, not opacity on things Steps also animate. `In` animates only the wrapper (masks, panels, bars), `Steps` only what's inside `Content`. No two layers key the same property.
- **Out = `In` at `speed="-1"`**, and `Out → Hidden` on exit time 100% (`enableExitTime="true" exitTimeIsPercetange="true" exitTime="100"`; the misspelling is the format's own).
- **Values, not triggers,** for anything that stays on screen. A trigger only plays a one-off reaction (its own layer, `Rest → Flash` on the trigger, back on exit time). The exception is In/Out in a [memory-map-driven graphic](#memory-map-driven-graphics-inout-on-triggers), where the in and out triggers move the `Main` layer between states that then hold.
- **Memory map data goes in a global view model** (`viewModelType="global"`, with its own `Default` instance, scalar properties only). The key is `<ViewModelName>/<property>`. Never put operator fields in a global, or memory map data in the main view model. A memory-map-driven graphic puts everything in the global and leaves the main view model with only `onAir`/`step`/`stepCount`.
- **Fonts must be embedded:** a `FontAsset file="X.ttf"` in the project folder. There's no system fallback, and a missing file renders nothing with a clean build. Use fonts licensed for embedding: the package's own, or OFL fonts (the CLI ships Inter and Montserrat in `~/.rive/versions/*/samples`). **Variable fonts default to their lightest weight**, so add `<TextStyleAxis tag="2003265652" axisValue="700"/>` (`wght`).
- **Units:** `LinearAnimation.duration` and keyframe `frame` are frames at 60 fps, transition `duration` is ms, rotation is radians, colours are `AARRGGBB` with no `#`.
- **Fit-to-box text sizes against the box's line height.** With `overflowValue="fitFontSize"` the text shrinks until a line fits the box height, so a box only slightly taller than the cap height renders the type much smaller than `fontSize`. Make the box about 1.3× the font size tall, then check the cap height in a capture. Use fixed boxes with `fitFontSize` and `noWrap` for names, so long ones shrink instead of overflowing.
- **Clip with `ClippingShape`, never `LayerMask`.** The engine draws with Rive's immediate renderer, which has no offscreen canvases: a layer mask's layer draws **unmasked** on air. Cache-as-bitmap (`BitmapCache`), artboards used as image paints, and nested artboards on meshes don't draw as authored either. The CLI capture may look right, so check engine snapshots. `graphic_test.py` fails a `LayerMask` and warns on `BitmapCache` or `Mesh` (renderer contract §5.3).
- **Globals are set with `--data=globals/<ViewModel>/<property>=<value>`** (for example `globals/Bout/round=3`). `--data-dump=-` lists every field and global with its type and enum values.
- **On Windows, command-line `--data` mangles non-ASCII text** (É becomes a missing-glyph box). Values in a `--commands` file are passed through intact; `graphic_test.py` uses one. Don't judge accent support from a command-line `--data` capture.
- **Some fonts lose accents in Rive.** A glyph built from a nested composite with a mirrored part (Nohemi's acute is a mirrored grave) draws without that part, so É, Ú and Ś show as E, U and S. `graphic_test.py` flags these fonts and warns on the cases that use those characters.
- **Live values that change a look** (a round indicator, a possession arrow) are a state machine layer with one state per value, reached from Any State on conditions over the global's path. Each state is a 1-frame pose of `KeyFrameColor` / `KeyFrameDouble` `hold` keys. Numbers shown as text go through `DataConverterToString` (`round="true" decimals="0"`), named by `converterId` on the bind.
- **Matching a design from an image:** measure the geometry in output pixels and draw it 1:1 (`PointsPath` polygons for chevrons). Fonts are the biggest source of mismatch: get the package's fonts. Logos need real artwork: convert an SVG with `rive svg logo.svg --fragment --out=<scratch>`, paste its `<Node>` into the graphic (scaled and recoloured), and **delete any `ClippingShape` it brought from the SVG's `clip-path`**. Its source is left behind, and it builds clean but breaks the render. Add the `.svg` to `exclude:` in `rive.yaml`. A raster logo (PNG) is simpler: `<ImageAsset file="logo.png" id="…"/>` plus `<Image assetId="…" scaleX="…" scaleY="…"/>` inside the logo node; size it from the trimmed bounds of the PNG. **When fonts change, sizes must be re-tuned**: cap heights differ a lot between families, so check a capture with the longest realistic values.
- A `cubic` keyframe needs a `CubicEaseInterpolator` child, or it doesn't ease. Use `hold` keys for poses and cuts.
- A `ClippingShape` nests inside the node it clips. The mask shape stays **shown** with no paint (a hidden mask clips everything).
- Give states and artboards distinct `x`/`y` so the file opens readable in the editor (`inspect` warns `states-overlap` / `artboards-overlap`).
- Property names: camelCase, no Luau keywords (`type`, `end`…), `_` prefix for computed/hidden fields the engine must never write. The CLI doesn't check these; the editor does.

## What has been verified

See [references/workflow-test.md](references/workflow-test.md): the template's results in the CLI runtime and in the engine, and what is still untested (lists, image fields, measured text width).
