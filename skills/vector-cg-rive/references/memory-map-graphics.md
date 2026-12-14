# Memory-map-driven graphics (In/Out on triggers)

Read this when a graphic is fed by a scoring or data system through the engine's memory map, rather than by an operator's CONTINUE/OUT.

Most graphics follow the operator contract: fields in the main view model, In and Out on `onAir` (CONTINUE/OUT), steps on `step`. Some, usually score graphics fed by a data system (the UFC scoreboard, the RAF score bug in `tests/raf_scorebug/`), are driven **entirely from the memory map** instead. That is a legitimate setup, not a mistake to fix. Build it only when the user asks for it, or the graphic will be fed by a scoring or data system rather than an operator.

- **Keep the contract view model.** `Main` still needs a view model with `onAir`, `step` and `stepCount` and a `Default` instance (the engine checks for them), but they drive nothing. No operator fields: `describe` lists `fields: []`.
- **Every value in one global view model** (`Bout`, `Score`): names, scores, clock, colours, round. The keys are `Bout/leftName` and so on.
- **In and Out are triggers in that global** (`Bout/in`, `Bout/out`). The component's `Main` layer goes Hidden → In on the in trigger, In → Out on the out trigger, Out → In on the in trigger, and Out → Hidden on exit time 100%. Leave exit time off In → Out so an Out sent during the In isn't dropped. Recipe: [rml-contract-recipes.md](rml-contract-recipes.md#memory-map-driven-inout).
- **What changes on air:**
  - The operator's CONTINUE and OUT show nothing. They only set the engine's on-air state; OUT still clears the output.
  - Triggers are never stored or replayed. After a LOAD, RELOAD or resync the graphic is hidden until the control system fires `in` again.
  - Values persist in the memory map and apply whether the graphic is in or out, so the data system can fill it before firing `in`.
- **Test it with a trigger map:** `--in-trigger Bout/in --out-trigger Bout/out` on both scripts ([testing.md](testing.md), step 4). In the CLI, fire with `--commands` lines `data globals/Bout/in=true`. On the engine, `PATCH /api/memory-map {"Bout/in":true}`.
- A layer that should animate only while the graphic is up (a ticking element, a looping sheen) can read a hidden `_live` boolean in the global that the In and Out timelines set. The UFC graphic does this with `_bugLive`.
- Parts with their own In/Out (a shot clock, an injury panel) and selectable loops (chevrons on one side) have their own layers. They need a Quick Out on the graphic's out trigger, so nothing lingers after the graphic goes out. See [references/animation-patterns.md](animation-patterns.md).
- **Images in the memory map need contract 1.9 or later.** An image property of the global is set with `PATCH /api/memory-map {"Bout/leftFlag": {"image": "<path or data URI>"}}`, never over UDP. `{"image": ""}` is no image, not the default; `null` removes the key but a loaded graphic keeps what it shows, so only a LOAD brings back the embedded image. On an older engine, put image fields on the graphic's own view model and set them on LOAD or UPDATE. See "Image fields" in [rml-contract-recipes.md](rml-contract-recipes.md#not-yet-covered-by-the-template).
