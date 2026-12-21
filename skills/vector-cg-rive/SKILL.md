---
name: vector-cg-rive
description: Build, check and hand off broadcast graphics for the VECTOR CG engine as Rive files written in RML with the Rive CLI, never through the Rive editor or its MCP tools, even when an editor is open. Use when asked to create or change a CG graphic, lower third, bug, ticker, scoreboard, topic bar or any .riv for VECTOR CG / Vector-CG; to convert a design into a contract graphic; or to test a .riv against the engine (LOAD / CONTINUE / OUT, fields, memory map, triggers).
---

# VECTOR CG graphics with the Rive CLI

You write the graphic as RML (Rive's XML markup), compile it with the `rive` CLI, rehearse the CG transport headlessly, then prove it in a running VECTOR CG test engine. The engine plays any file that meets the **renderer contract** with LOAD / CONTINUE / OUT and needs no graphic-specific code.

The authoritative docs ship with the engine, in the `docs/` folder next to `VectorCG.exe`. Read the copy from the engine you test against: check the contract version in `RENDERER_CONTRACT.md`'s change log, since features such as memory map images, live NDI image sources and scripting depend on it. The docs are `RENDERER_CONTRACT.md` (what a file must contain), `RIVE_GRAPHICS_GUIDE.md` (how graphics are structured) and `CONTROL_API.md` (REST and MCP). Read the contract before your first graphic. For RML itself, use the CLI's reference rather than memory: `rive docs <topic>`, `rive schema <Type>`, `rive docs gotchas`.

This file is the core. Read the specific documents below only when the task needs them, and only the part you need:

- **Guides:** the longer ones open with a contents list. Read that, or search for the heading, then read that section. Several are 15–25 KB.
- **Examples:** start with the header comment in `main.rml`, which explains the technique, and read on only if you need the markup. `head_to_head` is much bigger than the rest (38 KB).
- **Scripts:** run them, don't read them. `graphic_test.py` alone is about 100 KB.
- **Graphics you're changing:** find the part by its `name` or `id` and read around it, not the whole file.

## Which document to read

| Read | When |
|---|---|
| [references/setup.md](references/setup.md) | The CLI is missing, signed out or not on `PATH`; publishing asks for a workspace; you need Rive docs beyond `rive docs` (rive.app search API) |
| [references/contract-rules.md](references/contract-rules.md) | **Before your first graphic**, and whenever something builds clean but renders wrong |
| [references/rml-contract-recipes.md](references/rml-contract-recipes.md) | Writing a contract construct: view model, `Main` placement, Hidden/In/Out, Steps, conditions, enums, triggers, globals, clipping, image fields |
| [references/layout-recipes.md](references/layout-recipes.md) | Rows and columns of matching items (equal spacing), panels that grow with their text (Text BG in Vizrt), elements that follow another's edge (Autofollow in Vizrt), wrapping, squeezing long text in width only, title-safe caps, resizing a finished graphic, lines between list items only, slanted ends, switching corners, fitted images, see-through windows |
| [references/data-recipes.md](references/data-recipes.md) | Converters, formulas, registers, sizing a box from an image's shape (a logo field), looks that follow data, choosing a layout from an enum, flat fields into components, lists (equal slots, one item per step, computed `stepCount`, counting, sent items that start without their defaults, items rebuilt by an edit, sharing the current item's size) |
| [references/packages.md](references/packages.md) | **Before making two or more graphics in the same style, or adding or restyling one in an existing package**, and for several graphics that air together: the style sheet, keeping the look consistent, shared brand globals, screen planning, safe areas, comparing sizes with everything up, overlap checks, testing on layers |
| [examples/](examples/) | A minimal project per layout or data technique, on plain grey shapes: build one and change its fields before using the technique |
| [references/testing.md](references/testing.md) | Workflow steps 2–7 in full: CLI rehearsal commands, showing a change on the engine (`engine_put.py`), the test plan, `engine_check.py`, manual engine tests |
| [references/test-plan.md](references/test-plan.md) | What the test plan checks, its pass/fail rules, tuning it, reading the contact sheet |
| [references/memory-map-graphics.md](references/memory-map-graphics.md) | A graphic fed by a scoring or data system through the memory map, going In/Out on triggers (score bugs, scoreboards) |
| [references/animation-patterns.md](references/animation-patterns.md) | **Before building a graphic that has no animation yet** (the section "Build it ready to animate"), and for anything beyond a simple In/Out: sub-elements with their own In/Out, selectable loops, a background that slides for ever, random pieces spawned by a script, a blinking dot, clip wipes and reveals, an In/Out that follows the text's length, several copies of one part staggered, a list that comes on one row after the other, a swipe from one list item to the next, a panel that flips over, designing the Out, a full-screen graphic that stays up from load, sound landing one frame late, judging a move |
| [references/design-matching.md](references/design-matching.md) | **Before building from any design image**, mock-up or screenshot: listing its parts, measuring it, comparing the render. Also fullscreen and AR designs, matching a reference video (Viz and so on), and reviewing an animation frame by frame |
| [references/video-out.md](references/video-out.md) | The user wants a video: a CLI render, a recording of the engine's output, a file for Slack or the web |
| [references/editor-round-trip.md](references/editor-round-trip.md) | After hand-off, the user wants the graphic in the Rive editor (`rive push`), or a designer changed it there (`rive pull`) |
| [references/tooling.md](references/tooling.md) | Before a large graphic (why to write RML by hand, and how to handle repetition without a generator); Windows gotchas (Git Bash vs WSL, ffmpeg, Python) |
| [references/workflow-test.md](references/workflow-test.md) | What has been verified in the CLI and in the engine, and what is still untested |

## Locked engines: do not touch

LOAD replaces whatever is loaded, so work only on a **test engine**. An engine that is on air has `mcp.onAirLock` set in its config. It shows as `app.mcp.onAirLock: true` in `GET /api/status`, and its MCP server refuses every tool call with a message saying the engine is on air.

**A locked engine is off limits. Stop and tell the user.** Never work around the lock:

- Don't use the REST API (`/api/...`), the console, UDP memory map datagrams or any other route to reach it. The lock only blocks the MCP, but it marks the whole engine as on air: the REST API still works only so the operators' own tools keep running.
- Don't edit its config, restart it, or stop it to clear the lock.
- Don't change `engine_put.py`, `engine_check.py` or `graphic_test.py` to skip their lock check, and don't call the engine by hand in their place.
- Don't send it even read-only requests beyond the status check that found the lock.

The engine scripts read `/api/status` first and exit before sending anything if the lock is set. If they refuse, or an MCP tool answers that the engine is locked, ask the user for a test engine (or permission to start one), and do the rest of the work with the CLI meanwhile. Only the user can decide an engine is safe to use, by turning the lock off themselves.

## Before you start

- **The CLI:** run `rive --version` (it's installed in `~/.rive/bin`). If it's missing, **ask the user before installing**. Setup is in [setup.md](references/setup.md).
- **Signing in:** a `.riv` needs a signed-in CLI (`rive login`, which the user runs). Signed out, nothing is written to disk.
- **Watermark:** a workspace below the Cadet plan watermarks the file, and a watermarked file must never go to air.
- **No drafts in the graphics folder:** send drafts to the engine as bytes (the scripts do). Never copy them into its graphics folder.

## Workflow

**If you're unsure, ask the user. Don't guess.** This covers anything the request, the design or the docs don't settle: what an element is, whether it belongs in the graphic, how a 3D or AR reference should look as a flat graphic, which text is an operator field, how it goes In and Out, what happens with long or missing data. Look in the docs first for technical questions, then ask the rest together, before building, each with what you see and what you'd suggest. If a doubt comes up mid-build, stop and ask then; don't bury a guess in the hand-off.

**Write the RML yourself.** Don't build Python or other tools that generate or rewrite the graphic's `.rml` for you. The RML is the source that designers, `rive pull` and the next agent all work from, and a generator overwrites their changes. Scripts are fine for testing, capture and video. See [tooling.md](references/tooling.md).

**Build with the Rive CLI, never the Rive editor.** When a Rive editor is open, its MCP tools (the `RiveEditor` server on port 9791: `set_property_values`, `animation_editor`, `viewmodel_editor`, `capture_artboard` and the rest) may be available to you. Don't use them to create, change, inspect or test a graphic, even if they look quicker. They reach less than the CLI, a change made there isn't in the RML, and the tests and the engine check run on the CLI's build. Every step below uses the CLI. The editor comes in only at step 8, if the user asks for it.

**Building from a design image?** Follow [design-matching.md](references/design-matching.md) before step 1: list the elements and agree the list with the user, flatten the perspective of an AR concept (for a full-frame design with bevels, metal or shadows, ask whether to keep a faux 3D look or go flat), measure with `scripts/design_compare.py` instead of by eye, and compare the render with the design before you show it.

**Making two or more graphics in the same style, or adding to an existing package?** Create a style sheet (`<package>/STYLE.md`) if there isn't one, before building the second graphic. Follow "Keep the look consistent" in [packages.md](references/packages.md#keep-the-look-consistent) first: look at the package's other graphics and its style sheet, build from their parts, and compare side by side before you show a still. The package's look beats a reference picture unless the user says otherwise.

1. **Start from the template.** Copy `templates/lower_third/` to a new project, rename `name:` in `rive.yaml`, keep its skeleton (`Main` artboard and state machine; a component artboard with layers `Main` (Hidden/In/Out) and `Steps`; a view model with instance `Default`), and change the art, fields and timelines. If the user wants the look first and no animation yet, still [build it ready to animate](references/animation-patterns.md#build-it-ready-to-animate): bars drawn as shapes, parts grouped by what moves together, and Hidden/In/Out in place as cuts.
2. **Compile and inspect** after every edit: `rive <dir> --verify`, then `rive inspect <dir> --summary` ("problems" must be empty).
3. **Rehearse the transport headlessly** with `--screenshot`, `--data` and `--advance` (cued, In, each step, Out), and look at every PNG.
   **To show the user a change on a test engine,** use `python <skill-dir>/scripts/engine_put.py <dir> --take --api <engine>/api`: it builds, loads and takes the graphic, and warns when the frame rate is too low. Don't write your own loader. Everything after the load (CONTINUE, fields, snapshots, clearing layers) is quicker through the engine's MCP, if it's connected. See [testing.md](references/testing.md#show-a-change-on-the-engine).
4. **Run the full test plan only once the graphic is confirmed**, meaning the user has approved the look and the animation, not after every iteration. While iterating, steps 2–3 plus targeted captures of what you changed are the check. When it's confirmed, run `python <skill-dir>/scripts/graphic_test.py <dir>` (CLI, about 20 s for a simple graphic, 2–3 minutes for one with many fields), fix any failures, then run it with `--engine` on a test engine. Resolve `<skill-dir>` to the directory containing this `SKILL.md`; the command can run from any working directory. A memory-map graphic also needs `--in-trigger` / `--out-trigger`. Ask before starting the `--engine` run, because it takes over the test engine for minutes.
5. **Publish:** `rive <dir> --publish` writes `build/<name>.riv`.
6. **Prove it in the engine:** `python <skill-dir>/scripts/engine_check.py <dir>/build/<name>.riv`, then open the step PNGs and look at them.
7. **Hand-off:** run the checklist in `RIVE_GRAPHICS_GUIDE.md` §8. Give the user the contact sheet, the verdict and any failures or warnings.
8. **Offer the editor:** ask whether they want the graphic in the Rive editor. Only if they say yes, send it with `rive push` and follow [editor-round-trip.md](references/editor-round-trip.md). Changes still go into the RML; a designer's edits come back with `rive pull`.

Commands and details for steps 2–7 are in [testing.md](references/testing.md).

## Rules you can't skip

Each of these builds clean and still breaks or looks wrong. The full list, with the reasons, is in [contract-rules.md](references/contract-rules.md).

- **Names are the contract:** an artboard `Main` with a state machine `Main`, and a view model instance `Default` holding `onAir`, `step` and optionally `stepCount`.
- **Equal spacing:** matching items in a row or column get one size, one gap and one baseline, from a layout row and one component. Never place each at its own measured position ([layout-recipes.md](references/layout-recipes.md#rows-and-columns-equal-spacing)).
- **Repeated objects are instances** of one component (player boards, rows, sponsor slots), never bespoke copies. What differs is data.
- **Headshots and logos are image fields** with a placeholder in a fitted slot. Never remake a logo or a person from Rive shapes ([design-matching.md](references/design-matching.md#headshots-and-logos-are-image-fields)).
- **Draw order:** the first declared child paints on top.
- **Clip with `ClippingShape`, never `LayerMask`.** The engine draws layer masks unmasked.
- **Fonts:** embed them (there's no system fallback). Variable fonts default to their lightest weight.
- **Binds:** binds are absolute paths, and every artboard that binds data needs a default state machine.
- **Layers:** no two layers may key the same property.
- **Values, not triggers,** for anything that stays on screen. The one exception is In/Out in a memory-map graphic.
- **Memory map data goes in a global view model.** Image properties of a global need contract 1.9 or later; on an older engine, put image fields on the graphic's own view model.
- **Luau scripts don't run on an engine without scripting support.** We measured the whole graphic going blank; newer engines name the scripts in LOAD's `warnings`, older ones give no warning. Use one only when every engine the graphic plays on runs them, and only for what the RML can't do, such as [spawning random pieces](references/animation-patterns.md#spawning-pieces-with-a-script). Publish with `--publish` so it's signed ([contract-rules.md](references/contract-rules.md#luau-scripts)).
