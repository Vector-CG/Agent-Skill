# Data recipes

Converters, formulas, registers, components and lists: how a graphic works things out from its fields without scripts. Read `rive docs data` for the full reference. This file covers what it leaves out, what we measured, and the patterns that work in the engine.

Each recipe has a minimal project in [`examples/`](../examples/), on plain grey shapes. Every example has been rendered in the CLI and loaded in the engine (contract 1.10).

## Contents

- [Converters: what they really do](#converters-what-they-really-do)
- [Formulas](#formulas)
- [Registers: a number from anything](#registers-a-number-from-anything)
- [Size from an image's shape](#size-from-an-images-shape)
- [A look that follows data: bound opacity](#a-look-that-follows-data-bound-opacity)
- [Choose a layout from an enum](#choose-a-layout-from-an-enum)
- [Flat fields into a reused component](#flat-fields-into-a-reused-component)
- [Lists](#lists)
  - [Items sent to the engine start blank](#items-sent-to-the-engine-start-blank)
  - [Equal slots from a list](#equal-slots-from-a-list)
  - [One item per step, and stepCount from the list](#one-item-per-step-and-stepcount-from-the-list)
  - [Count the flagged items](#count-the-flagged-items)

## Converters: what they really do

Measured with the CLI (`--data-dump`):

| Converter | Input | Gives |
|---|---|---|
| `DataConverterToNumber` | boolean | `true` 1, `false` 0 |
| | enum | the option's index, in `DataEnumValue` file order |
| | string | the number it spells: `"12"` 12, `" 7"` 7. `""`, `"-"`, `"abc"` and negatives (`"-5.5"`) give 0, with no error |
| `DataConverterToString` | number | full precision (`2.000000`) unless `round="true"`; `decimals` does nothing without it |
| `DataConverterListToLength` | list | the item count |
| `DataConverterFormula` | number | the expression. **A boolean input gives 0** whatever the expression: put `ToNumber` first in a `DataConverterGroup` |

- **Chain converters** with a `DataConverterGroup` of `DataConverterGroupItem converterId="…"` children, run in order.
- **An enum's default** in the `Default` instance is the `DataEnumValue`'s id (`propertyValue="1:31"`), not its index or key. `--data` and the engine use the key.

## Formulas

`DataConverterFormula` holds tokens read left to right as an infix expression (`rive docs data` → "Arithmetic, and reading more than one property"). What the docs don't say:

- **Normal precedence:** `input + 3 * 4` is `input + 12`. Add `FormulaTokenParenthesisOpen`/`Close` where you mean otherwise.
- **Names work:** `operationType="subtract"`, `functionType="min"`. That reads far better than numbers. Operations are add, subtract, multiply, divide and modulo only; anything else is a function.
- **A function token opens its own bracket.** Write the function, its arguments separated by `FormulaTokenArgumentSeparator`, then one `FormulaTokenParenthesisClose`. An extra `ParenthesisOpen` after it makes the formula quietly evaluate to nothing.
- **A token reads another property** with a `DataBindContext` inside `FormulaTokenValue`, key 777. **Numbers only:** for a string, boolean or enum, go through a [register](#registers-a-number-from-anything). A token on a list with a converter returned 0, so count a list in the converter group instead.
- **Write the expression as a comment above each formula** (`<!-- min(1, max(0, input - _away)) -->`). Token XML is unreadable without it.

Two expressions that come up again and again:

| Expression | Gives |
|---|---|
| `1 - min(1, pow(input - k, 2))` | 1 when `input` equals k, else 0 (for whole numbers) |
| `min(1, max(0, input - other))` | 1 when `input` is larger, else 0 |

```xml
<!-- 1 - min(1, pow(input - step, 2)) -->
<DataConverterFormula name="Is Current" id="1:51">
    <FormulaTokenValue operationValue="1"/>
    <FormulaTokenOperation operationType="subtract"/>
    <FormulaTokenFunction functionType="min"/>
    <FormulaTokenValue operationValue="1"/>
    <FormulaTokenArgumentSeparator/>
    <FormulaTokenFunction functionType="pow"/>
    <FormulaTokenInput/>
    <FormulaTokenOperation operationType="subtract"/>
    <FormulaTokenValue><DataBindContext sourcePathIds="1:1-1:11" propertyKey="777"/></FormulaTokenValue>
    <FormulaTokenArgumentSeparator/>
    <FormulaTokenValue operationValue="2"/>
    <FormulaTokenParenthesisClose/>
    <FormulaTokenParenthesisClose/>
</DataConverterFormula>
```

## Registers: a number from anything

A formula token reads only numbers, and some values exist only after layout (a box's laid-out width). A **register** turns either into a hidden number that any formula can read. Example: [`register_formula`](../examples/register_formula/main.rml).

```xml
<LayoutComponent width="0" height="1" opacity="0" styleId="2:2" name="Reg Away" id="2:1">
    <DataBindContext sourcePathIds="1:1-1:13" propertyKey="7" converterId="1:50"/>   <!-- away -> ToNumber -> width -->
    <DataBindContext sourcePathIds="1:1-1:15" propertyKey="810" direction="true"/>  <!-- computedWidth -> _away -->
    <LayoutComponentStyle layoutWidthScaleType="fixed" layoutHeightScaleType="fixed"
                          positionTypeValue="absolute" positionLeft="0" positionLeftUnitsValue="points"
                          positionTop="0" positionTopUnitsValue="points" name="…" id="2:2"/>
</LayoutComponent>
```

- A 0-opacity, absolute `LayoutComponent`. Its `width` (7) is bound from the source through a converter. Its `computedWidth` (810) is reverse-bound (`direction="true"`) into a hidden number named with a leading `_`, which the engine doesn't show operators.
- **It can't hold a negative number:** the width clamps at 0. Offset it (`+ 1000`) and subtract again where it's read. Fractions survive.
- Registers can chain: a formula reads one register and feeds the next. The values settle within a frame or two.
- Also use one to read a layout back: reverse-bind a real box's `computedWidth`/`computedHeight` and a formula can use the measured size.

## Size from an image's shape

For an image field whose picture can be any shape (a sponsor's logo), size the box from the picture's proportions. A layout can't do it alone: an `Image` that hugs takes the picture's **pixel** size (a 1200 px wide PNG makes a 1200 px wide box), not a size scaled to fit.

- **Measure it with a hidden copy.** A 0-opacity, absolute `LayoutComponent` that hugs both ways, holding a second `Image` bound to the same field, with `fit="none"` and a `LayoutParticipant` that hugs both ways with `hugUnbounded="true"`. Reverse-bind its `computedWidth` (810) and `computedHeight` (811) into hidden numbers (`_imgW`, `_imgH`), as with a [register](#registers-a-number-from-anything).
- **Make the layout measure again every frame.** On the engine, a new picture alone didn't re-run the layout: the first image sent after a load kept the old size, while later ones resized. Give the graphic a state machine layer of its own that loops a 2-frame animation keying the measure box's `paddingLeft` between 0 and 0.01 (hold keys). That keeps it measuring; we saw no cost at 60 fps.
- **Size the visible box with formulas** that read `_imgW` and `_imgH`, bound to its `width` (7) and `height` (8), with the shown `Image` at `fit="contain"` filling it. Equal area (height = sqrt(area / aspect)) keeps logos of different shapes balanced; give tall ones a little more (an exponent above 0.5) or a stacked logo reads small. Let the panel hug the box, so it follows.
- **The picture must be trimmed.** The graphic can't see transparent margins, so a logo in a big empty canvas comes out small. Ask for logos trimmed to the artwork, and say so in the package's style sheet.
- **Nudging without moving the layout:** bind the box's `positionTop` (518, `positionTypeValue="relative"`) through a formula from an offset field. The panel and the centring don't change.
- The CLI can't send a new picture to an image field, so check a change of picture on the engine: send each shape (wide, square, tall) live, first right after a load. The Sports Talk sponsor bug (`sponsor_bug` in the test-graphics repo) does all of this.

## A look that follows data: bound opacity

A look that changes with data (highlight the leader, show a marker when a flag is set) is simpler as opacities bound through formulas than as a state machine layer of poses. Example: [`register_formula`](../examples/register_formula/main.rml), where the bar under the higher score lights up and a tie lights neither.

- Bind the element's opacity (key 18) through a group: `ToNumber`, then a formula that gives 0 or 1. For two looks, bind one element to `f` and the other to `1 - f`.
- A new mode (say `auto` next to `home` and `away`) is one more term in the formula, not a new state. The logic all sits in one place.
- Remove any animation that keys the same property, or the two fight.
- It compares numbers, not text: 9 vs 10 is right.

## Choose a layout from an enum

One choice field rearranges the graphic with no states. Example: [`choose_layout`](../examples/choose_layout/main.rml).

- `ToNumber` turns the enum into its index; the order of the `DataEnumValue`s is the numbering.
- Each candidate gets a flag `f(i) = 1 - min(1, pow(input - i, 2))`. Each bound property is the blend `f(0)*A + f(1)*B + f(2)*C`, so exactly one candidate's value comes through.
- Bind a converter group (ToNumber, then the blend) straight onto each property (x, y, width, height). With many options or many values, compute the index once into a register and let every formula read it with a key 777 token. The Sports Talk multi-box picks one of 13 box layouts this way.

## Flat fields into a reused component

A component placed several times needs a view model per placement. Operators should still see flat fields (`name1`, `name2`), not `tag1/name`. Example: [`flat_fields_component`](../examples/flat_fields_component/main.rml).

- The component artboard (`isComponent="true"`) has its own view model (`Tag`, with `name`).
- The main view model holds one nested `Tag` per placement, named with a leading `_` (`_tag1`, `_tag2`) so they stay out of the operator's fields. The `Default` instance points each at its own instance (`ViewModelInstanceViewModel propertyValue="<instance id>"`).
- Each `NestedArtboard` is bound to its nested view model with `dataBindPathIds="1:1-1:14"`.
- **The relay:** a hidden `Text` (opacity 0) whose run binds `text` (268) twice: forward from `name1`, and `direction="true"` into `_tag1/name` (`sourcePathIds="1:1-1:14-3:10"`).
- Numbers relay the same way through a register: width from the field, `computedWidth` reverse-bound into `_tagN/<prop>`.
- **Images don't relay.** The same pair of binds on a hidden `Image` (key 206) builds clean and leaves the component's image empty (CLI). For an image per placement, name the nested view models without the `_` (`card1`): the engine lists their fields by path (`card1/photo`). Example: [`equal_row`](../examples/equal_row/main.rml).
- `graphic_test.py` follows the relay when it isolates a field's text.

## Lists

`ViewModelPropertyList` plus `ArtboardComponentList` (bound with key 800). Each item is drawn by the artboard whose `viewModelId` is the item's view model. Basics: `rive docs data` → "Lists and repeated artboards".

- **The `Default` instance must hold at least one item.** The engine reads the item view model from it, and a list with none can't be set.
- **An item can bind absolute paths into the main view model** (`1:1-…`) and globals, as well as its own fields.
- **`index`:** `ViewModelPropertySymbolListIndex symbolTypeValue="itemIndex"`. Each instance needs a `ViewModelInstanceSymbolListIndex`. For per-item looks, compare it in a condition (`BindablePropertyInteger`, key 686, with `opValue`).
- **An item can't read its own position** (its artboard's `computedLocalY`/`WorldY` read 0), and two component lists on one list don't work.
- **CLI:** `--data=items[1]/label=X` edits an item, but nothing on the command line changes a list's length. Render other lengths from a copy whose `Default` list has more or fewer items. The engine takes a whole list in LOAD or UPDATE (`"items": [{…}, {…}]`), and anything computed from it follows within a frame or two.

### Items sent to the engine start blank

The engine doesn't use the item view model's `Default` instance for the items it is sent (tested December 2026; a later engine may). The defaults show only in the list the graphic loads with, so the CLI never shows this.

| Sent | Field on the main view model | Field in a list item |
|---|---|---|
| Image left out, `null` or `""` | The default image | No image |
| Number left out | Its default | 0 |

- **Design for a missing image:** the item should still look right with no picture. Don't fall back to a sample logo or face, or a forgotten image puts the wrong one on air.
- **Make 0 a good value for a number:** an offset or a shift is fine at 0. For a scale or a size, treat 0 as the default in the formula: `v + 100 * (1 - min(1, max(0, v)))` gives 100 for 0 and `v` from 1 up. The operator then can't send a real 0.
- **Check on the engine:** send a list with an item that leaves its optional fields out, and look at a snapshot.

### Items are rebuilt when the list is edited

Each time the engine is sent a list, it makes new items, even if one word changed. A new item's state machine starts from Entry, so an item that animates would play its In again on air.

- Decide at Entry, not on a change: an item that finds itself current when it starts goes straight to an In Place pose, and only one that was waiting first plays the move ([`swipe_items`](../examples/swipe_items/main.rml)).
- Or give the items no timelines at all, and let each work out its pose from one clock in the graphic and its `index` ([`staggered_list`](../examples/staggered_list/main.rml)): a rebuilt item is in place at once.
- If the first item has its own In on the take, items need to know the graphic is already up. Key a clock in the graphic's In (0 on frame 0, 1 on frame 5), read it into a hidden number, and send a new item to In Place when that is 1.

Check on the engine: edit the current item with `PATCH .../graphic/fields` and take snapshots straight away.

### Share the current item's size

Items can't read each other, and each one writing its width into the same main view model number would clash. Let the list's own layout do it:

- Make the list's `LayoutComponent` a row that hugs both ways. Bind each item artboard's `width` (7) to its measured width if it is current, else 0. The list's `computedWidth` (810, `direction="true"`) is then the current item's width, in the main view model, for every item to read.
- The height is free for a second number: for example the width of the item that is leaving (`height` (8), read back with 811).
- What an item draws must not depend on that size: put it in an absolute `LayoutComponent`. The row still pushes the items after the current one to the right, so bind their content's `positionLeft` (516) to minus the current width.

Example: [`swipe_items`](../examples/swipe_items/main.rml).

### Equal slots from a list

However many items there are, they share one row equally. Example: [`equal_slots`](../examples/equal_slots/main.rml).

- The row is a fixed `LayoutComponent` with a gap, holding the list. Its `computedWidth` (810) is reverse-bound into a hidden `_rowW`, so a keyed or bound row width flows into the slots.
- Each item artboard's `width` (7) is bound **from the list** through a group: `ListToLength`, then `(_rowW + gap) / input - gap`.
- `LayoutParticipant.maxWidth` (500) is bindable the same way, which caps each item's text to its slot.

### One item per step, and stepCount from the list

Each CONTINUE shows the next item, and adding an item on air adds a step. Example: [`item_per_step`](../examples/item_per_step/main.rml).

- All items sit in one column. Each item artboard binds its `height` (8) and its content's `opacity` (18) **from its own `index`**, through `1 - min(1, pow(input - step, 2))` (times the item height for the height). Only the current item takes space.
- **`stepCount` from the list:** a hidden absolute `LayoutComponent` whose `width` is bound from the list through `ListToLength`, with `computedWidth` reverse-bound into `stepCount`. The engine reads `stepCount` live, so the CONTINUE after the last item plays the Out. `engine_check.py --update` with a longer list then steps through the new items.

### Count the flagged items

"How many rows are ticked?", without scripts. Example: [`count_flagged`](../examples/count_flagged/main.rml).

- Each item artboard's `height` is bound from its flag through `ToNumber`, then `76 + 0.002 * input`. A flagged row is 0.002 px taller.
- The list's column box hugs its height, and its `computedHeight` (811) is reverse-bound into a hidden `_listH`. Layout doesn't round.
- `round((_listH % 76) / 0.002)` is the number of flagged rows. It can drive `stepCount` through a register.
- A variant with `0.002 × 2^index` gives a bitmask of which rows are flagged, up to about 10 rows.
- On an engine with scripting support a script can count directly ([contract-rules.md](contract-rules.md#luau-scripts)); this version runs on any engine.
