# Contract rules that bite in RML

Rules learned the hard way: each one builds clean in the CLI but breaks the contract, the render, or the engine. Read this before writing your first graphic, and check it when something renders wrong. The constructs themselves are in [rml-contract-recipes.md](rml-contract-recipes.md).

## Contents

- [Contract names and data](#contract-names-and-data)
- [Drawing and clipping](#drawing-and-clipping)
- [Animation and state machines](#animation-and-state-machines)
- [Text and fonts](#text-and-fonts)
- [Setting data in the CLI](#setting-data-in-the-cli)
- [Luau scripts](#luau-scripts)

## Contract names and data

- **Names are the contract:** artboard `Main` (1920×1080, no background `Fill`, so transparent), its `defaultStateMachineId` pointing at a state machine **named `Main`**, `viewModelId` on `Main`, a `ViewModelInstance` **named `Default`** (`exports="true"`) set as `defaultInstanceId`, `onAir` boolean `false`, `step` number `0`, optional `stepCount`. `main: Main` in `rive.yaml` makes `Main` the default artboard. Without that, a file with several artboards may export without `Main`.
- **Every artboard that binds data needs a default state machine.** Without one, binds never apply and nothing errors.
- **Binds are absolute paths** (`sourcePathIds="<viewModelId>-<propertyId>"`). The CLI can't author relative (`nameBased`) binds. A nested placement with no `dataBindPathIds` inherits `Main`'s instance, and absolute paths into the main view model resolve inside it (verified in the CLI runtime). Don't give the component artboard a `viewModelId` of its own.
- **Values, not triggers,** for anything that stays on screen. A trigger only plays a one-off reaction (its own layer, `Rest → Flash` on the trigger, back on exit time). The exception is In/Out in a [memory-map-driven graphic](memory-map-graphics.md), where the in and out triggers move the `Main` layer between states that then hold.
- **Memory map data goes in a global view model** (`viewModelType="global"`, with its own `Default` instance, scalar properties only). The key is `<ViewModelName>/<property>`. Never put operator fields in a global, or memory map data in the main view model. A memory-map-driven graphic puts everything in the global and leaves the main view model with only `onAir`/`step`/`stepCount`.
- Property names: camelCase, no Luau keywords (`type`, `end`…), `_` prefix for computed/hidden fields the engine must never write. The CLI doesn't check these; the editor does.

## Drawing and clipping

- **A stroke on a back shape is half covered** by any panel drawn over it, so the outline looks thinner wherever a panel overlaps it. Put an outline on its own stroke-only shape, drawn above the panels but below anything that should cover it.
- **Panels that touch must share vertices exactly** (one panel's top-right x equals the next one's top-left x). Any gap shows the background as a hairline strip, worst on slanted edges.
- **Draw order is reversed from what you might expect:** the first declared child paints on top. Put the panel last.
- **Clip with `ClippingShape`, never `LayerMask`.** The engine draws with Rive's immediate renderer, which has no offscreen canvases: a layer mask's layer draws **unmasked** on air. Cache-as-bitmap (`BitmapCache`), artboards used as image paints, and nested artboards on meshes don't draw as authored either. The CLI capture may look right, so check engine snapshots. `graphic_test.py` fails a `LayerMask` and warns on `BitmapCache` or `Mesh` (renderer contract §5.3).
- A `ClippingShape` nests inside the node it clips. The mask shape stays **shown** with no paint (a hidden mask clips everything).
- Give states and artboards distinct `x`/`y` so the file opens readable in the editor (`inspect` warns `states-overlap` / `artboards-overlap`).

## Animation and state machines

- **Frame 0 of `In` shows nothing.** Use scale 0 or a zero-size clip mask, not opacity on things Steps also animate. `In` animates only the wrapper (masks, panels, bars), `Steps` only what's inside `Content`. No two layers key the same property.
- **Out = `In` at `speed="-1"`**, and `Out → Hidden` on exit time 100% (`enableExitTime="true" exitTimeIsPercetange="true" exitTime="100"`; the misspelling is the format's own). The exception is an In whose length follows the text: it needs [its own Out](animation-patterns.md#an-in-and-out-that-follow-the-texts-length).
- **Units:** `LinearAnimation.duration` and keyframe `frame` are frames at 60 fps, transition `duration` is ms, rotation is radians, colours are `AARRGGBB` with no `#`.
- A `cubic` keyframe needs a `CubicEaseInterpolator` child, or it doesn't ease. Use `hold` keys for poses and cuts.
- **Live values that change a look** (a round indicator, a possession arrow) are a state machine layer with one state per value, reached from Any State on conditions over the global's path. Each state is a 1-frame pose of `KeyFrameColor` / `KeyFrameDouble` `hold` keys. Numbers shown as text go through `DataConverterToString` (`round="true" decimals="0"`), named by `converterId` on the bind.

## Text and fonts

- **Never subset a font.** A graphic's text is operator data, so there's no knowing which characters it will need. An embedded font sets the file size (a full variable font is about 400–800 KB per `.riv`), and that's the accepted cost. Referenced fonts (`exportTypeValue="referenced"`, a `.ttf` sidecar) would shrink it, but the engine doesn't load fonts: a referenced-font graphic draws no text there.
- **Fonts must be embedded:** a `FontAsset file="X.ttf"` in the project folder. There's no system fallback, and a missing file renders nothing with a clean build. Use fonts licensed for embedding: the package's own, or OFL fonts (the CLI ships Inter and Montserrat in `~/.rive/versions/*/samples`). **Variable fonts default to their lightest weight**, so add `<TextStyleAxis tag="2003265652" axisValue="700"/>` (`wght`).
- **Fit-to-box text sizes against the box's line height.** With `overflowValue="fitFontSize"` the text shrinks until a line fits the box height, so a box only slightly taller than the cap height renders the type much smaller than `fontSize`. Make the box about 1.3× the font size tall, then check the cap height in a capture. Use fixed boxes with `fitFontSize` and `noWrap` for names, so long ones shrink instead of overflowing.
- **Some fonts lose accents in Rive.** A glyph built from a nested composite with a mirrored part (Nohemi's acute is a mirrored grave) draws without that part, so É, Ú and Ś show as E, U and S. `graphic_test.py` flags these fonts and warns on the cases that use those characters.

## Setting data in the CLI

- **Globals are set with `--data=globals/<ViewModel>/<property>=<value>`** (for example `globals/Bout/round=3`). `--data-dump=-` lists every field and global with its type and enum values.
- **On Windows, command-line `--data` mangles non-ASCII text** (É becomes a missing-glyph box). Values in a `--commands` file are passed through intact; `graphic_test.py` uses one. Don't judge accent support from a command-line `--data` capture.

## Luau scripts

- **When to use one:** for things that are computed as they play, such as pieces that [spawn at random](animation-patterns.md#spawning-pieces-with-a-script). Layout, text, fields, steps and In/Out stay in the RML. Ask the user once whether every engine the graphic will play on runs scripts.
- **The engine runs scripts only if its version supports scripting** (it logs `Scripts: ...` at startup; see `RIVE_GRAPHICS_GUIDE.md`). On an engine without it, the scripts don't run. We measured a file with any script, even one `ScriptedDataConverter`, drawing **nothing at all**, plain text and shapes included; the engine's docs say only the scripted parts go missing (a scripted drawable isn't drawn, a transition waiting on a scripted condition never fires). Check the actual result on the target engine. Newer engines name the scripts that won't run in LOAD's and DESCRIBE's `warnings`; older ones say nothing. Prefer layout and converters (see [layout-recipes.md](layout-recipes.md) and [data-recipes.md](data-recipes.md)). Use a script only when the target engine runs them, and keep a script-free fallback for packages that may play on older engines.
- **Only signed scripts run.** Build with `rive <dir> --publish` (needs a login) or export from the editor. A CLI preview or `--screenshot` runs unsigned scripts, so it doesn't prove the file plays in the engine.
- **Scripts run on the render thread every frame.** Keep the work small and check `get_performance` with the graphic on air.
- **Gotchas found in use:**
  - The view model isn't bound yet in a Node script's `init`: `context:viewModel()` and `rootViewModel()` return nil there. Keep the `Context`, connect on the first `advance` that finds the view model, then return `false` and let property and list listeners do the rest.
  - A list listener doesn't fire when a field inside an item changes. Add a listener per item, and re-add them from the list listener when items are added.
  - `print` output comes before the JSON in `--data-dump=-`, so a parser has to skip to the first `{`.
