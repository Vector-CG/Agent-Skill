# Packages: several graphics that air together

A show package is a set of graphics (bug, lower thirds, tease, multi-box and so on) that share a brand and the screen. Each graphic is still its own project and its own `.riv`, built and tested as in SKILL.md. This file covers what changes when there are several.

## Contents

- [Layout of the work](#layout-of-the-work)
- [Shared brand globals](#shared-brand-globals)
- [Plan the screen across graphics](#plan-the-screen-across-graphics)
- [Check the overlaps with a composite](#check-the-overlaps-with-a-composite)
- [Measure the ink](#measure-the-ink)
- [Test them together in the engine](#test-them-together-in-the-engine)
- [File size](#file-size)

## Layout of the work

```
<package>/
  assets/            the font, logos (one copy; each project references it with ../assets/…)
  status_bug/        rive.yaml, data.rml, main.rml, graphic.rml
  lower_third/
  …
```

- **One project per graphic.** The engine loads one `.riv` per layer, and each graphic needs its own `Main`, `Default` and test run.
- **Share files by relative path** (`file="../assets/Font.ttf"`). It works for fonts and images in the CLI, publish and the engine (the asset is embedded at publish).
- **One id block per kind, the same in every project:** for example `1:x` the main view model, `3:x` the brand global, `2:x` the component artboard. The brand global's ids are then identical everywhere, which makes the next point easy.
- **A package contact sheet:** run `graphic_test.py` on each project, then put each one's default render side by side on one page for review. Review that page with the user before the per-graphic sheets.

## Shared brand globals

Brand colours (and logos, contract 1.9+) live in a **global view model with the same name, property names and types in every graphic**, for example `Brand` with `accent`, `panel`, `textLight`. One memory map write (`PATCH /api/memory-map {"Brand/accent": "#FF3366"}`) then restyles every graphic on air at once.

- Copy the `Brand` view model block verbatim between projects; don't retype it. If one graphic has a property the others lack, add it to all of them.
- A graphic may use only some of the brand's colours. The others are harmless, and `graphic_test.py` reports them as INFO ("nothing binds it").
- Text colours that must stay legible on a brand colour are part of the brand too (`textDark`, `textLight`): pick them with the colour they sit on.
- Details of globals and the memory map: [memory-map-graphics.md](memory-map-graphics.md), and "Global view model" in [rml-contract-recipes.md](rml-contract-recipes.md).

## Plan the screen across graphics

Graphics on different layers share one frame, so decide early where each one lives and which may air together:

- Write the plan down as rectangles in screen pixels: "bug: top left, y 64–128; lower third: y 884 to title safe; multi-box: boxes and name tags end at y 842".
- Note the deliberate overlaps too, for example "the single 16:9 replay box runs under the topic bar".
- Size each graphic's growth caps from the plan (a text `maxWidth`, an anchor box ending at title safe) so long data can't run into a neighbour.

## Check the overlaps with a composite

The per-graphic tests can't see another graphic. Lay them over each other:

- **CLI:** render the other graphic once (its default, on air), make its background transparent, and lay it over every case of the first graphic's contact sheet. That's how a box edge running into the bar's slanted end showed up in Sports Talk.
- **Engine:** `engine_check.py <graphic> --with <other>@<layer>` takes the other graphic in on its layer first, so every step snapshot is the real stack ([testing.md](testing.md)).

## Measure the ink

The RML numbers aren't where things land when a graphic sits in a scaled wrapper (an 85% scale group) or has padding and overhangs. Before moving anything to a line (title safe, another graphic's edge), measure a render. Scan the PNG for the first and last rows and columns that aren't background, then move by the difference. Sports Talk's two lower thirds sat at y 969 and 956, not where the file suggested; scanning gave the exact moves (57 and 70 px) to rest them on title safe at y 1026.

## Test them together in the engine

- Each graphic first passes `engine_check.py` on its own.
- Then test the combinations from the screen plan with `--layer` and `--with`, for example the bug on layer 6 over the lower third on layer 4.
- Write brand values with `--memory-map '{"Brand/accent":"#FF3366"}'` and confirm every graphic on air changes. Image keys take `{"image":"@logo.png"}`, sent as a data URI. engine_check puts the map back afterwards.
- `GET /api/performance` with the whole stack on air: render time grows with each graphic.

## File size

Every graphic embeds its font (the engine doesn't load fonts), so a full variable font makes every `.riv` about as big as the font: around 800 KB with a 760 KB font. That's fine for the engine. It is too big to send through the MCP's `load_graphic`, so use `engine_check.py` or REST. **Don't subset the font** to shrink it: a graphic's text is operator data, and there's no knowing which characters it will need. A referenced font (`exportTypeValue="referenced"`) would make the file small, but the engine doesn't support one yet, and a graphic with one draws no text there. `engine_check.py`'s text check catches that.
