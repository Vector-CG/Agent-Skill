# Packages: several graphics that air together

A show package is a set of graphics (bug, lower thirds, tease, multi-box and so on) that share a brand and the screen. Each graphic is still its own project and its own `.riv`, built and tested as in SKILL.md. This file covers what changes when there are several.

## Contents

- [Layout of the work](#layout-of-the-work)
- [Shared brand globals](#shared-brand-globals)
- [Keep the look consistent](#keep-the-look-consistent)
- [Plan the screen across graphics](#plan-the-screen-across-graphics)
- [Compare sizes with everything up](#compare-sizes-with-everything-up)
- [Check the overlaps with a composite](#check-the-overlaps-with-a-composite)
- [Measure the ink](#measure-the-ink)
- [Test them together in the engine](#test-them-together-in-the-engine)
- [File size](#file-size)

## Layout of the work

```
<package>/
  STYLE.md           the shared look: shapes, arrangement, type (see below)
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

## Keep the look consistent

Shared colours and one font don't make a package. Viewers notice the shapes and where things sit, so a new graphic can bind every brand colour and still look foreign.

**Two or more graphics in the same style need a style sheet,** `<package>/STYLE.md`, whether or not anyone calls them a package:

- **Asked for several at once:** agree the look on the first graphic, write the style sheet from it, then build the others from the sheet.
- **Asked for a second one later** ("make a bug to match the lower third"): write the sheet from the first graphic before you start the second.
- **Adding to a set that has no sheet:** write one from what's there.

Take the numbers from the RML, not by eye, and show the sheet to the user. A one-off graphic doesn't need one.

**Before you build,** render every existing graphic in the package and look at them together, then read the style sheet. It records:

- **Colours:** what each brand colour is used for, and which text colour goes on it.
- **Shapes:** the slant or corner radius, **which ends or corners have it**, outlines, and accents (slashes, rules, stripes) with their widths, gaps and angles.
- **Arrangement:** where labels, details and the logo sit relative to the main bar, and what overlaps what.
- **Type:** weight and case per role.
- **Behaviour:** what grows, shrinks or wraps, what an empty field does, and the In and Out.
- **Known exceptions,** so nobody copies them.

**While you build:**

- **Reuse before inventing.** Make each part from one the package already has: a text box is the name bar made taller, not a new kind of panel. If nothing fits, ask the user before adding a new shape.
- **The package beats a reference picture.** Take content and layout from the picture, and shapes, arrangement, type and colour from the package, unless the user says the picture is the new look. List where the two differ when you agree the elements ([design-matching.md](design-matching.md#1-list-whats-in-the-picture-and-agree-the-list)).
- **Check that what you copy is typical.** Look for the same part in at least two other graphics. If the one you're copying is the odd one out, tell the user; don't spread it.
- **Keep angles when sizes change.** A slant stretched with its panel is a different slant. Work out the corner from the height.

**Before you show it,** put the new graphic on one sheet with the existing ones, at the same scale, and check it against the style sheet line by line. Fix what differs, or tell the user why it should. Do this on the first still: it's cheaper than after the animation. When the user changes the look, update the style sheet, and list the other graphics that now differ.

## Plan the screen across graphics

Graphics on different layers share one frame, so decide early where each one lives and which may air together:

- Write the plan down as rectangles in screen pixels: "bug: top left, y 64–128; lower third: y 884 to title safe; multi-box: boxes and name tags end at y 842".
- **Ask which safe area each graphic sits on,** and write it in the style sheet: title safe (90%: x 96 to 1824, y 54 to 1026) or action safe (93%: x 67 to 1853, y 38 to 1042). Keep text inside title safe either way; a panel edge or logo box may sit on action safe. Some people call the 90% line action safe, so confirm the pixel numbers.
- **List the pairs that share a spot** (a score bug and an "up next" bug both top left, a name and a headline both bottom left) and tell the user early. For each pair choose: never up together, a position field on one of them, or a permanent place of its own.
- Note the deliberate overlaps too, for example "the single 16:9 replay box runs under the topic bar".
- Size each graphic's growth caps from the plan (a text `maxWidth`, an anchor box ending at title safe) so long data can't run into a neighbour.

## Compare sizes with everything up

Graphics that each look right alone can look mismatched together: one label at 34 px beside another at 30, or the top bugs drawn at full size over lower thirds at 75%. Do this on the stills, before any animation:

1. **Put every graphic that can share the screen up at once,** each on its own layer of a test engine, or as a composite of CLI renders. If two share a spot, move one in a temporary copy, and say so.
2. **List every text size and bar height in screen pixels:** the RML size × the wrapper's scale. The same `fontSize` in two files isn't the same size on air if their wrappers differ.
3. **Match by role.** Labels with the same job get the same size and the same tab height; the main line of each graphic follows its importance. Show the user the table with the picture.
4. **Agree one scale for the set,** and write it and any exceptions in the style sheet.
5. Resize with [Resize a finished graphic](layout-recipes.md#resize-a-finished-graphic).

On a test engine: check `mcp.onAirLock` in `GET /api/status` first, use layers nobody else is using (`POST /api/layers/<n>/graphic/load`, then `/continue`), and replace only what you loaded yourself. A higher layer draws on top.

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

Every graphic embeds its font (the engine doesn't load fonts), so a full variable font makes every `.riv` about as big as the font: around 800 KB with a 760 KB font. That's fine for the engine. It is too big to send through the MCP's `load_graphic`, so use `engine_put.py` or `engine_check.py`. **Don't subset the font** to shrink it: a graphic's text is operator data, and there's no knowing which characters it will need. A referenced font (`exportTypeValue="referenced"`) would make the file small, but the engine doesn't support one yet, and a graphic with one draws no text there. `engine_check.py`'s text check catches that.
