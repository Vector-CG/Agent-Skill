# Layout recipes

How to make panels, text and pictures size themselves from the data, with Rive layout rather than binds or scripts.

Each recipe has a minimal project in [`examples/`](../examples/). It shows that one technique on plain grey shapes, with no look to copy. Build the example, change its fields, and read its header comment before you use the technique in a graphic. Every example has been rendered in the CLI and loaded in the engine (contract 1.10), except `squeeze_text`: that technique was played in the engine as part of a full graphic.

## Contents

- [Basics: layout boxes in RML](#basics-layout-boxes-in-rml)
- [Rows and columns: equal spacing](#rows-and-columns-equal-spacing)
- [Lines between list items only](#lines-between-list-items-only)
- [A panel that grows with its text](#a-panel-that-grows-with-its-text)
- [Wrap to two lines instead of shrinking](#wrap-to-two-lines-instead-of-shrinking)
- [Squeeze long text in width only](#squeeze-long-text-in-width-only)
- [Hard cap at title safe](#hard-cap-at-title-safe)
- [Resize a finished graphic](#resize-a-finished-graphic)
- [Slanted ends and outlines on a growing panel](#slanted-ends-and-outlines-on-a-growing-panel)
- [Follow another element's edge](#follow-another-elements-edge)
- [Switch corner or size with a pose](#switch-corner-or-size-with-a-pose)
- [A part that can be switched off](#a-part-that-can-be-switched-off)
- [Fit a replaceable image](#fit-a-replaceable-image)
- [See-through windows](#see-through-windows)
- [A picture that fills a data-driven box](#a-picture-that-fills-a-data-driven-box)
- [Layouts that follow data](#layouts-that-follow-data)

## Basics: layout boxes in RML

- A `LayoutComponent` is a flex box; its `LayoutComponentStyle` (by `styleId`) holds direction, alignment, padding, gaps and sizing. A child `Text`, `Image` or shape takes part through a `LayoutParticipant`.
- **Put `width`/`height` on the `LayoutComponent`, not on its style.** On the style it's a build error.
- **Sizing:** `layoutWidthScaleType` / `layoutHeightScaleType` are `fixed`, `hug` (follow the children) or `fill` (take the parent's space).
- **`layoutAlignmentType`** places the children: topLeft 0, topCenter 1, topRight 2, centerLeft 3, center 4, centerRight 5, bottomLeft 6, bottomCenter 7, bottomRight 8. On a fixed box holding a hugging panel, it also decides which way the panel grows: centerLeft grows rightwards, centerRight leftwards.
- **Two or more top-level `LayoutComponent`s in one artboard flow side by side,** like a flex row. Their `x`/`y` only offset them from where the flow puts them. The same goes for layout boxes under different `Node`s. Pin each one with `positionTypeValue="absolute"` plus `positionLeft` / `positionTop` and their `*UnitsValue="points"` on its style. Example: [`pinned_layouts`](../examples/pinned_layouts/main.rml).
- **Sizes in points:** `maxWidth`, `maxHeight`, padding, gaps and positions each need their `*UnitsValue="points"`, or they are ignored.
- **Bind keys:** a `LayoutComponent`'s or artboard's `width` 7 and `height` 8; `computedWidth` 810 and `computedHeight` 811 (read the laid-out size back with `direction="true"`); `LayoutParticipant.maxWidth` 500. A shape's `x`/`y` are 13/14 and a `Rectangle`'s `width`/`height` 20/21.

## Rows and columns: equal spacing

Matching items in a row or column (cards, stats, sponsor slots, table rows) get **one size, one gap and one baseline**. Let the layout divide the space; don't give each item its own x or y. Example: [`equal_row`](../examples/equal_row/main.rml), five cards in one row.

- **The row** is one fixed `LayoutComponent`: its position, size and `gapHorizontal` (+ `gapHorizontalUnitsValue="points"`) are the only numbers. A column uses `flexDirectionValue="column"` and `gapVertical`.
- **Each item** is a `NestedArtboardLayout` of the same component, with `instanceWidthScaleType="fill"` and `instanceHeightScaleType="fill"`. A plain `NestedArtboard` takes no part in the row: all five land on top of each other. Items are always instances of one component, never copies of its shapes.
- **What differs is data:** one nested view model per item, named without a leading `_` (`card1`), so the engine lists `card1/label` and `card1/photo` as fields. Use this for images, which the [text relay](data-recipes.md#flat-fields-into-a-reused-component) doesn't carry.
- **Items as wide as their text** (a line of small stats): `instanceWidthScaleType="hug"`, with `hug` on the component artboard's own style and on its text. The widths differ and the gap stays equal. Dividers are items of the same row, so each sits in the middle of its gap. Example: [`stat_line`](../examples/stat_line/main.rml).
- **Item width** (with `fill`) = (row width + gap) / count − gap. Pick a row width and gap that make it a whole number; `design_compare.py slots` does the sum.
- **Inside the component,** size the children from the artboard (`fill`, padding), so they follow the slot.
- **Moving one item** (a staggered In): animate inside the component, or the item's own child, not its place in the row.
- **The count follows data:** use a list, [equal slots](data-recipes.md#equal-slots-from-a-list).

Shapes that aren't worth a layout (tick marks, pips) can sit at plain x values, if those are start + n × step with one step.

## Lines between list items only

A rule drawn at the bottom of every row leaves an extra one under the last. A row doesn't know it's the last, but it does know it's the first: draw the rule at the **top** of the row, in the gap above it, and hide it on row 0.

- Give the item's view model an item index ([data-recipes.md](data-recipes.md#one-item-per-step-and-stepcount-from-the-list)).
- Bind the rule's opacity (18) to the index through To Number, then `min(1, index)`: 0 on the first row, 1 on the rest. It follows when items are added, removed or reordered.

```xml
<DataConverterToNumber name="To Number" id="3:1"/>
<DataConverterFormula name="Not First Formula" id="3:2">
    <FormulaTokenFunction functionType="min"/>
    <FormulaTokenValue operationValue="1"/>
    <FormulaTokenArgumentSeparator/>
    <FormulaTokenInput/>
    <FormulaTokenParenthesisClose/>
</DataConverterFormula>
<DataConverterGroup name="Not First" id="3:3">
    <DataConverterGroupItem converterId="3:1"/>
    <DataConverterGroupItem converterId="3:2"/>
</DataConverterGroup>
```

Check it with one item, and with the most the list will hold.

## A panel that grows with its text

The panel hugs its text, the text grows up to a cap, and past the cap the text shrinks. No binds. In Vizrt this is **Text BG**, which sizes an object to the bounds of a text. Example: [`hug_panel`](../examples/hug_panel/main.rml).

- **Anchor:** a fixed `LayoutComponent` whose alignment picks the growth direction (centerLeft or centerRight).
- **Panel:** width `hug`, height fixed, with padding around the text.
- **Text:** `overflowValue="fitFontSize"`, `wrapValue="noWrap"`, and a `hug`/`hug` participant with **`hugUnbounded="true"`** and `maxWidth` (+ `maxWidthUnitsValue="points"`). Without `hugUnbounded`, `fitFontSize` under a hugging parent renders tiny.
- **`verticalAlignValue="middle"`,** or the shrunk text sits high.
- **Equal padding:** an italic font's ink leans right, so move a pixel or two of padding from left to right. `graphic_test.py` warns when the space either side of the ink differs by more than 3 px ([test-plan.md](test-plan.md)).

## Wrap to two lines instead of shrinking

In a fixed-height bar, long text wraps onto a second line before it shrinks. Example: [`wrap_two_lines`](../examples/wrap_two_lines/main.rml).

- One `Text` with `wrapValue="wrap"` and `overflowValue="fitFontSize"`. Its participant is `hug`/`hug` with **both** `maxWidth` (the cap) and `maxHeight` (the bar's text height), each with `*UnitsValue="points"`. It stays on one line while that's the larger size, then wraps, then shrinks.
- **These collapse the box to one word's width** (hug measures min-content): wrap with a `fixed` participant height, with `hugUnbounded`, with `sizingValue="autoHeight"`, or with `fitFontSizeResizesBox="false"`.
- Wrap with `overflowValue="visible"` grows the box taller instead.

## Squeeze long text in width only

The panel grows with its text up to a cap. Past the cap the text gets narrower but keeps its full height. Rive has no setting for this (`fitFontSize` shrinks both directions), so bind the text's `scaleX`. Example: [`squeeze_text`](../examples/squeeze_text/main.rml).

- **Measure:** a hidden copy of the text (opacity 0, same font, size and weight) in a `hug`/`hug` participant with `hugUnbounded="true"` and no `maxWidth`. It writes `computedWidth` (810, `direction="true"`) into a hidden number, `_textW`.
- **Squeeze:** the visible text's `scaleX` (16) = `min(1, cap / max(1, _textW))`.
- **Panel:** `width` (7) = `min(cap, _textW)` + padding. Use the same cap in both formulas.
- **Keep the visible text outside every `LayoutComponent`.** Inside one, the layout sets the text's width: it then measures the panel instead of itself, the panel sticks at full width and long text runs out of it. Place the text with `x`/`y`, `originY="0.5"` at the panel's centre, above the panel in the drawing order.
- **A cap that follows data** (the box a tag sits on, a slot shared by several names): put the cap in a hidden number, then read it inside both formulas with a bound token, `<FormulaTokenValue><DataBindContext sourcePathIds="6:1-6:15" propertyKey="777"/></FormulaTokenValue>`, while the input stays `_textW`. Both update live when the cap changes. If the cap is itself the result of a converter (a slot width from a list's length), bind it to the `width` of a hidden box and write that box's `computedWidth` into the number.
- **In a reused component or list item,** keep `_textW` and the cap in that component's own view model, so each copy squeezes by itself.
- **In a row with end cells and a slash,** put an empty box in the text's place inside the hugging body, with its `width` bound to `min(cap, _textW)`. The body, ends and slash then follow as before. Don't rely on `maxWidth` to cap that box: a fixed-width box with a bound `maxWidth` in a hugging row ran on at full width.
- **Limit the squeeze:** letters distort (thin uprights, a steeper italic). In a heavy italic, 65% looked like a condensed font and 39% looked squashed. To stop at 60% and then shrink evenly, also bind `scaleY` (17) to `min(1, (cap / 0.6) / max(1, _textW))`.

**Which way to fit long text:** `fitFontSize` ([above](#a-panel-that-grows-with-its-text)) keeps the letter shapes but long text gets small; [two lines](#wrap-to-two-lines-instead-of-shrinking) suits sentences; a squeeze keeps names big in a tall one-line bar.

## Hard cap at title safe

Make the anchor box end exactly at the safe edge (x 1824 for a 5% inset at 1920). Then set the text's `maxWidth` to the anchor width minus every fixed piece and padding in the row. The row then can't pass the edge with any text. Measured: the row stops at x 1823 in both the CLI and the engine.

If the graphic sits in a scaled wrapper, work in the wrapper's units, and measure the ink on a render rather than trusting the RML numbers ([packages.md](packages.md#measure-the-ink)).

## Resize a finished graphic

"Make it 75%" means: smaller, still on its safe-area line, with the package's fixed sizes unchanged. Scale one wrapper `Node` (`scaleX` = `scaleY` = `s`) around everything, then put right what the scale moved. Don't retype every size.

1. **Say what the percentage is of.** 75% of the current size and 75% of the drawn size differ if the wrapper is already scaled (0.85 × 0.75 = 0.64). Give the resulting text sizes in screen pixels.
2. **Keep the edges on their lines.** For an edge at `a` inside the wrapper that must sit at `A` on screen, the wrapper's `x` = `A − a × s`; the same for `y` with the bottom edge. Count half the outline, which sticks out.
3. **Put the limits back.** Title safe inside the wrapper is `(1824 − x) / s`. Work out the anchor width, row width, text `maxWidth` and any cap formulas from it again, with the default values of the hidden numbers they feed. Otherwise long text stops short, or runs past title safe.
4. **Keep the fixed sizes.** Anything the package draws at one size on every graphic (outlines, rules, accent slashes and their gaps) is divided by `s`: a 2 px outline is 2.667 at 75%. Their cells change width too, so do these before step 3.
5. **Check on a render,** by measuring the ink ([packages.md](packages.md#measure-the-ink)): the usual text, the longest text, and each layout option (logo on and off, left and right corner). An option with its own start position can land outside the safe area when the main one doesn't.

Then update the scale and the numbers in the style sheet.

## Slanted ends and outlines on a growing panel

A panel with slanted ends (a parallelogram) that still hugs its text. This is a shape technique; the look is yours.

- **Ends:** fixed-size `LayoutComponent` cells (say 16 × 64) holding `PointsPath` shapes **without** a participant. A `PointsPath` keeps its drawn size. Given a `fill` participant it stretches, and the slant changes with the text.
- **Body:** a hugging `LayoutComponent` between the ends, with no margins. If the bar may wipe on later, draw it as one `Shape` instead ([build it ready to animate](animation-patterns.md#build-it-ready-to-animate)).
- **No seam:** draw each end's shape 1 px into the body: for a 16 × 64 cell, left end (16,0) (17,0) (17,64) (0,64), right end (-1,0) (16,0) (0,64) (-1,64). Don't pull the body out over the ends with negative margins: its square corners then poke past the slant and leave a 1 px notch at the top left and bottom right.
- **Touching panels share vertices exactly:** one panel's top-right x is the next one's top-left x. Any gap shows the background as a strip.
- **Outline:** open-path strokes in the end cells (the slant plus its bit of top or bottom edge). In the body, two absolute 2 px `LayoutComponent` lines pinned with `positionLeft="-1"` and `positionRight="-1"` (1 px over each end, so the corners join), at `positionTop="-1"` and `positionBottom="-1"`.

```xml
<LayoutComponent width="16" height="64" styleId="…" name="Left End" id="…">
    <LayoutComponentStyle layoutWidthScaleType="fixed" layoutHeightScaleType="fixed" name="…" id="…"/>
    <Shape name="Left End Fill">
        <PointsPath isClosed="true">
            <!-- 1 px past the cell, into the body: no seam -->
            <StraightVertex x="16" y="0"/><StraightVertex x="17" y="0"/><StraightVertex x="17" y="64"/><StraightVertex x="0" y="64"/>
        </PointsPath>
        <Fill><SolidColor colorValue="FF3A3A3A"/></Fill>
    </Shape>
</LayoutComponent>
<LayoutComponent height="64" styleId="…" name="Body" id="…">
    <LayoutComponentStyle flexDirectionValue="row" layoutAlignmentType="centerLeft"
                          layoutWidthScaleType="hug" layoutHeightScaleType="fixed"
                          paddingLeft="8" paddingRight="10" name="…" id="…"/>
    <Fill><SolidColor colorValue="FF3A3A3A"/></Fill>
    <!-- outline line: absolute, spans the body and 1 px of each end -->
    <LayoutComponent height="2" styleId="…" name="Top Line" id="…">
        <LayoutComponentStyle positionTypeValue="absolute"
                              positionLeft="-1" positionLeftUnitsValue="points"
                              positionRight="-1" positionRightUnitsValue="points"
                              positionTop="-1" positionTopUnitsValue="points"
                              widthUnitsValue="auto" layoutHeightScaleType="fixed" name="…" id="…"/>
        <Fill><SolidColor colorValue="FF808080"/></Fill>
    </LayoutComponent>
    <Text …/>
</LayoutComponent>
```

## Follow another element's edge

One element stays at the end of another as that one grows or shrinks: a slash after a name bar, a details strip under the bar's right-hand end. In Vizrt this is **Autofollow**, which follows an object's bounding box. Rive has no single setting for it, so use one of these:

- **Beside it: the same row.** Make both children of one `LayoutComponent` row. The follower comes after the panel that hugs its text, and the layout moves it. No binds. A negative `marginLeft` tucks a slanted piece in close.
- **Above, below or elsewhere: read the size back.**
  1. On the element to follow, write its laid-out width into a hidden number: `<DataBindContext sourcePathIds="1:1-1:28" propertyKey="810" direction="true"/>` (`computedHeight` is 811).
  2. Put the follower in a fixed box that starts at the same left edge, and bind the box's width (7) to that number, through a formula if there are slanted ends or padding to add.
  3. Give the box `layoutAlignmentType="centerRight"`. The follower then sits at its right-hand end and grows leftwards.
- **A follower wider than its target** sticks out past the target's left edge. To make it run past the right-hand end instead, use `max(target width, follower width)` for the box, with the follower's width in a second hidden number, read in the formula through a bound token (see [the live cap](#squeeze-long-text-in-width-only)).
- **Slanted ends:** line the follower's top corner up with the target's bottom corner. With the same slant, the two edges then make one line.
- **`computedWidth` is the laid-out size,** not the drawn one: it doesn't include `scaleX`, or shapes that stick out of the box.

## Switch corner or size with a pose

A 1-frame hold animation can key layout values, and a state machine layer picks the pose from a field. Example: [`switch_corner`](../examples/switch_corner/main.rml), which moves a growing panel between the left and right of the screen.

- Key the anchor style's `layoutAlignmentType` with `KeyFrameUint` (`interpolationType="hold"`), on the **style's** id. 3 = centerLeft, 5 = centerRight. Let the anchor span the title-safe width.
- The same works for a style's `positionLeft`, a `LayoutComponent`'s `width`, and a `LayoutParticipant`'s `maxWidth` (give the participant an `id`). Verified switching on air in the engine.
- Don't also bind a property you key: the two fight.

## A part that can be switched off

A dot, logo or badge with an on/off field (`showDot`, `showLogo`), on by default. When it goes, its space should go too.

- Put the part in its own fixed-size `LayoutComponent`. In a 1-frame `hold` pose, key that box's **style** `displayValue` with `KeyFrameUint`: 0 = shown, 1 = none. A `none` box takes no width and no gap, so a panel that hugs its content closes up.
- In the same pose, key the panel's `paddingLeft` if the text needs a different margin without the part.
- A layer picks the pose from the field, from Any State, as in [Switch corner or size with a pose](#switch-corner-or-size-with-a-pose).
- Hiding it with opacity alone leaves a hole. Use that only where the layout shouldn't move.

Verified switching on air in the engine.

## Fit a replaceable image

A bare `Image` draws at its own pixel size, so a replacement of another size or aspect breaks the slot. Example: [`fit_image`](../examples/fit_image/main.rml).

- Put the `Image` inside a fixed-size `LayoutComponent` (`layoutAlignmentType="center"`), with `fit="contain"` (or `cover`) and a `fill`/`fill` `LayoutParticipant`.
- **Use this for every headshot and logo.** Don't redraw them in Rive shapes ([design-matching.md](design-matching.md#headshots-and-logos-are-image-fields)).
- Bind it with `propertyKey="206"` to a `ViewModelPropertyAssetImage`, and embed a default image. A 1 × 1 transparent PNG keeps an empty slot clear.
- The same layout fits a memory-map image: [`memory_map_image`](../examples/memory_map_image/main.rml). Contract 1.9 and later; `{"image": ""}` empties the slot, and only a LOAD brings back the embedded default.
- The CLI's `--data` can't set an image ("no property at this path"). To render another picture, point the default asset at it in a scratch copy. Image sources in the engine: [rml-contract-recipes.md](rml-contract-recipes.md#not-yet-covered-by-the-template).

## See-through windows

A full-screen panel with holes where video shows through (a multi-box or DVE frame). Example: [`evenodd_windows`](../examples/evenodd_windows/main.rml).

- The background is **one** `Shape`: a full-screen `PointsPath`, plus one `Rectangle` per window (`originX="0" originY="0"`, x/y/width/height bound: 13/14 on a node, 20/21 on the rectangle). Its `Fill` has `fillRule="evenOdd"`, so the windows are holes.
- **Decoration that must never cover a window** goes in a `Node` with `<ClippingShape sourceId="<the background shape>" fillRule="evenOdd"/>`.
- **A frame outline** is a separate stroke-only `Rectangle` with the same binds, drawn above the background.
- A window of zero size disappears, so hiding a box is `width = enabled × size`.

## A picture that fills a data-driven box

A picture that covers a window whose position and size come from data. Example: [`picture_in_box`](../examples/picture_in_box/main.rml).

- A `Node` with x/y bound (13/14) holds a `ClippingShape` pointing at the box's frame shape. Inside it is an **absolute** `LayoutComponent` (`positionLeft`/`positionTop` = 0) with width/height bound (7/8), holding an `Image fit="cover"` with a `fill`/`fill` participant.
- Without `positionTypeValue="absolute"`, layout boxes under different `Node`s still flow side by side, so pin them even inside separate nodes.
- Put it behind an even-odd background (above) so it only shows through its window.

## Layouts that follow data

When a choice field rearranges the whole graphic (one box, two boxes, a 2 × 2 grid), bind positions and sizes through formulas rather than building a pose per option. That's in [data-recipes.md](data-recipes.md#choose-a-layout-from-an-enum). For sizes that depend on a list's length, see [equal slots](data-recipes.md#equal-slots-from-a-list).
