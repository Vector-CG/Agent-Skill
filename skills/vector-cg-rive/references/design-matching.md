# Matching a design: from an image or a reference video

Read this when building a graphic to match an existing look (a design image, or a recording of another system such as Viz Engine), or when the user wants to review an animation frame by frame.

## From a design image

Measure the geometry in output pixels and draw it 1:1 (`PointsPath` polygons for chevrons). Fonts are the biggest source of mismatch: get the package's fonts. Logos need real artwork: convert an SVG with `rive svg logo.svg --fragment --out=<scratch>`, paste its `<Node>` into the graphic (scaled and recoloured), and **delete any `ClippingShape` it brought from the SVG's `clip-path`**. Its source is left behind, and it builds clean but breaks the render. Add the `.svg` to `exclude:` in `rive.yaml`. A raster logo (PNG) is simpler: `<ImageAsset file="logo.png" id="…"/>` plus `<Image assetId="…" scaleX="…" scaleY="…"/>` inside the logo node; size it from the trimmed bounds of the PNG. **When fonts change, sizes must be re-tuned**: cap heights differ a lot between families, so check a capture with the longest realistic values.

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
