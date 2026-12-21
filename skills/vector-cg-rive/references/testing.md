# Testing a graphic: CLI rehearsal, test plan, engine check

The detail behind workflow steps 2–7 in SKILL.md: commands, what each check does, and what to look at. The test plan's rules are in [test-plan.md](test-plan.md).

## Workflow in full

1. **Start from the template.** Copy `templates/lower_third/` to a new project folder, rename `name:` in `rive.yaml`, and keep its skeleton: `Main` artboard + `Main` state machine (placement), a component artboard with layers `Main` (Hidden/In/Out) and `Steps`, a view model with instance `Default`. Change the art, fields and timelines. Read [references/rml-contract-recipes.md](rml-contract-recipes.md) for each contract construct.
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
4. **Run the test plan once the graphic is confirmed** ([references/test-plan.md](test-plan.md)). "Confirmed" means the user has approved the look and the animation, or has said it's ready for testing. **Don't run the full plan after every iteration.** While the design is still changing, its results go stale with the next change and it costs time on every round: the CLI run takes about 20 s for a simple graphic and 2–3 minutes for one with many fields, the engine run minutes and the test engine as well. While iterating, check each change with `--verify`, `inspect` and captures of the states and frames you changed (step 3, or a `--commands` file for an animation). If a change is risky for text, such as a new font or a resized box, try just the long or accented values by hand with `--data`. The plan covers every transport state, and every field and memory map field with empty, very short, very long, wide and accented values, numbers, colours, enums and triggers. It also checks text overrun, collisions and font coverage:
   ```
   python <skill-dir>/scripts/graphic_test.py <dir>            # Rive CLI, ~20 s; needs: python -m pip install pillow fonttools
   python <skill-dir>/scripts/graphic_test.py <dir> --engine   # the same plan in the VECTOR CG test engine, ~2 min
   ```
   **Trigger map.** A graphic driven entirely from the memory map ([memory-map-graphics.md](memory-map-graphics.md); score graphics such as a scoreboard or a score bug) goes in and out on triggers, not `onAir`. Tell both scripts which ones: `--in-trigger Bout/in --out-trigger Bout/out` (a memory map key, or a bare name for a trigger in the graphic's own view model). Without it the transport checks report the graphic never appearing; `graphic_test.py` prints a hint when it sees triggers named like in/out. The pair is saved in `test_plan.json` as `"transport"`.
   The plan also sets every text field at once (all long, all very long, random mixes) to catch fields running into each other. In the engine it also measures CPU and GPU frame time and skipped frames in each phase: In, on air, steps, the worst-case update, triggers and Out. A skipped frame is a FAIL. Any overrun or collision is a FAIL. An accent the font can't draw is a WARN; a standard English character it can't draw is a FAIL. The script exits 1 on a failure. Fix any failures and re-run the CLI plan until it passes. Then, after asking the user, run `--engine` on a test engine and look at `build/graphic_test_engine/contact_sheet.pdf` yourself: that PDF is what goes back to the user.
5. **Publish** the `.riv`: `rive <dir> --publish` (signed in). Output: `<dir>/build/<name>.riv`.
6. **Prove it in the engine** with [scripts/engine_check.py](../scripts/engine_check.py) (standard-library Python):
   ```
   python <skill-dir>/scripts/engine_check.py <dir>/build/<name>.riv --fields '{"name":"JORDAN LEE"}' --update '{"name":"A MUCH LONGER NAME HERE"}'
   python <skill-dir>/scripts/engine_check.py <dir>/build/<name>.riv --in-trigger Bout/in --out-trigger Bout/out --update '{"Bout/leftName":"WOJCIECHOWSKA"}'
   python <skill-dir>/scripts/engine_check.py <dir> --layer 6 --with <other dir>@4 --memory-map '{"Brand/accent":"#FF3366","Brand/logo":{"image":"@logo.png"}}'
   ```
   The first argument is the `.riv` or its project folder (then `build/<name>.riv` is used). `--update` names that the graphic lists as fields are fields, nested ones included (`card1/photo`); any other name with a `/` is a memory map key.
   It sends the file to the engine as bytes (nothing is copied into the graphics folder), runs `describe` (contract checks, fields, memory map keys), LOADs, snapshots cued / In midway / every step / Out / the second In, checks cued and Out are fully transparent (alpha 0) and steps show something, then unloads. PNGs and `report.json` go to `<dir>/build/engine_check/`. **Open the step PNGs and look at them**: the script checks transparency, not design.
   - **Text draws:** at each step it sets every string field to a probe value and back. A field that changes nothing at any step FAILs. That catches text that doesn't draw in the engine though it does in the CLI (a referenced font, which the engine can't load), or a broken bind. `--no-text-check` skips it.
   - **A longer list on air:** after `--update`, it reads `stepCount` again and CONTINUEs through any new steps before the Out.
   - **Packages:** `--layer N` runs the graphic on layer N. `--with <file or dir>@<layer>` (repeatable) takes another graphic in on its layer first, so the snapshots show the real stack; Out is then checked against a snapshot of the others alone. `--memory-map` writes keys before LOAD and puts back what they held afterwards. `{"image":"@file.png"}` is sent as a data URI, and `{"image":""}` is no image. See [packages.md](packages.md).
   - **Luau:** given a project folder that uses scripts, it notes that the scripts won't run on an engine without scripting support (the graphic may draw nothing). Newer engines also name them in `warnings`, which the script reports as a FAIL.
   Also test by hand what the script doesn't: memory map keys while on air (`PATCH /api/memory-map {"Show/tag":"REPLAY"}`), triggers (`POST /api/graphic/fire {"field":"flash"}`), every enum option, empty and very long strings. The MCP's `load_graphic` / `describe_graphic` take the file as base64 inside the tool call, so a `.riv` of more than a few hundred KB (one with an embedded font, say) is too big to send that way: use `engine_check.py` or the REST API (`POST /api/graphic/load` with `data`) for it. With the engine's MCP server (`http://127.0.0.1:8080/mcp`) the same is `describe_graphic`, `load_graphic`, `continue_graphic`, `set_fields`, `fire_trigger`, `snapshot` (use `count`/`intervalMs` to see an In).
7. **Hand-off.** Run the checklist in `RIVE_GRAPHICS_GUIDE.md` §8. Give the user the contact sheet, the verdict and any failures or warnings.

## Show a change on the engine

[scripts/engine_put.py](../scripts/engine_put.py) puts a graphic on a test engine while you're still working on it. It isn't a test: `engine_check.py` is.

```
python <skill-dir>/scripts/engine_put.py <dir> --api http://<engine>/api --layer 1 --take
python <skill-dir>/scripts/engine_put.py <dir> --take --fields '{"logo":"@logo.png"}' --snapshot out.png --over photo.png
```

- **It builds the project, loads it and, with `--take`, plays its In.** Without `--take` it stays cued and hidden. It replaces whatever is on that layer, and stops if the engine is locked.
- **Frame rate:** after a take it reports frames per second and CPU and GPU time, with every layer that's up. TOO SLOW means the graphic can't go to air on that machine, however good it looks in a snapshot. Tell the user straight away.
- **See-through panels:** the engine sends the graphic with its transparency, and the video goes in behind it later. `--over` lays the output over a picture. Look at a dark and a bright one: text that reads well on one can vanish on the other. The graphic can't blur the video behind it.
- **Pictures:** a field value that starts with `@` and ends in `.png`, `.jpg`, `.jpeg` or `.webp` is sent as that file's bytes, also inside list items. In PowerShell, where quotes in JSON get lost, put the values in a file and use `--fields @values.json`.
- **The engine's MCP or a script?** The MCP is better for running a loaded graphic: CONTINUE, steps, fields, snapshots, logs, clearing layers. Loading a file from this computer needs the script, because a `.riv` is too big for a tool call and the engine can't see the file.
