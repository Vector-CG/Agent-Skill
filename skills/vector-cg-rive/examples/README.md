# Examples

One small Rive CLI project per technique, each showing that technique on plain grey shapes and nothing else. They aren't designs: don't copy their colours, sizes or type into a graphic. Read the header comment in `main.rml`, then build the example and change its fields to see the technique work:

```
rive examples/hug_panel --data=label="A MUCH LONGER LABEL THAT HITS THE CAP" --screenshot=build/long.png
```

Every example builds clean and has been rendered in the CLI and loaded in the engine (contract 1.10), except `squeeze_text` and `sliding_bars`, whose techniques were played in the engine as part of full graphics. Each has the contract names (`Main`, `Default`, `onAir`, `step`) so it loads in the engine, but only `slash_reveal`, `staggered_list` and `flip_reveal` have an In and Out: the others show at once. So `graphic_test.py` FAILs the others' transport checks (something shows when cued and after the Out), and the examples without a text cap fail its overrun checks on very long text. That's expected: they aren't finished graphics.

| Example | Technique | Recipe |
|---|---|---|
| [equal_row](equal_row/main.rml) | A fixed row of matching items with one size and one gap: instances of one component, each with its own label and photo field | [layout](../references/layout-recipes.md#rows-and-columns-equal-spacing) |
| [hug_panel](hug_panel/main.rml) | A panel that grows with its text up to a cap, then the text shrinks | [layout](../references/layout-recipes.md#a-panel-that-grows-with-its-text) |
| [squeeze_text](squeeze_text/main.rml) | A panel that grows with its text up to a cap, then the text narrows at full height | [layout](../references/layout-recipes.md#squeeze-long-text-in-width-only) |
| [wrap_two_lines](wrap_two_lines/main.rml) | Long text wraps to a second line before it shrinks | [layout](../references/layout-recipes.md#wrap-to-two-lines-instead-of-shrinking) |
| [pinned_layouts](pinned_layouts/main.rml) | Layout boxes pinned with absolute positions instead of flowing side by side | [layout](../references/layout-recipes.md#basics-layout-boxes-in-rml) |
| [stat_line](stat_line/main.rml) | A line of small stats as wide as their text, with equal gaps and centred dividers | [layout](../references/layout-recipes.md#rows-and-columns-equal-spacing) |
| [cutout_in_frame](cutout_in_frame/main.rml) | A player cut-out whose head breaks out over the top of a frame that cuts off the body | [design](../references/design-matching.md#fullscreen-and-ar-designs) |
| [head_to_head](head_to_head/main.rml) | Two angled frames from one mirrored component, with the photo and name at the same angle, and between them a list of stats, any number, each with a highlight (one value or the whole line) and an optional drop line that moves the stats below it down | [design](../references/design-matching.md#full-frame-designs-with-3d-elements) |
| [faux_3d_text](faux_3d_text/main.rml) | Raised, metallic text on one field: gradient face, depth copies, soft shadow, scaled as one when the text is long | [design](../references/design-matching.md#full-frame-designs-with-3d-elements) |
| [sliding_bars](sliding_bars/main.rml) | Background bars that slide for ever, each at its own speed, in a loop with no seam | [animation](../references/animation-patterns.md#a-background-that-slides-for-ever) |
| [spawning_bars](spawning_bars/main.rml) | Background bars made by a script: each one that leaves the frame is replaced by a new random one. Needs an engine that runs scripts | [animation](../references/animation-patterns.md#spawning-pieces-with-a-script) |
| [slash_reveal](slash_reveal/main.rml) | An In and Out that follow the text's length: a slash leads a growing bar on and off, eased in formulas | [animation](../references/animation-patterns.md#an-in-and-out-that-follow-the-texts-length) |
| [swipe_items](swipe_items/main.rml) | On each step a slash sweeps across and uncovers the next list item, whatever the two lengths | [animation](../references/animation-patterns.md#swipe-from-one-list-item-to-the-next) |
| [staggered_list](staggered_list/main.rml) | A list of any length comes on one row after the other, from one clock and each row's index; edits on air don't replay it | [animation](../references/animation-patterns.md#a-list-that-comes-on-one-row-after-the-other) |
| [flip_reveal](flip_reveal/main.rml) | A panel flips into view, then over to its other side, with real perspective from sine and cosine | [animation](../references/animation-patterns.md#a-panel-that-flips-over) |
| [switch_corner](switch_corner/main.rml) | A pose keys `layoutAlignmentType` to move a growing panel to the other side | [layout](../references/layout-recipes.md#switch-corner-or-size-with-a-pose) |
| [fit_image](fit_image/main.rml) | A replaceable image fitted (`contain`) in a fixed slot | [layout](../references/layout-recipes.md#fit-a-replaceable-image) |
| [memory_map_image](memory_map_image/main.rml) | The same, from a global image set through the memory map (contract 1.9+) | [layout](../references/layout-recipes.md#fit-a-replaceable-image) |
| [evenodd_windows](evenodd_windows/main.rml) | See-through windows in a full-screen panel; decoration clipped out of them | [layout](../references/layout-recipes.md#see-through-windows) |
| [picture_in_box](picture_in_box/main.rml) | A picture that covers a box whose position and size are data | [layout](../references/layout-recipes.md#a-picture-that-fills-a-data-driven-box) |
| [register_formula](register_formula/main.rml) | Text fields to numbers through registers; a formula drives a bound opacity | [data](../references/data-recipes.md#registers-a-number-from-anything) |
| [choose_layout](choose_layout/main.rml) | An enum picks a box's position and size through a blend formula | [data](../references/data-recipes.md#choose-a-layout-from-an-enum) |
| [flat_fields_component](flat_fields_component/main.rml) | Flat fields (`name1`, `name2`) relayed into each placement of one component | [data](../references/data-recipes.md#flat-fields-into-a-reused-component) |
| [equal_slots](equal_slots/main.rml) | List items share a row equally, however many there are | [data](../references/data-recipes.md#equal-slots-from-a-list) |
| [item_per_step](item_per_step/main.rml) | One list item per step; `stepCount` computed from the list | [data](../references/data-recipes.md#one-item-per-step-and-stepcount-from-the-list) |
| [count_flagged](count_flagged/main.rml) | Count the flagged items of a list without scripts | [data](../references/data-recipes.md#count-the-flagged-items) |

Shared files: `_fonts/Montserrat.ttf` (SIL Open Font License, `_fonts/OFL.txt`) and neutral test cards in `_images/` (`card_16x9.png`, `card_3x4.png`, the silhouette `cutout_3x4.png`, and `empty.png`, a 1 × 1 transparent default for image fields). The projects reference them with `../_fonts/…` and `../_images/…`; the CLI embeds them when it publishes.

**Images in the CLI:** `--data` can't set an image field. To see another picture, point the `ImageAsset`'s `file` at it in a copy. In the engine, send it as a data URI (`"picture": "data:image/png;base64,…"`).

The examples are under the MIT License (`LICENSE` in this folder), except the Montserrat font, which keeps its SIL Open Font License (`_fonts/OFL.txt`).
