#!/usr/bin/env python3
"""Measure a design image, and compare a render of the graphic with it.

    python design_compare.py grid    <design> [--region NAME=X,Y,W,H ...] [--step 100]
    python design_compare.py sample  <design> X,Y [X,Y ...] [--render <png>]
    python design_compare.py edges   <design> (--row Y | --col X) [--from A --to B] [--band 9]
    python design_compare.py slots   START END COUNT [--gap G | --size S] [--measured A,B,C...]
    python design_compare.py compare <design> <render> [--region NAME=X,Y,W,H ...]

It only reads images and writes pictures and numbers. It never writes RML.

Every coordinate, in and out, is in output pixels (1920x1080 unless --size says otherwise), so a
number read from the grid goes straight into the RML. The design is scaled to that size first.
--fit says how, when its shape differs: cover (default: fill the frame, crop the overhang),
contain (show all of it, black bars) or stretch. Use the same --size and --fit every time.

grid      Saves the scaled design, the design under a labelled grid, and one enlarged crop per
          --region with a finer grid.
sample    The colour at each point (median of a small square, so texture and noise don't
          matter). With --render, also the render's colour there and how far apart they are.
edges     The strongest edges along one row or column: where a panel starts and ends.
          An edge at 412 means pixel 412 is the first one after the change.
slots     Equal slots for a row or column of COUNT items between two outer edges, from the gap or
          from the item size. --measured takes roughly measured starts and shows how far each is
          from its equal slot. Needs no image.
compare   Full frame and one sheet per --region: design, render, both at 50%, and both sets of
          edges (design red, render cyan, white where they meet). For each region it prints how
          many pixels the render's left, right, top and bottom edges are off. + means the render
          is too far right or down. Draw each region tightly around ONE element.

Regions can also come from a file: --regions regions.json, {"card 1": [x, y, w, h], ...}.

Limits: offsets are found by sliding the render's edges over the design's, up to --search pixels
(default 24). An element further out than that, a slanted or curved side, or a busy photo gives a
weak match, printed as "unclear": judge that one from its sheet. A CLI capture has an opaque dark
backdrop where the design has its background, so ignore everything outside the graphic.

Needs Pillow. Output goes to --out (default: design_compare/ beside the design).
"""

import argparse
import json
import re
import sys
from pathlib import Path

try:
    from PIL import Image, ImageChops, ImageDraw, ImageFont
except ImportError:
    sys.exit("Pillow is needed: pip install pillow")

CLEAR_MATCH = 0.6  # correlation below this is reported as unclear


# ---- images --------------------------------------------------------------------------------

def load(path):
    try:
        image = Image.open(path)
        image.load()
    except OSError as error:
        sys.exit(f"Can't read {path}: {error}")
    if image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info:
        image = image.convert("RGBA")
        image = Image.alpha_composite(Image.new("RGBA", image.size, (0, 0, 0, 255)), image)
    return image.convert("RGB")


def scaled(path, args, quiet=False):
    """The image at the output size, every coordinate in output pixels."""
    image = load(path)
    (w, h), (tw, th) = image.size, args.size
    if (w, h) == (tw, th):
        return image
    sx, sy = tw / w, th / h
    if args.fit == "stretch" or abs(sx - sy) < 1e-6:
        note = "" if abs(sx - sy) < 1e-6 else f", stretched {sx / sy:.3f}:1"
        result = image.resize((tw, th), Image.Resampling.LANCZOS)
    else:
        scale = max(sx, sy) if args.fit == "cover" else min(sx, sy)
        nw, nh = round(w * scale), round(h * scale)
        resized = image.resize((nw, nh), Image.Resampling.LANCZOS)
        result = Image.new("RGB", (tw, th))
        result.paste(resized, ((tw - nw) // 2, (th - nh) // 2))
        what = "cropped" if args.fit == "cover" else "black bars"
        note = f", {what}: {abs(nw - tw)} px across, {abs(nh - th)} px down"
    if not quiet:
        print(f"{Path(path).name}: {w}x{h} -> {tw}x{th}{note}")
    return result


def values(image):
    flat = getattr(image, "get_flattened_data", None)  # Pillow 12.1+; getdata is deprecated
    return list(flat() if flat else image.getdata())


def strongest_channel(image):
    r, g, b = image.split()
    return ImageChops.lighter(ImageChops.lighter(r, g), b)


def edge_map(image, across):
    """|difference| from the previous pixel, across (left) or down (above). First line is 0."""
    moved = image.copy()
    if across:
        moved.paste(image.crop((0, 0, image.width - 1, image.height)), (1, 0))
    else:
        moved.paste(image.crop((0, 0, image.width, image.height - 1)), (0, 1))
    return strongest_channel(ImageChops.difference(image, moved))


def profile(edges, box, across):
    """Mean edge strength per column (across) or per row of a box that may leave the image."""
    part = edges.crop(box).convert("F")
    size = (part.width, 1) if across else (1, part.height)
    return values(part.resize(size, Image.Resampling.BOX))


def label(draw, xy, text, size=14, fill=(255, 255, 0)):
    font = ImageFont.load_default(size)
    draw.rectangle(draw.textbbox(xy, text, font=font), fill=(0, 0, 0))
    draw.text(xy, text, font=font, fill=fill)


def draw_grid(image, step, origin=(0, 0), zoom=1.0):
    """A grid labelled in output pixels. origin/zoom: where this crop came from."""
    lines = Image.new("RGB", image.size)
    draw = ImageDraw.Draw(lines)
    ticks = []
    for axis in (0, 1):
        at = -(-origin[axis] // step) * step
        while (at - origin[axis]) * zoom < image.size[axis]:
            pos = round((at - origin[axis]) * zoom)
            tone = (110, 110, 110) if at % (step * 5) == 0 else (60, 60, 60)
            draw.line([(pos, 0), (pos, image.height)] if axis == 0
                      else [(0, pos), (image.width, pos)], fill=tone)
            ticks.append((axis, pos, at))
            at += step
    result = ImageChops.add(image, lines)
    draw = ImageDraw.Draw(result)
    for axis, pos, at in ticks:
        label(draw, (pos + 2, 1) if axis == 0 else (1, pos + 1), str(at))
    return result


# ---- arguments -----------------------------------------------------------------------------

def numbers(text, count=None):
    try:
        found = [float(n) for n in text.split(",")]
    except ValueError:
        raise argparse.ArgumentTypeError(f"'{text}' isn't a list of numbers like 10,20")
    if count and len(found) != count:
        raise argparse.ArgumentTypeError(f"'{text}' needs {count} numbers")
    return found


def point(text):
    return tuple(round(n) for n in numbers(text, 2))


def frame_size(text):
    match = re.fullmatch(r"(\d+)x(\d+)", text)
    if not match:
        raise argparse.ArgumentTypeError("use WIDTHxHEIGHT, like 1920x1080")
    return int(match[1]), int(match[2])


def region(text):
    name, found, box = text.rpartition("=")
    if not found or not name:
        raise argparse.ArgumentTypeError(f"'{text}' isn't NAME=X,Y,W,H")
    return name, [round(n) for n in numbers(box, 4)]


def regions_of(args):
    found = list(args.region or [])
    if args.regions:
        try:
            data = json.loads(Path(args.regions).read_text(encoding="utf-8"))
            found += [(name, [round(float(n)) for n in box]) for name, box in data.items()]
        except (OSError, ValueError, TypeError, AttributeError) as error:
            sys.exit(f"Can't read {args.regions}: {error}")
    width, height = args.size
    for name, box in found:
        if len(box) != 4:
            sys.exit(f"Region '{name}' needs x, y, w, h")
        x, y, w, h = box
        if w < 4 or h < 4 or x < 0 or y < 0 or x + w > width or y + h > height:
            sys.exit(f"Region '{name}' ({x},{y} {w}x{h}) must be inside {width}x{height} "
                     "and at least 4 px each way")
    return found


def out_dir(args):
    folder = Path(args.out) if args.out else Path(args.design).resolve().parent / "design_compare"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def file_name(number, name):
    return f"{number:02d}_" + (re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_") or "region")


# ---- commands ------------------------------------------------------------------------------

def grid(args):
    design, folder = scaled(args.design, args), out_dir(args)
    flat = folder / f"design_{args.size[0]}x{args.size[1]}.png"
    design.save(flat)
    draw_grid(design, args.step).save(folder / "grid.png")
    print(flat)
    print(folder / "grid.png")
    for number, (name, (x, y, w, h)) in enumerate(regions_of(args), 1):
        zoom = max(1.0, min(8.0, 1600 / w, 1200 / h))
        crop = design.crop((x, y, x + w, y + h))
        crop = crop.resize((round(w * zoom), round(h * zoom)), Image.Resampling.LANCZOS)
        step = next((s for s in (5, 10, 20, 50, 100) if s * zoom >= 50), 100)
        target = folder / f"grid_{file_name(number, name)}.png"
        draw_grid(crop, step, (x, y), zoom).save(target)
        print(f"{target}  ({name}: {zoom:.1f}x, grid every {step} px)")


def median_colour(image, xy, radius):
    x, y = xy
    if not (0 <= x < image.width and 0 <= y < image.height):
        sys.exit(f"{x},{y} is outside {image.width}x{image.height}")
    box = (max(0, x - radius), max(0, y - radius),
           min(image.width, x + radius + 1), min(image.height, y + radius + 1))
    return tuple(sorted(values(band))[(box[2] - box[0]) * (box[3] - box[1]) // 2]
                 for band in image.crop(box).split())


def sample(args):
    design = scaled(args.design, args)
    render = scaled(args.render, args) if args.render else None
    for xy in args.points:
        ours = median_colour(design, xy, args.radius)
        line = f"{xy[0]},{xy[1]}: FF{'%02X%02X%02X' % ours}"
        if render:
            theirs = median_colour(render, xy, args.radius)
            far = max(abs(a - b) for a, b in zip(ours, theirs))
            line += f"   render FF{'%02X%02X%02X' % theirs}   largest channel difference {far}"
        print(line)


def edges(args):
    design = scaled(args.design, args)
    across = args.row is not None
    at, length = (args.row, design.width) if across else (args.col, design.height)
    if not 0 <= at < (design.height if across else design.width):
        sys.exit(f"{at} is outside the frame")
    start, end = max(0, args.start), min(length, args.end or length)
    if end - start < 2:
        sys.exit("--from must be before --to")
    low = max(0, at - args.band // 2)
    high = min(design.height if across else design.width, low + max(1, args.band))
    box = (start, low, end, high) if across else (low, start, high, end)
    strength = profile(edge_map(design, across), box, across)
    found = []
    for i in sorted(range(len(strength)), key=lambda i: -strength[i]):
        if strength[i] < args.min or len(found) == args.count:
            break
        if all(abs(i - other) >= 4 for other in found):
            found.append(i)
    if not found:
        print(f"No edge of strength {args.min} or more. Lower --min, or move the line.")
    for i in sorted(found):
        print(f"{'x' if across else 'y'} {start + i:5d}   strength {strength[i]:.0f}")


def slots(args):
    length, count = args.end - args.start, args.count
    if length <= 0 or count < 1:
        sys.exit("END must be after START, and COUNT at least 1")
    if args.size_each is not None:
        size = args.size_each
        gap = (length - count * size) / (count - 1) if count > 1 else 0
    else:
        gap = args.gap
        size = (length - (count - 1) * gap) / count
    if size <= 0:
        sys.exit("The gaps leave no room for the items")
    if gap < 0:
        print("The items overlap: check the size, the outer edges and the count.")
    print(f"size {size:g}, gap {gap:g}, start to start {size + gap:g}")
    if args.measured and len(args.measured) != count:
        sys.exit(f"--measured has {len(args.measured)} starts for {count} items")
    for i in range(count):
        begin = args.start + i * (size + gap)
        line = f"  {i + 1}: {begin:g} to {begin + size:g}"
        if args.measured:
            line += f"   measured {args.measured[i]:g} ({args.measured[i] - begin:+g})"
        print(line)
    if size % 1 or gap % 1:
        print("Not whole pixels: adjust the gap or an outer edge by a pixel or two until they are.")


def best_shift(design, render, search):
    """Where design's profile fits in render's, which has `search` more samples at each end.
    Returns (shift, correlation)."""
    n = len(design)
    mean = sum(design) / n
    ours = [v - mean for v in design]
    power = sum(v * v for v in ours)
    scores = []
    for at in range(2 * search + 1):
        part = render[at:at + n]
        middle = sum(part) / n
        theirs = [v - middle for v in part]
        both = (power * sum(v * v for v in theirs)) ** 0.5
        scores.append(sum(a * b for a, b in zip(ours, theirs)) / both if both > 1e-6 else 0.0)
    best = max(range(len(scores)), key=lambda i: (scores[i], -abs(i - search)))
    return best - search, scores[best]


def side_offsets(design_edges, render_edges, box, search):
    x, y, w, h = box
    result = {}
    for side in ("left", "right", "top", "bottom"):
        across = side in ("left", "right")
        start, length = (x, w) if across else (y, h)
        reach = max(4, min(length // 4, 60))   # how far into the element
        margin = min(12, search)               # and how far outside it
        edge = start if side in ("left", "top") else start + length
        low, high = (edge - margin, edge + reach) if edge == start else (edge - reach, edge + margin)

        def strip(extra):
            return ((low - extra, y, high + extra, y + h) if across
                    else (x, low - extra, x + w, high + extra))
        result[side] = best_shift(profile(design_edges[across], strip(0), across),
                                  profile(render_edges[across], strip(search), across), search)
    return result


def sheet(design, render, title):
    """Design, render, 50% mix and edges, in a 2 x 2."""
    both = [ImageChops.lighter(edge_map(i, True), edge_map(i, False)).point(lambda v: min(255, v * 4))
            for i in (design, render)]
    tiles = [("design", design), ("render", render), ("50% of each", Image.blend(design, render, 0.5)),
             ("edges: design red, render cyan", Image.merge("RGB", (both[0], both[1], both[1])))]
    w, h = design.size
    page = Image.new("RGB", (w * 2 + 30, h * 2 + 90), (40, 40, 40))
    draw = ImageDraw.Draw(page)
    for i, (name, tile) in enumerate(tiles):
        x, y = 10 + (i % 2) * (w + 10), 30 + (i // 2) * (h + 35)
        page.paste(tile, (x, y))
        label(draw, (x, y - 22), f"{title}: {name}" if i == 0 else name, 16, (255, 255, 255))
    return page


def compare(args):
    if not 1 <= args.search <= 200:
        sys.exit("--search must be 1 to 200")
    design, render = scaled(args.design, args), scaled(args.render, args)
    folder, wanted = out_dir(args), regions_of(args)
    half = (args.size[0] // 2, args.size[1] // 2)
    page = sheet(design.resize(half, Image.Resampling.LANCZOS),
                 render.resize(half, Image.Resampling.LANCZOS), "full frame")
    page.save(folder / "compare_full.png")
    print(folder / "compare_full.png")
    if not wanted:
        print("Add --region NAME=X,Y,W,H for each element to get its offsets in pixels.")
        return
    design_edges = {across: edge_map(design, across) for across in (True, False)}
    render_edges = {across: edge_map(render, across) for across in (True, False)}
    sides = ("left", "right", "top", "bottom")
    width = max(12, *(len(name) for name, _ in wanted))
    print(f"\n{'region':{width}}" + "".join(f"{side:>9}" for side in sides) + "   verdict")
    unclear = False
    for number, (name, box) in enumerate(wanted, 1):
        x, y, w, h = box
        offsets = side_offsets(design_edges, render_edges, box, args.search)
        line, clear = f"{name:{width}}", {}
        for side in sides:
            shift, match = offsets[side]
            # A best fit at the end of the search range is usually a miss, not a measurement.
            if match >= CLEAR_MATCH and abs(shift) < args.search:
                clear[side] = shift
                line += f"{shift:>+9d}"
            else:
                unclear = True
                line += f"{'unclear':>9}"
        off = [f"{side} {shift:+d}" for side, shift in clear.items() if abs(shift) > args.tolerance]
        verdict = "OFF: " + ", ".join(off) if off else "ok" if len(clear) == 4 else "look at the sheet"
        for first, second, what in (("left", "right", "width"), ("top", "bottom", "height")):
            if first in clear and second in clear and abs(clear[second] - clear[first]) > args.tolerance:
                verdict += f"; {what} {clear[second] - clear[first]:+d}"
        print(f"{line}   {verdict}")
        pad = 20
        crop = (max(0, x - pad), max(0, y - pad),
                min(design.width, x + w + pad), min(design.height, y + h + pad))
        zoom = max(1.0, min(6.0, 900 / (crop[2] - crop[0]), 700 / (crop[3] - crop[1])))
        size = (round((crop[2] - crop[0]) * zoom), round((crop[3] - crop[1]) * zoom))
        pair = [i.crop(crop).resize(size, Image.Resampling.LANCZOS) for i in (design, render)]
        sheet(*pair, name).save(folder / f"compare_{file_name(number, name)}.png")
    print(f"\n+ is too far right or down. Sheets: {folder}")
    if unclear:
        print("unclear: no strong match within the search range. Judge it from the sheet.")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)

    def command(name, run, image=True):
        sub = commands.add_parser(name)
        sub.set_defaults(run=run)
        if image:
            sub.add_argument("design")
            sub.add_argument("--size", type=frame_size, default=(1920, 1080), help="output size")
            sub.add_argument("--fit", choices=("cover", "contain", "stretch"), default="cover")
        return sub

    def with_regions(sub):
        sub.add_argument("--region", type=region, action="append", metavar="NAME=X,Y,W,H")
        sub.add_argument("--regions", metavar="FILE.json")
        sub.add_argument("--out")

    sub = command("grid", grid)
    sub.add_argument("--step", type=int, default=100)
    with_regions(sub)

    sub = command("sample", sample)
    sub.add_argument("points", type=point, nargs="+", metavar="X,Y")
    sub.add_argument("--render")
    sub.add_argument("--radius", type=int, default=3)

    sub = command("edges", edges)
    line = sub.add_mutually_exclusive_group(required=True)
    line.add_argument("--row", type=int, metavar="Y")
    line.add_argument("--col", type=int, metavar="X")
    sub.add_argument("--from", dest="start", type=int, default=0)
    sub.add_argument("--to", dest="end", type=int)
    sub.add_argument("--band", type=int, default=9, help="lines averaged around the row or column")
    sub.add_argument("--min", type=float, default=12, help="weakest edge to list, 0 to 255")
    sub.add_argument("--count", type=int, default=24, help="most edges to list")

    sub = command("slots", slots, image=False)
    sub.add_argument("start", type=float)
    sub.add_argument("end", type=float)
    sub.add_argument("count", type=int)
    how = sub.add_mutually_exclusive_group()
    how.add_argument("--gap", type=float, default=0)
    how.add_argument("--size", dest="size_each", type=float, help="size of one item")
    sub.add_argument("--measured", type=numbers, metavar="A,B,C")

    sub = command("compare", compare)
    sub.add_argument("render")
    sub.add_argument("--search", type=int, default=24, help="furthest offset looked for, in px")
    sub.add_argument("--tolerance", type=int, default=2, help="offset still called ok, in px")
    with_regions(sub)

    args = parser.parse_args()
    if getattr(args, "step", 1) < 1:
        parser.error("--step must be 1 or more")
    args.run(args)


if __name__ == "__main__":
    main()
