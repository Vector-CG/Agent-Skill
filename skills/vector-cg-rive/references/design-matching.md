# Matching a design: from an image or a reference video

Read this when building a graphic to match an existing look (a design image, or a recording of another system such as Viz Engine), or when the user wants to review an animation frame by frame.

## Contents

- [From a design image](#from-a-design-image)
  - [1. List what's in the picture, and agree the list](#1-list-whats-in-the-picture-and-agree-the-list)
  - [2. Measure it, in output pixels](#2-measure-it-in-output-pixels)
  - [3. Rows and columns: space them equally](#3-rows-and-columns-space-them-equally)
  - [4. Build shared parts once](#4-build-shared-parts-once)
  - [5. Compare the render with the design](#5-compare-the-render-with-the-design)
  - [Fullscreen and AR designs](#fullscreen-and-ar-designs)
- [Matching a reference video](#matching-a-reference-video)
- [Reviewing an animation frame by frame](#reviewing-an-animation-frame-by-frame)

## From a design image

A design image is a picture of the result, not a set of measurements. Two things go wrong when you build straight from looking at it: parts are misread, and every part is placed by eye, so nothing lines up. Work in this order instead: **list, agree, measure, build shared parts, compare**.

### 1. List what's in the picture, and agree the list

Go through the image area by area (look at enlarged crops, not only the whole frame) and put every element in one of these groups:

| Group | Examples | What to do |
|---|---|---|
| **Build** | panels, plates, bars, strokes, gradients, text | Draw it in RML |
| **Image field** | player headshots, team logos, company and sponsor logos, flags | A placeholder image in a fitted slot, with a field so the operator can change it ([below](#headshots-and-logos-are-image-fields)). **Never remake a logo or a person from Rive shapes** |
| **Needs a file** | textures, ribbons and other painted or 3D-rendered artwork | Ask the user for it. Until it arrives, use a plain placeholder of the right size |
| **Background** | the venue, the floor, the crowd, anything the camera will show | Leave it out: the graphic is keyed over video. An insert's own designed background is part of the graphic ([below](#fullscreen-and-ar-designs)) |
| **Mock-up label** | the graphic's own name in a corner ("Single Player Stat", "Lower Third v2"), page numbers, notes, dimensions, watermarks | Not part of the design: leave it out, with any bar or line that belongs to it. If it could be a real on-air heading, ask |
| **Flatten** | in an AR concept: boards leaning back, angled outer cards, sides that converge | Discard the perspective and build it front-on ([below](#fullscreen-and-ar-designs)) |
| **3D styling** | in a full-frame design: bevelled text, metal, glass, drop shadows, frames turned inwards | **Ask: keep a faux 3D look, or convert to flat?** ([below](#full-frame-designs-with-3d-elements)) |
| **Filler detail** | tiny unreadable text, random codes, tick marks | Never copy garbled text. Ask whether to leave it out or what it should say; plain ticks and lines can be built |
| **Can't be done as drawn** | blur of the video behind glass, reflections of the real scene | Say so, and offer the nearest version ([below](#fullscreen-and-ar-designs)) |

Also note which parts repeat (five player boards are **one** component with five instances), which text is an operator field, and which fonts are used. Ask for the font files: fonts are the biggest source of mismatch.

**Show the user the list and wait for their answer before building.** **Ask about everything you're unsure of,** however small: a question costs one line here, and a wrong guess costs a rebuild. Say what you see and what you'd suggest ("the strip behind the cards looks like part of the venue, so I'd leave it out: is that right?"), so the user can answer quickly. Never settle a doubt silently, and don't treat no answer to one question as a yes.

With a 3D or AR reference, ask how it should apply to the flat graphic wherever the picture doesn't settle it:

- Is this a full-frame graphic, or will another system place it in the venue?
- Which parts belong to the graphic, and which to the scene (frames, glass, ribbons, floor logos, lights)?
- Is this slant or angle part of the style, or the camera's perspective?
- Should objects that are turned inwards stay at an angle, or face front?
- Should the depth (bevels, metal, thick edges, drop shadows) be kept as a faux 3D look, or converted to flat?
- Once flattened, should the layout fill the frame, or keep the size and margins in the picture?
- Where something in front covers part of the graphic, what is behind it?

Ask again if a new doubt comes up while measuring, building or comparing. If a generated or sketched design is inconsistent (cards that differ by a few pixels, an uneven gap), treat that as drawing noise, not as something to copy.

### 2. Measure it, in output pixels

Measure with [`design_compare.py`](../scripts/design_compare.py), not by eye. It scales the design to 1920×1080 first, so every number it shows can go straight into the RML. It only analyses images and never writes RML.

```
python <skill-dir>/scripts/design_compare.py grid design.png --region "card 1=240,350,290,440" --region "title=380,60,1200,180"
python <skill-dir>/scripts/design_compare.py edges design.png --row 640 --from 180 --to 1760
python <skill-dir>/scripts/design_compare.py sample design.png 1000,740 900,740
```

- **`grid`** saves the scaled design, the same under a labelled grid, and an enlarged crop per region with a finer grid. If it reports a crop, the design isn't 16:9: tell the user, and check nothing was lost at the edges (`--fit contain` shows all of it).
- **`edges`** lists where panels start and end along one row or column. Pick a line that crosses plain panel, not a face or text.
- **`sample`** gives colours as RML hex. Take a gradient's colours at both ends, and stay away from shadows and highlights.

Write the numbers down as a short **spec** before any RML, and build from the spec, not from the image:

- outer margins, and the x or y that several elements share;
- each kind of element once: width, height, corner radius, stroke width, padding;
- each row or column: its outer edges, the count and the gap (next step);
- the palette: each colour once, with its use;
- text styles: font, weight, size and colour per role (title, name, number).

Round to sensible values. Two elements 2 px apart in the image are almost certainly meant to line up, and 23, 24 and 25 px gaps are one 24 px gap.

### 3. Rows and columns: space them equally

**When matching elements sit in a row or column, assume they are the same size with the same gap, on the same baseline.** Don't measure each one and place it at its own pixel position: every reading is a pixel or three off, and the eye sees an uneven row at once.

1. Measure only the **outer edges** of the row (the first item's left, the last item's right), and **count** the items.
2. Measure one clear gap, or one item's width, and work out the rest:

   ```
   python <skill-dir>/scripts/design_compare.py slots 160 1760 5 --gap 40 --measured 163,486,817,1144,1470
   ```

   It prints the one size and the one gap. `--measured` (rough starts, optional) shows how far each is from its equal slot. A few pixels of scatter confirms the row is equal.
3. Build it as a layout row that shares the space, so the items can't drift: [Rows and columns](layout-recipes.md#rows-and-columns-equal-spacing).

**Items of different widths get equal gaps, not equal widths.** In a line of short stats with dividers (`STL 1 | BLK 0 | TO 2`), each item is as wide as its text and the space between neighbours is constant, with each divider in the middle of its space. Build it as a row of `hug` items with one gap ([`stat_line`](../examples/stat_line/main.rml)), never as fixed x positions, because the text changes.

The same goes inside the items: the number, rule and name sit at the same place in every card, because the card is one component. If the row is centred on the frame, make its left and right margins equal too.

**Use unequal spacing only when the design clearly means it:** a larger featured item, a wider gap between two groups, or one item far off its slot rather than a few pixels. Then keep the rest equal, and mention the exception in the list you agree with the user.

### 4. Build shared parts once

- **Every repeated object is an instance of one component, never a bespoke copy.** Player boards, stat rows, sponsor slots, pips: draw it once as a component artboard and place it N times ([`equal_row`](../examples/equal_row/main.rml)). What differs between instances (name, number, photo, team colour) is data, not artwork. Copying a card's shapes and editing them is how five cards end up with three corner radii, and every later change has to be made five times. If one instance looks different (a captain, a highlighted player), make that a field of the component.
- **One palette and one set of text styles.** Take every colour and size from the spec. A new value needs a reason.
- **One size for matching text.** With `fitFontSize`, one long name shrinks alone and the row looks uneven, so choose a size that fits the longest realistic name.
- **Shapes:** draw the geometry 1:1 in output pixels (`PointsPath` polygons for chevrons and slants).
- **SVG artwork:** only when the user supplies the SVG and wants it fixed or animated in the graphic; otherwise it's an image field. Convert it with `rive svg logo.svg --fragment --out=<scratch>`, paste its `<Node>` into the graphic (scaled and recoloured), and **delete any `ClippingShape` it brought from the SVG's `clip-path`**. Its source is left behind, and it builds clean but breaks the render. Add the `.svg` to `exclude:` in `rive.yaml`.
- **When fonts change, re-tune the sizes:** cap heights differ a lot between families, so check a capture with the longest realistic values.

Build the large shapes first and compare them (step 5) before adding detail. Detail on a misplaced panel has to be moved again.

#### Headshots and logos are image fields

Player headshots, team logos and company or sponsor logos change from show to show, and they belong to someone. Give each one a slot and a control; don't draw it.

- **Never rebuild a logo from shapes or text,** even a simple one, and never trace a person. It won't match, and it can't be changed on air.
- **A field per image,** named for what it holds (`teamLogo`, `sponsorLeft`, `photo`), bound with key 206. In a repeated component the field sits in that instance's own view model, so the operator sees `card1/photo`, `card2/photo`. The [text relay](data-recipes.md#flat-fields-into-a-reused-component) doesn't carry images.
- **A fitted slot:** a fixed-size layout box with the `Image` inside it, so a file of any size lands correctly ([Fit a replaceable image](layout-recipes.md#fit-a-replaceable-image)). Use `contain` for logos, so nothing is cropped. For headshots, agree the crop and the file size with the user: cut-outs with a transparent background, all with the same framing, or heads come out at different sizes across the row.
- **A neutral placeholder as the default:** a plain silhouette or a marked box at the slot's aspect ratio, not the logo or face from the design. It shows the slot in every capture.
- **Before hand-off, ask what an unset image should show.** The default airs if nobody sets the field, so the final default is usually the real file or a 1 × 1 transparent PNG, not the placeholder.

### 5. Compare the render with the design

Capture the graphic settled on air, then compare, with one region drawn tightly around each element:

```
python <skill-dir>/scripts/design_compare.py compare design.png build/on_air.png --region "card 1=240,350,290,440" --region "title=380,60,1200,180"
```

```
region           left    right      top   bottom   verdict
card 1             +0       +9       +0       +0   OFF: right +9; width +9
title              +0       +0       -5       -5   OFF: top -5, bottom -5
```

- **Read the numbers:** + means the render is too far right or down. Both sides off by the same amount is a position error; one side off is a size error.
- **Open the sheets:** each region gets the design, the render, both at 50%, and both sets of edges (design red, render cyan, white where they meet). Compare shapes, corner radii and text weight there. Check colours with `sample design.png X,Y --render build/on_air.png`, on a **CLI capture, not an engine snapshot**: a snapshot holds the output's Rec.709 / BT.1886 values, so mid and dark tones read lighter (`5A5A5A` comes back as `636363`). That's correct, so don't adjust the RML for it.
- **"unclear"** means no reliable match: the side is slanted, curved, over a busy photo, or more than `--search` pixels off. Judge it from the sheet.
- **Ignore what was agreed as different.** The background is left out, placeholders stand in for photos and logos, and a CLI capture has an opaque dark backdrop. Where you flattened a perspective, slanted sides will read as off or unclear: check sizes and spacing there, not the slant.
- **Don't break equal spacing to chase an offset.** If the design's own cards are uneven, an even row shows a few pixels off on some of them. That's right. Fix the row's outer edges or gap, never one card.

Keep the regions in a file (`--regions regions.json`) and repeat after each round of changes until the rest is within a few pixels. Then show the user the full-frame sheet, with a list of what still differs and why.

### Fullscreen and AR designs

First decide which kind of design it is, and ask if it isn't obvious. **Judge by the background, not by whether things look 3D:** a designed background that fills the frame means a full-frame graphic; a real place (a venue, a floor, a crowd) means an AR concept.

| | Flat insert | Full-frame with 3D elements | AR concept |
|---|---|---|---|
| **Looks like** | flat and front-on | bevelled, metal or glass objects on a designed background | a 3D object standing in a venue |
| **Background** | designed, so build it and cover the whole frame | the same | the venue. Leave it out and keep the background transparent |
| **Depth** | little or none | ask: keep a faux 3D look, or convert to flat | ask |
| **Slants and angles** | style: keep them, and use one angle everywhere | style, but ask about turned objects | often the camera's perspective: flatten |
| **Size and layout** | match the picture | match the picture | flatten it first |

A typical **insert** has a player cut-out beside a name and a column of stats:

- **Stat rows** are instances of one component (label, value), in an equal column. A second line of small stats is its own component, in an equal-gap row.
- **A cut-out that breaks out of its panel** is an image field in a slot of its own, larger than the panel and above it in the draw order. Don't clip it to the panel. If only the head breaks out and the body is cut off by the frame, clip it to a shape that follows the frame's sides and bottom but is open at the top ([`cutout_in_frame`](../examples/cutout_in_frame/main.rml)). A shadow under the feet depends on the pose, so it belongs in the supplied image.
- **A faint team logo in a panel** is a logo image field too, at low opacity. A one-colour version needs its own file: ask for it.
- **Team colours** come from a few colour fields, if the graphic is used for more than one team.
- **Text outside title safe** (5% in: x 96 to 1824, y 54 to 1026) is common in mock-ups. Point it out and ask whether to move it in.
- **The name of the graphic in a corner** is a mock-up label, not a heading. Signs: it names the type of graphic rather than telling the viewer something, it sits outside title safe, or it doesn't line up with the rest. Leave it out and say so in the list, or ask if it could be either.

#### Full-frame designs with 3D elements

The depth is designed here, and the background belongs to the graphic. **Whenever a design has bevels, metal, glass or drop shadows, even a few, ask which look the user wants before building.** Don't choose for them:

- **Keep a faux 3D look:** closest to the design, drawn with gradients, edge lights, offset copies and soft shadows. More layers to build, animate and render.
- **Convert to flat:** solid colours or simple gradients, no bevels, no shadows or only the few needed to read text. Keeps the layout, shapes, palette and type. Cleaner, and quicker to change.
- **A mix:** say, a faux 3D title and names over flat panels.

Say what won't carry over: sculpted, faceted lettering can't be drawn on text the operator can change (a fixed title can be an image). If it helps, show one element, such as a name plate, both ways and let the user pick. Then use the choice on every element, so one panel isn't bevelled beside a flat one.

For a faux 3D look:

- **Bevels and metal:** a lighter and a darker edge shape, gradient fills and strokes, with one light direction for the whole graphic. **Glass blocks** on the graphic's own background: gradient fills, bright edge strokes and a soft highlight. **Glows:** feathered shapes.
- **Raised, metallic text** that stays editable ([`faux_3d_text`](../examples/faux_3d_text/main.rml)) is a stack of `Text` objects bound to the same field, front to back: the face with a vertical `LinearGradient` (a hard step near the middle reads as metal) and a thin light `Stroke`; a few darker copies, each 1 px further down and right, for the depth; and a black copy with a `Feather` for the shadow (`fillRule="clockwise"` on its `Fill`). For long text, scale the whole stack from the measured text width, as the example does. `fitFontSize` shrinks the letters but not the gradient or the offsets, so long names lose the metal look. One stack costs little: on the test engine the example took about as much GPU time as a plain row of cards. Check the performance result when several are on screen. Full 3D lettering, such as an event title, is usually a logo: an image field.
- **Artwork too rich to draw** (brushed metal, lens flares, a busy background): ask for it as a PNG without the text, photos and data, and build those on top.
- **Repeated rows are still identical.** A rendered mock-up has some camera perspective even when the rows are meant to match: they get slightly wider down the frame, and the top row shows its underside while the bottom row shows its top. Build one row, with one size and one gap.
- **Objects turned towards the middle** (a frame for each player in a head-to-head): ask which the user wants, and say what each gives:
  - **Front-on:** the cleanest, and everything lines up.
  - **Kept at an angle:** **everything in the frame turns with it**, the photo and the name included. An upright photo or a level name in an angled frame looks wrong. Draw the frame and plate in `PointsPath` with converging sides, put the photo on a mesh in the same perspective, and slant the name along the plate ([how](#slanting-a-picture-or-text)). Tell the user the cost: every photo file must have the same shape, and the name slants but doesn't taper.
- **A mirrored pair is one component.** Put the frame artwork in a component and place the second with `scaleX="-1"`. Keep the photo, name and logo outside the mirrored part, or they come out backwards. Example: [`head_to_head`](../examples/head_to_head/main.rml).
- **Head-to-head data:** the same fields for both sides (`left/name`, `right/name`), with each stat row holding the left value, the label and the right value. Centre the label column on the frame. A design shows one state of the stats, so offer the user what these graphics usually need:
  - **Any number of rows:** a list, not `row1` to `row5`, centred on its number of lines.
  - **A highlight per row:** one side's value or the whole line, as an enum (`none`, `left`, `right`, `row`).
  - **An optional drop line** under a row: a text field, empty for none. When it opens, every row below moves down to make room and the rows above stay where they are.

  [`head_to_head`](../examples/head_to_head/main.rml) has all three.

#### Slanting a picture or text

For a frame or panel that is kept at an angle. A bare `Image` or `Text` has no skew property, so each needs its own method. Example of both: [`head_to_head`](../examples/head_to_head/main.rml).

- **Slant, with opposite sides parallel** (picture or text): two nested `Node`s. The outer has a rotation and unequal `scaleX`/`scaleY`, the inner a second rotation. For a vertical slant of `k` (height per width, negative is up to the right), the outer rotation is `(p + q) / 2` and the inner `(p − q) / 2`, in radians, where `p = atan(k / 2)` and `q = atan2(k, 0)`; the scales are `√(1 + k²/4) ± |k| / 2`, `scaleX` the larger. For `k = −0.2`: −0.83523, 1.10499 × 0.90499, then 0.73556.
- **Perspective, with converging sides** (picture only): a `Mesh` in the `Image` (`rive docs rigging`). Four corners aren't enough, because the picture kinks along the diagonal. Use a grid, 4 × 4 for a gentle angle and up to 8 × 8 for a strong one, with its points placed in the frame's own perspective (work the numbers out with a small script, then paste them in). For a mirrored side, mirror the points but keep `u` running left to right, so the photo isn't reversed.
- **A mesh ignores `fit`.** Whatever image the operator sends is stretched to the mesh's shape, so every file must have the slot's aspect ratio.
- **Both draw the same in the engine as in the CLI,** and a mesh image can be swapped on air. `graphic_test.py` still warns about any `Mesh`, because *nested artboards* on meshes don't draw as authored.

#### AR concepts

An **AR concept** shows the finished shot, while the engine outputs a flat 1920×1080 graphic with alpha:

- **Keep the background transparent.** Build only what floats over the picture, and leave the venue, floor and crowd to the camera.
- **The engine doesn't track a camera.** If the graphic must stay fixed in the venue as the camera moves, another system has to place it. Ask how it will be used.
- **Discard the perspective.** An AR concept shows objects standing in a venue, seen by a camera: boards lean back, outer cards turn inwards, sides converge, edges show thickness. That comes from the camera in the mock-up, not from the design. Build it as if you stood square in front of it:
  - card and panel sides vertical, tops and bottoms level, text and photos upright;
  - every instance the same size and shape, however it's angled or scaled in the picture;
  - sizes taken from the item closest to front-on (usually the middle one), at its widest part if it tapers.
- **A slant that is part of the style stays.** If every item has the same slant (a parallelogram bar, angled glass strips), it's a design choice: draw it in the `PointsPath` corners. If the angle changes across the frame, or the sides of one object converge, it's perspective: drop it. If you can't tell, ask the user; don't pick one.
- **Photos and text are flattened with the rest.** Don't use a mesh or a slant to copy an AR camera angle.
- **Glass:** nothing in the graphic can blur or refract the video behind it. Use a part-transparent gradient fill, a thin bright edge stroke and a soft highlight. `Feather` softens the graphic's own shapes, not the video.
- **Depth, bevels and shadows:** use gradients, a second offset shape, or a feathered dark shape behind the panel. Rendered metal, cloth and ribbons are images.
- **Check it over a picture.** Lay an engine snapshot (it has alpha) over a frame of the venue, so the text's legibility over bright areas is tested too.

Tell the user about each of these changes before building, in the list from step 1.

## Matching a reference video

To match an existing graphic (a Viz Engine bug, say) from a screen recording:

1. **Get frames:** `ffmpeg -i ref.mp4 -vf "select=between(n\,100\,200)" -fps_mode passthrough ref_%04d.png`. Crop to the graphic to keep them small (`-vf crop=w:h:x:y`).
2. **Map coordinates:** measure two fixed features (outer frame corners) in the video and in your artboard, and derive `artboard = offset + (video − origin) × scale`. Measure every element through that mapping.
3. **Time it in frames:** step through the frames and note when each element starts moving, overshoots and settles. Write it down as a table (element, property, frames, ease). Convert the video's frame rate to the 60 fps timeline. Loops need the cycle length, the per-element stagger and the fade lengths.
4. **Build, then compare side by side:** render the same frames from the CLI (next section) and tile the reference frame above yours, frame-matched, in a contact sheet. Give the user that sheet to check, one page per animation.

Expect fonts and exact eases to differ slightly. Aim to match the order, the overlaps and the total length; a couple of frames' difference usually reads as the same.

## Reviewing an animation frame by frame

`--commands` builds and loads once, then takes one command per line. A command is the CLI flag without its dashes, so `advance N` steps N frames at 60 fps. A whole animation renders in seconds:

```
advance 10
data globals/Bout/in=true
advance 1
screenshot C:/work/frames/in_001.png
advance 1
screenshot C:/work/frames/in_002.png
quit
```

Run it as `rive <dir> --commands=cmds.txt`, or pipe the lines on stdin. Generate the file with a script to capture every frame, or only the key frames. For a graphic placed small (a corner bug at 1/3 scale), render from a scratch copy of the project whose `Main` places it at full size, so the frames show detail. Captures are over the CLI's opaque backdrop, not alpha.
