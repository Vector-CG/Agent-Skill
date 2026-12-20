#!/usr/bin/env python3
"""Run a graphic through its test plan in the Rive CLI and make a contact sheet.

    python graphic_test.py <project dir> [--plan plan.json] [--out <dir>] [--cli <rive>]
    python graphic_test.py <project dir> --engine [--api http://127.0.0.1:8080/api] [--engine-settle 1.2]
    add --in-trigger Bout/in --out-trigger Bout/out for a graphic taken in and out by triggers

Trigger map: a graphic driven entirely from the memory map (score graphics usually are) goes in
and out on triggers, not onAir. --in-trigger / --out-trigger name them: a memory map key
("Bout/in") or a trigger of the graphic's own view model ("show"). The pair is saved in
test_plan.json as "transport", so --plan reuses it; both triggers are left out of the field
cases. In the engine the script still sends CONTINUE before the In trigger and OUT after the
Out trigger, so the engine's own state and step counter keep working; the graphic should ignore
onAir.

Renderer: by default every capture comes from the Rive CLI, headless (about 20 s). With
--engine, every state and case is played in a running VECTOR CG TEST engine instead (LOAD
once per step and take it on air, then each case is an UPDATE on air: every field and
memory map key back to its default plus the case's values, FIRE for triggers, snapshot), so the
sheet shows the real renderer, with true alpha for the blank checks. That takes minutes.
Engine mode publishes the project from a copy (the CLI must be signed in) and sends each
.riv to the engine as its bytes (LOAD with "data", kept in the engine's memory only), so no
draft lands in the graphics folder. An older engine without uploads gets the .rivs copied into
graphics/test/ for the run and removed after. It restores the memory map keys it touched.
LOAD replaces whatever is loaded: never point it at an engine on air (one with mcp.onAirLock
set is refused).
The CLI still does the quick work: the plan, the text box geometry and which steps each
field shows at. Output goes to <project>/build/graphic_test_engine/.

What it tests (see references/test-plan.md):
  * every transport state: cued (must be blank), In midway, each step settled and
    mid-change, Out midway, out (must be blank), and a second In (must match the first)
  * every operator field and memory map (global) field, each at the steps where it
    shows: strings with empty / very short / long / very long / wide / accented /
    lower-case values, numbers across a range, colours, every enum value, both
    booleans, and each trigger fired
  * fonts: characters a text field's font lacks, or builds from nested mirrored glyphs
    (Rive draws those without their accent). A standard English character (ASCII, curly
    quotes, dashes) that won't draw is a FAIL; accents and other characters are a WARN
  * all text together: every text field set at once (all very short, all default, all long,
    all very long, all wide, all accented, and seeded random mixes); each field's pixels are
    isolated, then checked for overrun and for running into every other field
  * engine compatibility: layer masks (FAIL: the engine draws them unmasked), bitmap
    caches and meshes (WARN), from the RML (renderer contract 5.3)
  * performance: in the engine, CPU and GPU frame time and skipped frames in each phase
    (cued, In, on air, each step change, worst-case text, each trigger, Out) and LOAD time;
    in the CLI, headless render times from `rive --bench` (indicative only)
  * text overrun: a value that draws outside its text box, off the graphic onto
    nothing, or outside title safe is a FAIL. Text that shrinks below half its
    default size is a WARN (legibility)

Text boxes are found by rendering a copy of the project with a coloured rectangle
added beside every fixed-size text box, so every transform is accounted for. Text
without a fixed box (auto width) is checked against the graphic itself: text that
lands where the graphic has nothing behind it has overrun. A plan can give a box or
region by hand for any field.

Writes to --out (default <project>/build/graphic_test/):
  test_plan.json        the plan that ran (copy it, edit it, pass it back with --plan)
  contact_sheet.pdf     summary page + every state, labelled PASS / WARN / FAIL
  contact_sheet_N.png   the same pages as images
  results.md, results.json
  frames/               every capture at full size
Exits 1 if any check failed. Needs Pillow; the font check also needs fontTools
(python -m pip install pillow fonttools).
"""
import argparse
import datetime
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time

try:
    from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
except ImportError:
    sys.exit("graphic_test.py needs Pillow: python -m pip install pillow")

BACKDROP = (29, 29, 29)  # the CLI clears captures to #1D1D1D

STRING_CASES = [
    ("empty", ""),
    ("very short", "J"),
    ("long", "MAXIMILIAN WOJCIECHOWSKA-KOWALCZYK"),
    ("very long", "MAXIMILIAN ALEXANDER WOJCIECHOWSKA-KOWALCZYK-ABERNATHY-SMITH"),
    ("wide", "WWWWWWWWWWWWWWWWWW"),
    ("accents", "ÉMILIE NÚÑEZ-ØSTERGÅRD"),
    ("lower case", "jyggpq lower case"),
]
NUMBER_CASES = [0, 1, 2, 3, 10, 99, 999, -1]
COLOR_CASES = [("black", "FF000000"), ("white", "FFFFFFFF")]
CONTRACT_FIELDS = {"onAir", "step", "stepCount"}
SHRINK_CASES = {"long", "very long", "wide"}


# ---------------------------------------------------------------- CLI plumbing

def find_cli(given):
    if given:
        return given
    for c in (shutil.which("rive"),
              os.path.expanduser("~/.rive/bin/rive.exe"),
              os.path.expanduser("~/.rive/bin/rive")):
        if c and os.path.exists(c):
            return c
    sys.exit("rive CLI not found: pass --cli")


def run_commands(cli, project, lines, workdir, tag):
    path = os.path.join(workdir, f"_cmds_{tag}.txt")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines + ["quit"]) + "\n")
    r = subprocess.run([cli, project, f"--commands={path}"], capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    errs = [l for l in r.stdout.splitlines() if l.startswith("err ")]
    if r.returncode != 0 or errs:
        sys.stderr.write(r.stdout[-3000:] + r.stderr[-3000:])
        sys.exit(f"rive --commands failed ({tag}): {errs[:5] or r.returncode}")


def data_dump(cli, project, workdir):
    path = os.path.join(workdir, "_dump.json")
    r = subprocess.run([cli, project, f"--data-dump={path}", "--advance=2"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        sys.exit("data dump failed:\n" + r.stdout[-2000:] + r.stderr[-2000:])
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------- RML parsing

ATTR = re.compile(r'([\w:]+)="([^"]*)"')


def attrs(tag):
    return dict(ATTR.findall(tag))


def rml_files(project):
    out = []
    for root, dirs, files in os.walk(project):
        dirs[:] = [d for d in dirs if d not in ("build", "shots", ".git")]
        out += [os.path.join(root, f) for f in files if f.endswith(".rml")]
    return out


def copy_project(src, dst):
    """Copy a project into the temp folder. Asset paths that leave the project (a package's shared
    ../assets/Font.ttf) would break in the copy, so they are made absolute."""
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("build", "shots", ".git"))
    for fn in rml_files(dst):
        text = open(fn, encoding="utf-8").read()
        rel = os.path.dirname(os.path.join(src, os.path.relpath(fn, dst)))
        def fix(m):
            p = m.group(2)
            if os.path.isabs(p) or not p.replace("\\", "/").startswith("../"):
                return m.group(0)
            return m.group(1) + os.path.abspath(os.path.join(rel, p)).replace("\\", "/") + '"'
        new = re.sub(r'(<\w*Asset\b[^>]*?\bfile=")([^"]+)"', fix, text)
        if new != text:
            open(fn, "w", encoding="utf-8").write(new)


def list_item_models(project):
    """Ids of the view models used only as list items (not also nested as a field)."""
    items, nested = set(), set()
    for fn in rml_files(project):
        text = open(fn, encoding="utf-8").read()
        items.update(attrs(t).get("viewModelId") for t in re.findall(r"<ViewModelInstanceListItem\b[^>]*>", text))
        nested.update(re.findall(r'\bviewModelReferenceId="([^"]+)"', text))
    return items - nested - {None}


def property_paths(project):
    """property id -> field path as the CLI names it (name, or globals/<VM>/<name>). A list
    item's field is "<VM>[]/<name>", so a row's "label" is never taken for the graphic's own."""
    paths, items = {}, list_item_models(project)
    for fn in rml_files(project):
        text = open(fn, encoding="utf-8").read()
        for m in re.finditer(r"<ViewModel\b([^>]*)>(.*?)</ViewModel>", text, re.S):
            vm = attrs(m.group(1))
            glob = vm.get("viewModelType") == "global"
            for p in re.finditer(r"<ViewModelProperty\w*\b([^>]*)/?>", m.group(2)):
                a = attrs(p.group(1))
                if "id" in a and "name" in a:
                    paths[a["id"]] = (f"globals/{vm.get('name')}/{a['name']}" if glob else
                                      f"{vm.get('name')}[]/{a['name']}" if vm.get("id") in items else a["name"])
    return paths


def nested_fields(project):
    """Field path -> sourcePathIds of the fields of nested view models, however deep:
    "card1/label" -> "1:1-1:21-3:10". A field under a name starting with _ is internal."""
    models = {}
    for fn in rml_files(project):
        for m in re.finditer(r"<ViewModel\b([^>]*)>(.*?)</ViewModel>", open(fn, encoding="utf-8").read(), re.S):
            vm = attrs(m.group(1))
            models[vm.get("id")] = (vm, [attrs(p.group(1)) for p in
                                         re.finditer(r"<ViewModelProperty\w*\b([^>]*)/?>", m.group(2))])
    found = {}

    def walk(vm_id, path, ids, seen):
        for p in models[vm_id][1]:
            name, child = p.get("name", ""), p.get("viewModelReferenceId")
            if not name or "id" not in p or name.startswith("_"):
                continue
            if child in models and child not in seen:
                walk(child, f"{path}{name}/", f"{ids}-{p['id']}", seen | {child})
            elif ids != vm_id:
                found[path + name] = f"{ids}-{p['id']}"

    inner = {p.get("viewModelReferenceId") for _, props in models.values() for p in props}
    for vm_id, (vm, _) in models.items():
        if vm_id not in inner:
            glob = vm.get("viewModelType") == "global"
            walk(vm_id, f"globals/{vm.get('name')}/" if glob else "", vm_id, {vm_id})
    return found


def anim_frames(project, name, fallback):
    for fn in rml_files(project):
        for m in re.finditer(r"<LinearAnimation\b([^>]*)>", open(fn, encoding="utf-8").read()):
            a = attrs(m.group(1))
            if a.get("name") == name and "duration" in a:
                fps = float(a.get("fps", 60))
                return max(1, round(float(a["duration"]) * 60 / fps / 2))
    return fallback


def box_palette(i):
    return ((i * 53 + 211) % 256, (i * 97 + 31) % 256, (i * 151 + 173) % 256)


def make_boxmap_project(project, paths, tmp):
    """Copy the project with a coloured rectangle drawn over every fixed-size bound text box.
    Returns (copy dir, [(colour, [field paths], text name, sizing)])."""
    dst = os.path.join(tmp, "boxmap")
    copy_project(project, dst)
    boxes = []
    for fn in rml_files(dst):
        text = open(fn, encoding="utf-8").read()
        out, pos = [], 0
        for m in re.finditer(r"<Text\b([^>]*?)(/?)>", text):
            a = attrs(m.group(1))
            sizing = a.get("sizingValue", "autoWidth")
            if sizing not in ("fixed", "2", "autoHeight", "1") or m.group(2):
                continue
            end = text.find("</Text>", m.end())
            body = text[m.end():end]
            fields = [paths[b.split("-")[-1]] for b in
                      re.findall(r'<DataBindContext\b[^>]*sourcePathIds="([^"]+)"[^>]*propertyKey="268"', body)
                      if b.split("-")[-1] in paths]
            if not fields:
                continue
            col = box_palette(len(boxes))
            boxes.append((col, fields, a.get("name", "?"), "fixed" if sizing in ("fixed", "2") else "autoHeight"))
            h = a.get("height", "0") if sizing in ("fixed", "2") else "4000"
            xf = " ".join(f'{k}="{a[k]}"' for k in ("x", "y", "rotation", "scaleX", "scaleY") if k in a)
            line_start = text.rfind("\n", 0, m.start()) + 1
            indent = text[line_start:m.start()]
            if indent.strip():  # markup before <Text> on its line (RML needn't be one tag per line)
                indent = ""
            shape = (f'<Shape {xf} name="__box{len(boxes)}">'
                     f'<Rectangle originX="{a.get("originX", "0")}" originY="{a.get("originY", "0")}" '
                     f'width="{a.get("width", "0")}" height="{h}"/>'
                     f'<Fill><SolidColor colorValue="FF{col[0]:02X}{col[1]:02X}{col[2]:02X}"/></Fill></Shape>\n{indent}')
            out.append(text[pos:m.start()] + shape)
            pos = m.start()
        out.append(text[pos:])
        open(fn, "w", encoding="utf-8").write("".join(out))
    return dst, boxes


ENGINE_LIMITS = [  # (RML type, status, why) for features the engine's immediate renderer can't draw
    ("LayerMask", "FAIL", "the engine draws a layer mask's layer unmasked (immediate renderer): use a ClippingShape"),
    ("BitmapCache", "WARN", "cache-as-bitmap doesn't draw as authored in the engine: check the engine snapshot"),
    ("Mesh", "WARN", "nested artboards on meshes don't draw as authored in the engine: check the engine snapshot"),
]


def engine_limits(project):
    """Features the RENDERER_CONTRACT (5.3) says the engine draws differently, found in the RML."""
    found = []
    for fn in rml_files(project):
        text = open(fn, encoding="utf-8").read()
        for typ, status, why in ENGINE_LIMITS:
            tags = re.findall(rf"<{typ}\b([^>]*)>", text)
            if typ == "BitmapCache":
                tags = [t for t in tags if 'cacheEnabled="false"' not in t and 'cacheEnabled="0"' not in t]
            if tags:
                names = [attrs(t).get("name") for t in tags if attrs(t).get("name")]
                found.append((typ, status, why, len(tags), os.path.basename(fn), names))
    return found


def make_unclipped_project(project, tmp):
    """Copy the project with clipping removed and text truncation switched off, so text
    that a mask or a clipped text box hides can still be measured. Everything but text is
    made invisible too: without its clips, a panel that waits hidden behind a wipe (a shot
    clock, an injury panel) would draw over other text and hide its glyphs from the diff.
    The copy is only ever used to measure text, so nothing else needs to show."""
    dst = os.path.join(tmp, "unclipped")
    copy_project(project, dst)
    for fn in rml_files(dst):
        text = open(fn, encoding="utf-8").read()
        text = re.sub(r"<ClippingShape\b[^>]*/>", "", text)
        text = re.sub(r"<ClippingShape\b[^>]*>.*?</ClippingShape>", "", text, flags=re.S)
        text = re.sub(r'overflowValue="(clipped|hidden|ellipsis|1|2|3)"', 'overflowValue="visible"', text)
        text = _only_text_visible(text)
        open(fn, "w", encoding="utf-8").write(text)
    return dst


def _white_paint(m):
    """A text's SolidColor or GradientStop made white, keeping its alpha; its colour binds are
    dropped. Dark text would hardly differ from the dark backdrop once its panel is gone."""
    a = attrs(m.group(2))
    alpha = str(a.get("colorValue", "FF"))[:2] if len(str(a.get("colorValue", ""))) == 8 else "FF"
    a["colorValue"] = alpha + "FFFFFF"
    return f"<{m.group(1)} " + " ".join(f'{k}="{v}"' for k, v in a.items()) + "/>"


def _only_text_visible(text):
    """Every paint outside <Text> made transparent (with the colour keys that animate it), and
    every image emptied, so only text draws. Text is painted white, so it shows on the backdrop."""
    paint = re.compile(r"<(SolidColor|GradientStop)\b([^>]*?)(?:/>|>.*?</\1>)", re.S)
    spans = [(m.start(), text.find("</Text>", m.end())) for m in re.finditer(r"<Text\b[^>]*[^/]>", text)]
    in_text = lambda pos: any(a <= pos < b for a, b in spans)
    ids = {"in": set(), "out": set()}
    for m in paint.finditer(text):
        ids["in" if in_text(m.start()) else "out"].add(attrs(m.group(2)).get("id"))
    hidden_ids, text_ids = ids["out"] - {None}, ids["in"] - {None}
    text = paint.sub(lambda m: _white_paint(m) if in_text(m.start()) else _clear_paint(m), text)
    # an image draws nothing without its asset (and its asset binding)
    def empty_image(m):
        block = re.sub(r'\sassetId="[^"]*"', "", m.group(0), count=1)
        return re.sub(r'<DataBindContext\b[^>]*propertyKey="206"[^>]*/>', "", block)
    text = re.sub(r"<Image\b[^>]*/>|<Image\b[^>]*[^/]>.*?</Image>", empty_image, text, flags=re.S)
    # colour keys on those paints would bring them back (or darken the text again)
    def clear_keys(m):
        oid = attrs(m.group(1)).get("objectId")
        if oid in hidden_ids:
            return re.sub(r'(<KeyFrameColor\b[^>]*\bvalue=")[0-9A-Fa-f]{2}', r"\g<1>00", m.group(0))
        if oid in text_ids:
            return re.sub(r'(<KeyFrameColor\b[^>]*\bvalue="[0-9A-Fa-f]{2})[0-9A-Fa-f]{6}', r"\g<1>FFFFFF", m.group(0))
        return m.group(0)
    return re.sub(r"<KeyedObject\b([^>]*)>.*?</KeyedObject>", clear_keys, text, flags=re.S)


TEXT_BIND = re.compile(r'<DataBindContext\b[^>]*sourcePathIds="([^"]+)"[^>]*propertyKey="268"')


def _clear_paint(m):
    """A SolidColor or GradientStop made fully transparent; its colour binds are dropped."""
    a = {k: v for k, v in attrs(m.group(2)).items() if k != "colorValue"}
    a["colorValue"] = "00000000"
    return f"<{m.group(1)} " + " ".join(f'{k}="{v}"' for k, v in a.items()) + "/>"


def text_relays(project, paths):
    """field path -> set of reverse-bound targets ("1:1-1:21-6:13") for the flat-field relay
    pattern: a hidden text run bound forward to the field and reverse-bound into a component's
    view model. The visible text is then inside the component, bound to the target's last id.
    A field of a nested view model ("card1/label") needs no relay: it is its own target."""
    relays = {path: {ids} for path, ids in nested_fields(project).items()}
    for fn in rml_files(project):
        for run in re.findall(r"<TextValueRun\b.*?</TextValueRun>", open(fn, encoding="utf-8").read(), re.S):
            fwd, rev = [], []
            for b in re.finditer(r"<DataBindContext\b([^>]*)/?>", run):
                a = attrs(b.group(1))
                if a.get("propertyKey") != "268" or "sourcePathIds" not in a:
                    continue
                (rev if a.get("direction") == "true" else fwd).append(a["sourcePathIds"])
            for f in fwd:
                p = paths.get(f.split("-")[-1])
                if p:
                    relays.setdefault(p, set()).update(rev)
    return relays


def _ghost_texts(text, want):
    """Paint transparent every <Text> whose text binds satisfy want(list of sourcePathIds)."""
    paint = re.compile(r"<(SolidColor|GradientStop)\b([^>]*?)(?:/>|>.*?</\1>)", re.S)
    out, pos = [], 0
    for m in re.finditer(r"<Text\b([^>]*?)(/?)>", text):
        if m.group(2) or m.start() < pos:
            continue
        end = text.find("</Text>", m.end())
        body = text[m.end():end]
        binds = TEXT_BIND.findall(body)
        if not binds or not want(binds):
            continue
        out.append(text[pos:m.end()] + paint.sub(_clear_paint, body))
        pos = end
    out.append(text[pos:])
    return "".join(out)


def _clone_component(files, artboard_id, inner_id, major):
    """Copy component artboard `artboard_id` with fresh ids (major:n), its text bound to
    inner_id ghosted, into the file that holds it. Returns the copy's id, or None."""
    for fn, text in files.items():
        m = re.search(r'<Artboard\b[^>]*\bid="%s".*?</Artboard>' % re.escape(artboard_id), text, re.S)
        if not m:
            continue
        block = m.group(0)
        ids = set(re.findall(r'\bid="(\d+:\d+)"', block))
        remap = {old: f"{major}:{n + 1}" for n, old in enumerate(sorted(ids))}
        def sub_attr(a):
            if a.group(1) in ("sourcePathIds", "dataBindPathIds"):
                return a.group(0)
            v = re.sub(r"\d+:\d+", lambda t: remap.get(t.group(0), t.group(0)), a.group(2))
            return f'{a.group(1)}="{v}"'
        copy = re.sub(r'(\w+)="([^"]*)"', sub_attr, block)
        copy = re.sub(r'(<Artboard\b[^>]*\bname=")([^"]*)"', r'\1\2 ghost"', copy, count=1)
        copy = _ghost_texts(copy, lambda binds: any(b.split("-")[-1] == inner_id for b in binds))
        files[fn] = text[:m.end()] + "\n" + copy + text[m.end():]
        return remap[artboard_id]
    return None


def make_ghost_project(src, name, fields, paths, tmp):
    """Copy src with the text bound to `fields` (a set of field paths; None = every bound text)
    painted fully transparent. The text still lays out, so a panel that hugs it keeps its size.
    Diffing a render against the same render in this copy isolates exactly that text's pixels;
    blanking the field instead would also shrink a hugging panel and read as overrun.
    A field relayed into a component placement (text_relays) is followed: that placement is
    pointed at a copy of the component with the relayed text ghosted, so other placements of
    the same component keep their text."""
    dst = os.path.join(tmp, name)
    if os.path.exists(dst):
        shutil.rmtree(dst)
    copy_project(src, dst)
    files = {fn: open(fn, encoding="utf-8").read() for fn in rml_files(dst)}
    if fields is None:
        want = lambda binds: True
    else:
        fields = set(fields)
        nested = {ids for path, ids in nested_fields(dst).items() if path in fields}
        want = lambda binds: bool({paths.get(b.split("-")[-1]) for b in binds} & fields or nested & set(binds))
    for fn in files:
        files[fn] = _ghost_texts(files[fn], want)
    if fields is not None:
        relays = text_relays(dst, paths)
        major = 1 + max((int(i.split(":")[0]) for t in files.values()
                         for i in re.findall(r'\bid="(\d+):\d+"', t)), default=0)
        for f in fields:
            for target in relays.get(f, ()):
                nest, inner = target.rsplit("-", 1)
                for fn in list(files):
                    for m in re.finditer(r'<NestedArtboard\w*\b[^>]*>', files[fn]):
                        a = attrs(m.group(0))
                        if a.get("dataBindPathIds") != nest or "artboardId" not in a:
                            continue
                        new_id = _clone_component(files, a["artboardId"], inner, major)
                        major += 1
                        if new_id:
                            tag = m.group(0).replace(f'artboardId="{a["artboardId"]}"', f'artboardId="{new_id}"')
                            files[fn] = files[fn].replace(m.group(0), tag, 1)
                        break
    for fn, text in files.items():
        open(fn, "w", encoding="utf-8").write(text)
    return dst


def bound_ids(project):
    """Every view model property id that something in the RML binds to (text, colour, condition...)."""
    ids = set()
    for fn in rml_files(project):
        for b in re.findall(r'sourcePathIds="([^"]+)"', open(fn, encoding="utf-8").read()):
            ids.update(b.split("-")[1:])
    return ids


def find_box(img, col, tol=6):
    r, g, b = img.split()
    m = None
    for band, c in ((r, col[0]), (g, col[1]), (b, col[2])):
        bm = band.point(lambda v, c=c: 255 if abs(v - c) <= tol else 0)
        m = bm if m is None else ImageChops.darker(m, bm)
    return m.getbbox()  # (x0, y0, x1, y1) exclusive, or None


# ---------------------------------------------------------------- fonts

# Standard English: printable ASCII plus typographic quotes, dashes and the ellipsis. A font
# that can't draw one of these fails; anything else (accents, other Latin letters) warns.
ENGLISH = set(chr(c) for c in range(0x20, 0x7F)) | set("‘’“”–—…")
CHARSET = ("".join(chr(c) for c in range(0x20, 0x7F)) + "".join(chr(c) for c in range(0xC0, 0x180))
           + "‘’“”–—«»¡¿")


def field_fonts(project, paths):
    """field path -> set of font files used by the text bound to it."""
    assets, out, nested = {}, {}, nested_fields(project)
    for fn in rml_files(project):
        text = open(fn, encoding="utf-8").read()
        for m in re.finditer(r"<FontAsset\b([^>]*)/?>", text):
            a = attrs(m.group(1))
            if "id" in a and "file" in a:
                assets[a["id"]] = os.path.join(os.path.dirname(fn), a["file"])
    for fn in rml_files(project):
        text = open(fn, encoding="utf-8").read()
        for m in re.finditer(r"<Text\b[^>]*?>(.*?)</Text>", text, re.S):
            body = m.group(1)
            fonts = {assets[i] for i in re.findall(r'fontAssetId="([^"]+)"', body) if i in assets}
            for b in re.findall(r'<DataBindContext\b[^>]*sourcePathIds="([^"]+)"[^>]*propertyKey="268"', body):
                pid = b.split("-")[-1]
                if pid in paths:
                    out.setdefault(paths[pid], set()).update(fonts)
                for path, ids in nested.items():
                    if ids.split("-")[-1] == pid:
                        out.setdefault(path, set()).update(fonts)
    return out


def reflects(component):
    """True if a component's transform mirrors it (negative determinant). A 180° turn doesn't."""
    t = getattr(component, "transform", None)
    return bool(t) and t[0][0] * t[1][1] - t[0][1] * t[1][0] < 0


def font_report(path):
    """{'missing': chars not in the font, 'nested': chars Rive draws without their accent}.
    Rive drops a composite glyph's component when that component is itself a composite
    with a mirrored part (negative determinant; 180° turns are fine). Seen with Nohemi, whose acute is a mirrored
    grave, so É Ú Á lose their accents. Plain nested composites (Montserrat's
    acutecomb.case) and one-level mirrors (Nohemi's parenright) draw correctly."""
    try:
        from fontTools.ttLib import TTFont
    except ImportError:
        return None
    f = TTFont(path)
    cmap = f.getBestCmap()
    glyf = f["glyf"] if "glyf" in f else None
    missing, nested = [], []
    for ch in CHARSET:
        g = cmap.get(ord(ch))
        if g is None:
            if ch != " ":
                missing.append(ch)
        elif glyf is not None and glyf[g].isComposite() and any(
                glyf[c.glyphName].isComposite() and any(reflects(cc) for cc in glyf[c.glyphName].components)
                for c in glyf[g].components):
            nested.append(ch)
    return {"missing": "".join(missing), "nested": "".join(nested)}


# ---------------------------------------------------------------- image checks

def load(p):
    return Image.open(p).convert("RGB")


def diffmask(a, b, thr=24):
    d = ImageChops.difference(a, b)
    r, g, bb = d.split()
    return ImageChops.lighter(ImageChops.lighter(r, g), bb).point(lambda v: 255 if v > thr else 0)


def count(mask):
    return mask.histogram()[255]


def graphic_mask(img):
    return diffmask(img, Image.new("RGB", img.size, BACKDROP), 8)


def cut(mask, rect):
    m = mask.copy()
    ImageDraw.Draw(m).rectangle(rect, fill=0)
    return m


def keep(mask, rect):
    m = Image.new("L", mask.size, 0)
    m.paste(mask.crop(rect), rect[:2])
    return m


# ---------------------------------------------------------------- the plan

COMBO_SETS = [  # (name, string case, number value)
    ("all very short", "very short", 0),
    ("all default", None, None),
    ("all long", "long", 99),
    ("all very long", "very long", 999),
    ("all wide", "wide", 999),
    ("all accents", "accents", 10),
]


def make_combos(fields, n_random=6, seed=1):
    """Every text field set at once: the same extreme in all of them, then seeded random
    mixes of each field's own cases. Stored in the plan, so a run can be repeated or edited."""
    textf = [f for f in fields if f["type"] in ("string", "number")]
    combos = []
    for name, scase, num in COMBO_SETS:
        values, cases = {}, {}
        for f in textf:
            if scase is None:
                values[f["path"]], cases[f["path"]] = f.get("default"), "default"
                continue
            if f["type"] == "number":
                values[f["path"]], cases[f["path"]] = num, str(num)
                continue
            c = next((c for c in f["cases"] if c["name"] == scase), None)
            if c is not None:
                values[f["path"]], cases[f["path"]] = c["value"], c["name"]
        combos.append({"name": name, "values": values, "cases": cases})
    rng = random.Random(seed)
    for n in range(1, n_random + 1):
        values, cases = {}, {}
        for f in textf:
            c = rng.choice(f["cases"])
            values[f["path"]], cases[f["path"]] = c["value"], c["name"]
        combos.append({"name": f"random mix {n}", "values": values, "cases": cases})
    return combos


def build_plan(dump, project, size):
    fields = []

    def add(path, p):
        t = p["type"]
        entry = {"path": path, "type": t, "default": p.get("value"), "box": None}
        if t == "string":
            entry["cases"] = [{"name": n, "value": v} for n, v in STRING_CASES]
        elif t == "number":
            entry["cases"] = [{"name": str(v), "value": v} for v in NUMBER_CASES]
        elif t == "color":
            entry["cases"] = [{"name": n, "value": v} for n, v in COLOR_CASES]
        elif t == "enum":
            entry["cases"] = [{"name": v, "value": v} for v in p.get("values", [])]
        elif t == "boolean":
            entry["cases"] = [{"name": "true", "value": True}, {"name": "false", "value": False}]
        elif t == "trigger":
            entry["cases"] = [{"name": "fire", "value": True}]
        else:
            return
        fields.append(entry)

    def add_all(properties, prefix=""):
        for p in properties:
            if p["name"].startswith("_"):
                continue
            if p["type"] == "viewModel":  # a nested group: card1 -> card1/label, card1/photo
                add_all((p.get("value") or {}).get("properties", []), prefix)
            else:
                add(prefix + p["path"], p)

    add_all(p for p in dump["viewModel"]["properties"] if p["name"] not in CONTRACT_FIELDS)
    for g in dump.get("globals", []):
        add_all(g["properties"], f"globals/{g['viewModel']}/")
    w, h = size
    return {
        "graphic": os.path.basename(os.path.abspath(project)),
        "timing": {
            "cuedFrames": 30,
            "inMidFrames": anim_frames(project, "In", 15),
            "outMidFrames": anim_frames(project, "Out", 15),
            "stepMidFrames": 10,
            "settle": "2s",
        },
        "safeArea": [round(w * 0.05), round(h * 0.05), round(w * 0.95) - 1, round(h * 0.95) - 1],
        "overrun": {"tolerancePx": 3, "minPixels": 6, "shrinkWarn": 0.5},
        "performance": {"warnPct": 50, "failPct": 100},
        "fields": fields,
    }


def stepcount(dump):
    for p in dump["viewModel"]["properties"]:
        if p["name"] == "stepCount":
            return max(1, int(p.get("value") or 1))
    return 1


def fmt(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    return str(v)


# ---------------------------------------------------------------- contact sheet

def font(size, bold=False):
    names = (["segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"] if bold
             else ["segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"])
    for n in names:
        try:
            return ImageFont.truetype(n, size)
        except OSError:
            pass
    try:
        return ImageFont.load_default(size)
    except TypeError:
        return ImageFont.load_default()


BADGE = {"PASS": (34, 160, 80), "WARN": (230, 150, 20), "FAIL": (210, 40, 40), "INFO": (110, 110, 120)}


def fit_text(draw, text, f, width):
    if draw.textlength(text, font=f) <= width:
        return text
    while text and draw.textlength(text + "…", font=f) > width:
        text = text[:-1]
    return text + "…"


def make_tile(r, crop, tw):
    img = load(r["frame"])
    over = ImageDraw.Draw(img)
    for b in r.get("boxes", []):
        over.rectangle(b, outline=(0, 220, 255), width=2)
    if r.get("overrun_mask") is not None:
        red = Image.new("RGB", img.size, (255, 0, 60))
        img.paste(red, (0, 0), r["overrun_mask"])
        bb = r["overrun_mask"].getbbox()
        if bb:
            over.rectangle([bb[0] - 4, bb[1] - 4, bb[2] + 4, bb[3] + 4], outline=(255, 0, 60), width=4)
    img = img.crop(crop)
    th = round(img.height * tw / img.width)
    img = img.resize((tw, th), Image.LANCZOS)
    pad, lh = 10, 22
    tile = Image.new("RGB", (tw, th + 3 * lh + 2 * pad), (245, 245, 247))
    tile.paste(img, (0, 0))
    d = ImageDraw.Draw(tile)
    fb, fr = font(17, True), font(16)
    y = th + pad - 2
    col = BADGE[r["status"]]
    bw = d.textlength(r["status"], font=fb) + 16
    d.rounded_rectangle([tw - bw - pad, y, tw - pad, y + lh], 5, fill=col)
    d.text((tw - bw - pad + 8, y + 1), r["status"], font=fb, fill=(255, 255, 255))
    d.text((pad, y), fit_text(d, r["label"], fb, tw - bw - 3 * pad), font=fb, fill=(20, 20, 30))
    if r.get("value") is not None:
        d.text((pad, y + lh), fit_text(d, f"“{r['value']}”", fr, tw - 2 * pad), font=fr, fill=(60, 60, 70))
    d.text((pad, y + 2 * lh), fit_text(d, r.get("note", ""), fr, tw - 2 * pad), font=fr,
           fill=col if r["status"] in ("FAIL", "WARN") else (90, 90, 100))
    return tile


def contact_sheet(results, plan, crop, out, stamp, freport, cols=3, tw=600):
    pw = cols * tw + (cols + 1) * 24
    page_h = 2400
    pages, page, y = [], None, 0

    def new_page():
        nonlocal page, y
        page = Image.new("RGB", (pw, page_h), (255, 255, 255))
        d = ImageDraw.Draw(page)
        d.text((24, 18), f"{plan['graphic']}: graphic test", font=font(30, True), fill=(20, 20, 30))
        d.text((24, 58), f"{stamp}   ·   page {len(pages) + 2}", font=font(18), fill=(90, 90, 100))
        pages.append(page)
        y = 100

    sections = []
    for r in results:
        if r.get("frame") is None:
            continue
        if not sections or sections[-1][0] != r["section"]:
            sections.append((r["section"], []))
        sections[-1][1].append(r)
    new_page()
    for name, rs in sections:
        tiles = [make_tile(r, crop, tw) for r in rs]
        th = max(t.height for t in tiles)
        if y + 50 + th > page_h:
            new_page()
        ImageDraw.Draw(page).text((24, y + 8), name, font=font(24, True), fill=(20, 20, 30))
        y += 50
        for i in range(0, len(tiles), cols):
            if y + th > page_h:
                new_page()
            for j, t in enumerate(tiles[i:i + cols]):
                page.paste(t, (24 + j * (tw + 24), y))
            y += th + 24
        y += 10

    # summary page first
    counts = {s: sum(1 for r in results if r["status"] == s) for s in BADGE}
    summ = Image.new("RGB", (pw, page_h), (255, 255, 255))
    d = ImageDraw.Draw(summ)
    d.text((24, 18), f"{plan['graphic']}: graphic test", font=font(30, True), fill=(20, 20, 30))
    d.text((24, 58), f"{stamp}   ·   page 1", font=font(18), fill=(90, 90, 100))
    x = 24
    for s in ("FAIL", "WARN", "PASS", "INFO"):
        label = f"{counts[s]} {s}"
        w = d.textlength(label, font=font(26, True)) + 28
        d.rounded_rectangle([x, 100, x + w, 144], 8, fill=BADGE[s])
        d.text((x + 14, 106), label, font=font(26, True), fill=(255, 255, 255))
        x += w + 16
    verdict = "FAILED" if counts["FAIL"] else "PASSED"
    d.text((x + 16, 106), f"Overall: {verdict}", font=font(26, True), fill=BADGE["FAIL" if counts["FAIL"] else "PASS"])
    y = 170
    d.text((24, y), "What was tested", font=font(22, True), fill=(20, 20, 30))
    y += 34
    t = plan["timing"]
    for line in [
        f"Transport: cued, In midway (frame {t['inMidFrames']}), every step settled and mid-change, Out midway, out, second In.",
        "Every operator and memory map field at the steps where it shows: strings (empty, very short, long, very long, wide, accented,",
        "lower case), numbers, colours, every enum value, both booleans, each trigger.",
        f"All text together: every text field at once (all very short, default, long, very long, wide, accented, and {sum(1 for c in plan['combos'] if c['name'].startswith('random'))} random mixes).",
        "FAIL: text outside its box (cyan outline), off the graphic onto nothing, outside title safe, or running into other text.",
        f"Shrink below {int(plan['overrun']['shrinkWarn'] * 100)}% of default size = WARN (check legibility). Overrun pixels are tinted red.",
    ]:
        d.text((40, y), line, font=font(17), fill=(50, 50, 60))
        y += 26
    perf = [r for r in results if r["section"] in ("Engine compatibility", "Performance")]
    if perf:
        y += 16
        gpu = next((r["perf"].get("gpu") for r in perf if r.get("perf", {}).get("gpu")), None)
        d.text((24, y), "Engine compatibility and performance" + (f"   ({gpu})" if gpu else ""),
               font=font(22, True), fill=(20, 20, 30))
        y += 36
        for r in perf:
            d.rounded_rectangle([40, y, 100, y + 24], 4, fill=BADGE[r["status"]])
            d.text((46, y + 2), r["status"], font=font(15, True), fill=(255, 255, 255))
            d.text((112, y + 1), r["label"], font=font(17, True), fill=(30, 30, 40))
            d.text((420, y + 1), fit_text(d, r["note"], font(17), pw - 460), font=font(17), fill=(50, 50, 60))
            y += 30
    y += 16
    d.text((24, y), "Fonts", font=font(22, True), fill=(20, 20, 30))
    y += 34
    for fp, rep in sorted(freport.items()):
        if rep is None:
            line = f"{os.path.basename(fp)}: not checked (python -m pip install fonttools)"
        else:
            parts = []
            if rep["nested"]:
                parts.append(f"drawn WITHOUT accents in Rive: {rep['nested']}")
            if rep["missing"]:
                parts.append(f"missing: {rep['missing']}")
            line = f"{os.path.basename(fp)}: " + ("; ".join(parts) if parts else "every Latin-1 / Latin Extended-A character draws")
        d.text((40, y), fit_text(d, line, font(17), pw - 80), font=font(17),
               fill=(210, 40, 40) if rep and set(rep["nested"] + rep["missing"]) & ENGLISH
               else (230, 150, 20) if rep and (rep["nested"] or rep["missing"]) else (50, 50, 60))
        y += 26
    y += 16
    issues = [r for r in results if r["status"] in ("FAIL", "WARN")]
    d.text((24, y), "Failures and warnings" if issues else "No failures or warnings",
           font=font(22, True), fill=(20, 20, 30))
    y += 36
    for r in issues:
        if y > page_h - 40:
            d.text((40, y), f"… and {len(issues) - issues.index(r)} more (see results.md)", font=font(17), fill=(50, 50, 60))
            break
        d.rounded_rectangle([40, y, 100, y + 24], 4, fill=BADGE[r["status"]])
        d.text((46, y + 2), r["status"], font=font(15, True), fill=(255, 255, 255))
        v = f" “{r['value']}”" if r.get("value") is not None else ""
        d.text((112, y + 1), fit_text(d, f"{r['section']} · {r['label']}{v}: {r.get('note', '')}", font(17), pw - 150),
               font=font(17), fill=(30, 30, 40))
        y += 30
    pages.insert(0, summ.crop((0, 0, pw, min(page_h, y + 40))))
    pages[-1] = pages[-1].crop((0, 0, pw, y + 10))
    for f in os.listdir(out):
        if re.match(r"contact_sheet(_\d+)?\.(png|pdf)$", f):
            os.remove(os.path.join(out, f))
    for i, p in enumerate(pages, 1):
        p.save(os.path.join(out, f"contact_sheet_{i}.png"))
    pages[0].save(os.path.join(out, "contact_sheet.pdf"), save_all=True, append_images=pages[1:], resolution=150)
    return len(pages)


# ---------------------------------------------------------------- renderers
# Both render the same two things: the transport sequence, and a list of cases. A case is
# {"shot": png path, "set": [(field path, value, type)], "step": n, "fire": field path or None,
#  "reveal": trigger path (optional)}: LOAD with the values, take it on air, move to step n, fire
# the reveal trigger and let it settle (a part such as a shot clock that only shows after its own
# trigger), optionally fire a trigger, capture.

def trigger_path(name):
    """--in-trigger / --out-trigger value -> plan field path. 'Bout/in' or 'globals/Bout/in' is a
    memory map (global) trigger; a bare name ('flash') is a trigger of the graphic's view model."""
    if not name:
        return None
    name = name.strip()
    if name.startswith("globals/"):
        return name
    return "globals/" + name if "/" in name else name


def fire_cmd(path):
    """CLI batch line that fires a trigger field."""
    return f"data {path}=true"


def tr_in(t):
    """CLI lines that take the graphic in: the plan's In trigger, or onAir."""
    tp = t.get("transport") or {}
    return [fire_cmd(tp["in"])] if tp.get("in") else ["data onAir=true"]


def tr_out(t):
    tp = t.get("transport") or {}
    return [fire_cmd(tp["out"])] if tp.get("out") else ["data onAir=false"]


def settle_seconds(v):
    v = str(v).strip()
    if v.endswith("ms"):
        return float(v[:-2]) / 1000
    if v.endswith("s"):
        return float(v[:-1])
    return float(v) / 60


class CliRenderer:
    label = "Rive CLI (headless)"

    def __init__(self, cli, tmp, timing, transport=None):
        self.cli, self.tmp, self.t = cli, tmp, timing
        self.tp = {"transport": transport or {}}
        self.alpha, self.errors = {}, {}

    def transport(self, project, F, steps):
        t, settle = self.t, self.t["settle"]
        cmds = [f"advance {t['cuedFrames']}", f"screenshot {F('t_cued')}",
                *tr_in(self.tp), f"advance {t['inMidFrames']}", f"screenshot {F('t_in_mid')}",
                f"advance {settle}", f"screenshot {F('t_step0')}"]
        for k in range(1, steps):
            cmds += [f"data step={k}", f"advance {t['stepMidFrames']}", f"screenshot {F(f't_step{k}_mid')}",
                     f"advance {settle}", f"screenshot {F(f't_step{k}')}"]
        cmds += [*tr_out(self.tp), f"advance {t['outMidFrames']}", f"screenshot {F('t_out_mid')}",
                 f"advance {settle}", f"screenshot {F('t_out')}",
                 "data step=0", *tr_in(self.tp), f"advance {settle}", f"screenshot {F('t_reIn')}"]
        run_commands(self.cli, project, cmds, self.tmp, "transport")

    def cases(self, project, specs, tag):
        settle, cmds = self.t["settle"], []
        for sp in specs:
            cmds.append("reload")
            cmds += [f"data {p}={fmt(v)}" for p, v, _ in sp["set"]]
            cmds += [*tr_in(self.tp), f"advance {settle}"]
            if sp["step"]:
                cmds += [f"data step={sp['step']}", f"advance {settle}"]
            if sp.get("reveal"):  # a trigger that shows the part this case's field is in
                cmds += [fire_cmd(sp["reveal"]), f"advance {settle}"]
            if sp.get("fire"):
                cmds += [f"data {sp['fire']}=true", "advance 3"]
            cmds.append(f"screenshot {sp['shot']}")
        if cmds:
            run_commands(self.cli, project, cmds, self.tmp, tag)


def worst_values(plan, ftype):
    """The 'all very long' combination as (path, value, type) triples: the heaviest text."""
    cb = next((c for c in plan.get("combos", []) if c["name"] == "all very long"), None)
    return [(p, v, ftype[p]) for p, v in (cb or {}).get("values", {}).items() if p in ftype]


def cli_performance(cli, project, plan, ftype):
    """Headless render times on this machine from `rive --bench`: indicative only."""
    rows = []
    for name, vals in (("on air, default data", []), ("on air, all very long", worst_values(plan, ftype))):
        take = "--data=" + tr_in(plan)[0][5:]  # "data X=true" -> "--data=X=true"
        cmd = [cli, project, "--bench=300", take] + [f"--data={p}={fmt(v)}" for p, v, _ in vals]
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        m = re.search(r"bench render: mean ([\d.]+)ms p50 ([\d.]+)ms p95 ([\d.]+)ms max ([\d.]+)ms", r.stdout + r.stderr)
        if m:
            mean, _, p95, mx = (float(x) for x in m.groups())
            rows.append({"phase": f"CLI render, {name}", "cpuAvg": mean, "cpuMax": mx, "p95": p95,
                         "budget": 1000 / 59.94, "source": "cli"})
    return rows


class EngineRenderer:
    """Renders through a running VECTOR CG test engine over its REST API. LOAD replaces
    whatever is loaded, so never point this at an engine that is on air."""
    LOCKOUT = 0.85

    def __init__(self, api, cli, tmp, timing, settle_s, plan, update_wait=0.2):
        import urllib.request  # noqa: F401  (checked here so the CLI mode never needs it)
        self.api, self.cli, self.tmp, self.t = api.rstrip("/"), cli, tmp, timing
        self.settle = settle_s
        self.alpha, self.errors, self.files = {}, {}, []
        self.tp = plan.get("transport") or {}
        st, status = self.call("GET", "/status")
        if st != 200:
            sys.exit(f"Engine not answering at {self.api} (HTTP {st}). Start the test engine first.")
        app = status["app"]
        if (app.get("mcp") or {}).get("onAirLock"):
            sys.exit(f"The engine at {self.api} has mcp.onAirLock set: it is ON AIR. Nothing was sent to it. "
              "Don't work around the lock or reach this engine another way; ask the user for a test engine.")
        self.label = f"VECTOR CG engine ({app.get('resolution')} {app.get('frameRate')})"
        st, lst = self.call("GET", "/graphics")
        self.folder = lst["folder"]
        # engines with uploads answer 400 to an empty describe; older ones 404/405
        st, _ = self.call("POST", "/graphic/describe", {})
        self.upload = st == 400
        self.update_wait = update_wait
        self.load_ms = []
        self.field_defaults = {f["path"]: self.value(f["default"], f["type"]) for f in plan["fields"]
                               if not f["path"].startswith("globals/")
                               and f["type"] in ("string", "number", "boolean", "color", "enum")}
        self.mm_defaults = {}
        for f in plan["fields"]:
            if f["path"].startswith("globals/") and f["type"] in ("string", "number", "boolean", "color", "enum"):
                self.mm_defaults[f["path"][8:]] = self.value(f["default"], f["type"])
        st, mm = self.call("GET", "/memory-map")
        before = mm.get("values", {}) if st == 200 else {}
        self.mm_restore = {k: before.get(k) for k in self.mm_defaults}
        self.count = 0

    def call(self, method, path, body=None, timeout=40):
        import urllib.error
        import urllib.request
        data = None if body is None else json.dumps(body).encode("utf-8")
        req = urllib.request.Request(self.api + path, data=data, method=method)
        if data is not None:
            req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw, st, ct = r.read(), r.status, r.headers.get("Content-Type", "")
        except urllib.error.HTTPError as e:
            raw, st, ct = e.read(), e.code, e.headers.get("Content-Type", "")
        except OSError as e:
            return 0, {"ok": False, "error": str(e)}
        if ct.startswith("image/"):
            return st, raw
        try:
            return st, json.loads(raw.decode("utf-8") or "{}")
        except ValueError:
            return st, {"ok": False, "error": raw[:200].decode("utf-8", "replace")}

    @staticmethod
    def value(v, typ):
        if typ == "color":
            return "#" + str(v).lstrip("#")
        return v

    def publish(self, project, tag):
        """Build the project (or a variant of it) from a copy. Returns the LOAD source: the
        .riv's bytes as {"data", "name"}, or (older engines) a copy in graphics/test/."""
        src = os.path.join(self.tmp, f"pub_{tag}")
        if os.path.exists(src):
            shutil.rmtree(src)
        copy_project(project, src)
        r = subprocess.run([self.cli, src, "--publish"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        rivs = [f for f in os.listdir(os.path.join(src, "build")) if f.endswith(".riv")] \
            if os.path.isdir(os.path.join(src, "build")) else []
        if r.returncode != 0 or not rivs:
            sys.exit(f"publish failed for the engine ({tag}); is the CLI signed in?\n{r.stdout[-1500:]}{r.stderr[-1500:]}")
        name = f"{os.path.splitext(rivs[0])[0]}__graphic_test_{tag}.riv"
        if self.upload:
            import base64
            with open(os.path.join(src, "build", rivs[0]), "rb") as f:
                return {"data": base64.b64encode(f.read()).decode("ascii"), "name": name}
        os.makedirs(os.path.join(self.folder, "test"), exist_ok=True)
        shutil.copyfile(os.path.join(src, "build", rivs[0]), os.path.join(self.folder, "test", name))
        self.files.append(os.path.join(self.folder, "test", name))
        return {"file": "graphics/test/" + name}

    def cont(self):
        for _ in range(8):
            st, r = self.call("POST", "/graphic/continue")
            if st == 200:
                return True
            if st != 409 or "lockout" not in str(r.get("error", "")):
                return False
            time.sleep(0.2)
        return False

    def fire(self, path):
        if path.startswith("globals/"):
            self.call("PATCH", "/memory-map", {path[8:]: True})
        else:
            self.call("POST", "/graphic/fire", {"field": path})

    def take_in(self):
        """CONTINUE (the In, or with a trigger map just the engine's own on-air state, so
        later CONTINUEs still step), then the In trigger if the plan has one."""
        ok = self.cont()
        if self.tp.get("in"):
            self.fire(self.tp["in"])
        return ok

    def take_out(self):
        """The Out: the last step's CONTINUE, or with a trigger map the Out trigger, then OUT so
        the engine's own state is back to cued."""
        if self.tp.get("out"):
            self.fire(self.tp["out"])
            self.call("POST", "/graphic/out")
            return True
        return self.cont()

    def snap(self, shot):
        import io
        st, png = self.call("GET", "/output/snapshot")
        if st != 200 or not isinstance(png, bytes):
            self.errors[shot] = f"snapshot failed (HTTP {st})"
            Image.new("RGB", (1920, 1080), BACKDROP).save(shot)
            return
        im = Image.open(io.BytesIO(png)).convert("RGBA")
        self.alpha[shot] = im.getchannel("A").getextrema()[1]
        bg = Image.new("RGBA", im.size, BACKDROP + (255,))
        bg.alpha_composite(im)
        bg.convert("RGB").save(shot)

    def load(self, file, fields, mm, shot):
        self.call("POST", "/graphic/unload")
        if mm:
            self.call("PATCH", "/memory-map", mm)
        t0 = time.time()
        st, r = self.call("POST", "/graphic/load", dict(file, fields=fields))
        self.load_ms.append((time.time() - t0) * 1000)
        if st != 200 or not r.get("ok"):
            self.errors[shot] = f"engine refused the LOAD: {r.get('error')}"
            return False
        time.sleep(0.15)
        return True

    def transport(self, project, F, steps):
        file = self.publish(project, "orig")
        self.orig = file
        t, s = self.t, self.settle
        if not self.load(file, {}, dict(self.mm_defaults), F("t_cued")):
            sys.exit(self.errors[F("t_cued")])
        time.sleep(t["cuedFrames"] / 60)
        self.snap(F("t_cued"))
        self.take_in(); time.sleep(t["inMidFrames"] / 60); self.snap(F("t_in_mid"))
        time.sleep(s); self.snap(F("t_step0"))
        for k in range(1, steps):
            time.sleep(self.LOCKOUT)
            self.cont(); time.sleep(t["stepMidFrames"] / 60); self.snap(F(f"t_step{k}_mid"))
            time.sleep(s); self.snap(F(f"t_step{k}"))
        time.sleep(self.LOCKOUT)
        self.take_out(); time.sleep(t["outMidFrames"] / 60); self.snap(F("t_out_mid"))
        time.sleep(s + 0.3); self.snap(F("t_out"))
        self.take_in(); time.sleep(s); self.snap(F("t_reIn"))

    def cases(self, project, specs, tag):
        """One LOAD and one take per step; every case after that is an UPDATE on air:
        all fields (and memory map keys) back to their defaults plus the case's values, so
        nothing carries over. Triggers are fired on air."""
        if not specs:
            return
        file = self.orig if tag.startswith("orig") else self.publish(project, tag)
        by_step = {}  # one LOAD per step and reveal trigger: a revealed part stays up for its group
        for sp in specs:
            by_step.setdefault((sp["step"], sp.get("reveal") or ""), []).append(sp)
        for (k, reveal), group in sorted(by_step.items()):
            first = group[0]["shot"]
            if not self.load(file, {}, dict(self.mm_defaults), first):
                for sp in group:
                    self.errors[sp["shot"]] = self.errors[first]
                    Image.new("RGB", (1920, 1080), BACKDROP).save(sp["shot"])
                continue
            self.take_in()
            time.sleep(self.settle)
            for _ in range(k):
                self.cont()
                time.sleep(max(self.settle, self.LOCKOUT))
            if reveal:
                self.fire(reveal)
                time.sleep(self.settle)
            for sp in group:
                fields, mm = dict(self.field_defaults), dict(self.mm_defaults)
                for p, v, typ in sp["set"]:
                    if p.startswith("globals/"):
                        mm[p[8:]] = self.value(v, typ)
                    else:
                        fields[p] = self.value(v, typ)
                if mm:
                    self.call("PATCH", "/memory-map", mm)
                if fields:
                    st, r = self.call("PATCH", "/graphic/fields", fields)
                    if st != 200 or not r.get("ok"):
                        self.errors[sp["shot"]] = f"engine refused the UPDATE: {r.get('error')}"
                time.sleep(self.update_wait)
                if sp.get("fire"):
                    self.fire(sp["fire"])
                    time.sleep(3 / 60)
                self.snap(sp["shot"])
                if sp.get("fire"):
                    time.sleep(self.settle)  # let the trigger's animation finish before the next case
                self.count += 1
                if self.count % 50 == 0:
                    print(f"  engine: {self.count} cases rendered", flush=True)

    def measure(self, seconds):
        """Sample /api/performance (a half-second window) every 0.25 s for this long."""
        st, p0 = self.call("GET", "/performance")
        samples, end = [], time.time() + seconds
        while time.time() < end:
            time.sleep(0.25)
            st, p = self.call("GET", "/performance")
            if st == 200 and p.get("valid"):
                samples.append(p)
        if not samples:
            return None
        p1 = samples[-1]

        def vals(key, sub):
            return [s[key][sub] for s in samples if isinstance(s.get(key), dict) and s[key].get(sub) is not None]

        def delta(key):
            try:
                return p1[key]["total"] - p0[key]["total"]
            except (KeyError, TypeError):
                return 0
        cpu_a, cpu_m, gpu_a, gpu_m = vals("cpuMs", "avg"), vals("cpuMs", "max"), vals("gpuMs", "avg"), vals("gpuMs", "max")
        return {"cpuAvg": sum(cpu_a) / len(cpu_a) if cpu_a else None, "cpuMax": max(cpu_m) if cpu_m else None,
                "gpuAvg": sum(gpu_a) / len(gpu_a) if gpu_a else None, "gpuMax": max(gpu_m) if gpu_m else None,
                "fpsMin": min(s.get("fps") or 0 for s in samples), "budget": p1.get("budgetMs"),
                "skipped": delta("skippedFrames"), "overruns": delta("overruns"), "gpu": p1.get("gpu"),
                "source": "engine"}

    def performance(self, plan, steps, ftype):
        """Play the graphic through once more, measuring each phase, with no snapshots taken."""
        t, rows = self.t, []

        def row(name, m):
            if m:
                m["phase"] = name
                rows.append(m)
        if not self.load(self.orig, {}, dict(self.mm_defaults), "_perf"):
            return rows
        row("loaded, cued", self.measure(1.0))
        self.take_in()
        row("In", self.measure(t["inMidFrames"] * 2 / 60 + 0.5))
        row("on air, default data", self.measure(2.0))
        for k in range(1, steps):
            time.sleep(max(0, self.LOCKOUT - 0.5))
            self.cont()
            row(f"step {k} change", self.measure(max(self.settle, 1.0)))
        worst = worst_values(plan, ftype)
        if worst:
            fields = {p: self.value(v, typ) for p, v, typ in worst if not p.startswith("globals/")}
            mm = {p[8:]: self.value(v, typ) for p, v, typ in worst if p.startswith("globals/")}
            if mm:
                self.call("PATCH", "/memory-map", mm)
            if fields:
                self.call("PATCH", "/graphic/fields", fields)
            row("all very long: the update lands", self.measure(0.75))
            row("all very long: steady", self.measure(1.5))
        for f in plan["fields"]:
            if f["type"] == "trigger":
                self.fire(f["path"])
                row(f"trigger {f['path']}", self.measure(1.0))
        time.sleep(self.LOCKOUT)
        self.take_out()
        row("Out", self.measure(t["outMidFrames"] * 2 / 60 + 0.5))
        if self.load_ms:
            rows.append({"phase": "LOAD (prepare and cue)", "loadMs": sorted(self.load_ms)[len(self.load_ms) // 2],
                         "loadMaxMs": max(self.load_ms), "source": "engine"})
        return rows

    def close(self):
        if self.tp.get("out"):
            self.fire(self.tp["out"])
        self.call("POST", "/graphic/unload")
        self.call("PATCH", "/memory-map", self.mm_restore)
        for f in self.files:
            try:
                os.remove(f)
            except OSError:
                pass


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("--plan", help="a test_plan.json to run instead of the generated one")
    ap.add_argument("--out")
    ap.add_argument("--cli")
    ap.add_argument("--engine", action="store_true",
                    help="render every state and case in a running VECTOR CG test engine instead of the CLI")
    ap.add_argument("--api", default="http://127.0.0.1:8080/api", help="the engine's REST API (with --engine)")
    ap.add_argument("--engine-settle", type=float, default=1.2,
                    help="seconds to wait for an In or a step move in the engine (default 1.2)")
    ap.add_argument("--update-wait", type=float, default=0.2,
                    help="seconds between an UPDATE and its snapshot in the engine (default 0.2)")
    ap.add_argument("--in-trigger", help="trigger that takes this graphic in, instead of onAir/CONTINUE: "
                    "a memory map key such as Bout/in, or a trigger field of the graphic's view model")
    ap.add_argument("--out-trigger", help="trigger that takes this graphic out, instead of onAir/OUT")
    args = ap.parse_args()
    project = os.path.abspath(args.project)
    cli = find_cli(args.cli)
    out = os.path.abspath(args.out or os.path.join(project, "build",
                                                   "graphic_test_engine" if args.engine else "graphic_test"))
    frames = os.path.join(out, "frames")
    os.makedirs(frames, exist_ok=True)
    for f in os.listdir(frames):
        os.remove(os.path.join(frames, f))
    tmp = tempfile.mkdtemp(prefix="graphic_test_")
    try:
        run(project, cli, out, frames, tmp, args.plan, args)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def run(project, cli, out, frames, tmp, plan_path, args):
    dump = data_dump(cli, project, tmp)
    steps = stepcount(dump)
    probe = os.path.join(tmp, "_size.png")
    run_commands(cli, project, [f"screenshot {probe}"], tmp, "size")
    size = Image.open(probe).size
    if plan_path:
        plan = json.load(open(plan_path, encoding="utf-8"))
    else:
        plan = build_plan(dump, project, size)
    # trigger map: In and Out on triggers instead of onAir (flags override the plan's own)
    tp = dict(plan.get("transport") or {})
    if args.in_trigger or args.out_trigger:
        if not (args.in_trigger and args.out_trigger):
            sys.exit("--in-trigger and --out-trigger go together")
        tp = {"in": trigger_path(args.in_trigger), "out": trigger_path(args.out_trigger)}
    if tp:
        known = {f["path"]: f["type"] for f in plan["fields"]}
        for k in ("in", "out"):
            if known.get(tp.get(k)) != "trigger":
                sys.exit(f"{k} trigger {tp.get(k)!r} isn't a trigger of this graphic. Triggers: "
                         + (", ".join(p for p, ty in known.items() if ty == "trigger") or "none"))
        plan["transport"] = tp
        plan["fields"] = [f for f in plan["fields"] if f["path"] not in tp.values()]
    else:
        trig = [f["path"] for f in plan["fields"] if f["type"] == "trigger"]
        ins = [p for p in trig if re.search(r"(^|[/_])in$", p, re.I)]
        outs = [p for p in trig if re.search(r"(^|[/_])out$", p, re.I)]
        if ins and outs:
            print(f"note: this graphic has triggers that look like In/Out ({', '.join(ins + outs)}). If it goes "
                  f"in and out on them rather than onAir, rerun with --in-trigger {ins[0].replace('globals/', '')} "
                  f"--out-trigger {outs[0].replace('globals/', '')}", flush=True)
    plan.setdefault("combos", make_combos(plan["fields"]))
    json.dump(plan, open(os.path.join(out, "test_plan.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    t, ov = plan["timing"], plan["overrun"]
    settle = t["settle"]
    F = lambda name: os.path.join(frames, name + ".png").replace("\\", "/")

    # 1. text boxes, from a copy with a coloured rectangle over each fixed-size box
    paths = property_paths(project)
    bm_project, bm = make_boxmap_project(project, paths, tmp)
    boxes = {}  # field -> list of rects (inclusive)
    notes = {}
    unseen = {}  # field -> names of its fixed-box texts that never showed
    if bm:
        cmds = [*tr_in(plan), f"advance {settle}"]
        for k in range(steps):
            if k:
                cmds += [f"data step={k}", f"advance {settle}"]
            cmds.append(f"screenshot {os.path.join(tmp, f'_box{k}.png')}")
        run_commands(cli, bm_project, cmds, tmp, "boxmap")
        for col, fields, tname, sizing in bm:
            rect = None
            for k in range(steps):
                bb = find_box(load(os.path.join(tmp, f"_box{k}.png")), col)
                if bb:
                    rect = bb if rect is None else (min(rect[0], bb[0]), min(rect[1], bb[1]),
                                                    max(rect[2], bb[2]), max(rect[3], bb[3]))
            for fld in fields:
                if rect:
                    r = [rect[0], rect[1], rect[2] - 1, rect[3] - 1]
                    if sizing == "autoHeight":
                        r[1], r[3] = 0, size[1] - 1  # width is fixed, height grows
                    boxes.setdefault(fld, []).append(r)
                else:
                    unseen.setdefault(fld, []).append(tname)
        # a field drawn by several texts (a bound-opacity look keeps a hidden copy) is fine as
        # long as one of them shows; warn only when none of its fixed boxes is ever visible
        for fld, names in unseen.items():
            if fld not in boxes:
                notes[fld] = "box of text " + ", ".join(f"'{n}'" for n in names) + " never visible"
    for f in plan["fields"]:
        if f.get("box"):
            x, y, w, h = f["box"]
            boxes[f["path"]] = [[x, y, x + w - 1, y + h - 1]]

    # fonts: characters each text field's font can't draw (needs fontTools; skipped without it)
    ffonts = field_fonts(project, paths)
    freport = {}
    for fs in ffonts.values():
        for fp in fs:
            if fp not in freport and os.path.exists(fp):
                freport[fp] = font_report(fp)
    bad_chars = {}
    for fld, fs in ffonts.items():
        bad_chars[fld] = {}
        for fp in fs:
            rep = freport.get(fp)
            if rep:
                for ch in rep["missing"]:
                    bad_chars[fld][ch] = f"not in {os.path.basename(fp)}"
                for ch in rep["nested"]:
                    bad_chars[fld][ch] = f"{os.path.basename(fp)} builds it from a nested mirrored glyph, which Rive drops"

    # 2. transport, plus a baseline and a probe of each text-like field at each step. The CLI
    #    always does this pass: it finds the steps each field shows at, quickly.
    clir = CliRenderer(cli, tmp, t, plan.get("transport"))
    rend = clir
    if args.engine:
        rend = EngineRenderer(args.api, cli, tmp, t, max(args.engine_settle, EngineRenderer.LOCKOUT), plan,
                              args.update_wait)
        print(f"Rendering in {rend.label}; this takes a few minutes", flush=True)
    textlike = [f for f in plan["fields"] if f["type"] in ("string", "number")]
    ftype = {f["path"]: f["type"] for f in plan["fields"]}
    ti = {f["path"]: i for i, f in enumerate(textlike)}

    reveal = {}  # field -> trigger that shows it, for a field hidden in the default state (step 3b)

    def spec(path, value, k, shot, fire=None):
        return {"shot": shot, "set": [] if fire else [(path, value, ftype[path])], "step": k, "fire": fire,
                "reveal": reveal.get(path)}

    clir.transport(project, F, steps)
    base_specs, probe_specs = [], []
    for i, f in enumerate(textlike):
        base, prb = ("", "WWWWWWWW") if f["type"] == "string" else (1, 888)
        for k in range(steps):
            base_specs.append(spec(f["path"], base, k, F(f"b{i}_s{k}")))
            probe_specs.append(spec(f["path"], prb, k, F(f"p{i}_s{k}")))
    clir.cases(project, base_specs + probe_specs, "baselines")

    # 3. which steps each text-like field shows at
    visible, hidden = {}, set()
    for i, f in enumerate(textlike):
        ks = [k for k in range(steps) if count(diffmask(load(F(f"b{i}_s{k}")), load(F(f"p{i}_s{k}")))) > 0]
        if not ks:
            hidden.add(f["path"])
            notes[f["path"]] = (notes.get(f["path"], "") + "; " if f["path"] in notes else "") + "no visible change at any step"
        visible[f["path"]] = ks or [0]

    # 3b. a field that never shows may sit in a part with its own In trigger (a shot clock, an
    #     injury panel). Try each trigger: the first that makes the field's text show is fired
    #     before every case of that field, so it's measured where it airs, not where it waits.
    triggers = [f["path"] for f in plan["fields"] if f["type"] == "trigger"]
    if hidden and triggers:
        rspecs, order = [], []
        for i, f in enumerate(textlike):
            if f["path"] not in hidden:
                continue
            base, prb = ("", "WWWWWWWW") if f["type"] == "string" else (1, 888)
            for ri, tr in enumerate(triggers):
                for k in range(steps):
                    for tag_, v in (("rb", base), ("rp", prb)):
                        rspecs.append({"shot": os.path.join(tmp, f"_{tag_}{i}_{ri}_s{k}.png"), "step": k,
                                       "set": [(f["path"], v, f["type"])], "fire": None, "reveal": tr})
                order.append((i, f))
        clir.cases(project, rspecs, "reveals")
        for i, f in order:
            for ri, tr in enumerate(triggers):
                ks = [k for k in range(steps)
                      if count(diffmask(load(os.path.join(tmp, f"_rb{i}_{ri}_s{k}.png")),
                                        load(os.path.join(tmp, f"_rp{i}_{ri}_s{k}.png")))) > 0]
                if ks:
                    reveal[f["path"]], visible[f["path"]] = tr, ks
                    hidden.discard(f["path"])
                    notes[f["path"]] = f"shows only once {tr} fires: tested with it fired"
                    break
        # fixed text boxes of revealed fields, mapped with the trigger fired
        need = {p_: tr for p_, tr in reveal.items() if p_ not in boxes}
        if bm and need:
            cmds = []
            for n_, (p_, tr) in enumerate(need.items()):
                for k in visible[p_]:
                    cmds += ["reload", *tr_in(plan), f"advance {settle}"]
                    if k:
                        cmds += [f"data step={k}", f"advance {settle}"]
                    cmds += [fire_cmd(tr), f"advance {settle}", f"screenshot {os.path.join(tmp, f'_rbox{n_}_{k}.png')}"]
            run_commands(cli, bm_project, cmds, tmp, "reveal boxmap")
            for n_, (p_, tr) in enumerate(need.items()):
                for col, fields, tname, sizing in bm:
                    if p_ not in fields:
                        continue
                    for k in visible[p_]:
                        bb = find_box(load(os.path.join(tmp, f"_rbox{n_}_{k}.png")), col)
                        if bb:
                            r = [bb[0], bb[1], bb[2] - 1, bb[3] - 1]
                            if sizing == "autoHeight":
                                r[1], r[3] = 0, size[1] - 1
                            boxes.setdefault(p_, []).append(r)
    # fields whose pixels in the unclipped copy sit where they never air in the default state
    offstage = hidden | set(reveal)

    # 4. render: transport and baselines again in the engine, then every case, then the
    #    text cases once more in a copy without clipping, to measure overrun
    unclipped = make_unclipped_project(project, tmp)
    U = lambda name: os.path.join(tmp, name + ".png").replace("\\", "/")
    # Text is isolated by rendering the same values with that text painted transparent (it
    # still lays out), not by blanking the field: a blank field shrinks a panel that hugs it.
    #   ghost_u[i]: unclipped, field i's text transparent -> diff with the unclipped render = its glyphs
    #   ghost_all:  as it airs (clipped), all bound text transparent -> what the graphic itself covers
    ghost_u = {i: make_ghost_project(unclipped, f"ghost_u{i}", {f["path"]}, paths, tmp)
               for i, f in enumerate(textlike)}
    ghost_all = make_ghost_project(project, "ghost_all", None, paths, tmp)
    ghost_uall = make_ghost_project(unclipped, "ghost_uall", None, paths, tmp)  # unclipped, no text seen
    if rend is not clir:
        rend.transport(project, F, steps)
        rend.cases(project, base_specs, "orig_baselines")
    gspecs = {i: [] for i in ghost_u}  # specs to render in each ghost_u copy
    aspecs, ucase, uaspecs = [], [], []
    for k in range(steps):  # every text at its default value: unclipped, and each one transparent
        ucase.append({"shot": U(f"udef_s{k}"), "set": [], "step": k, "fire": None})
        aspecs.append({"shot": U(f"adef_s{k}"), "set": [], "step": k, "fire": None})
        for i in ghost_u:
            gspecs[i].append({"shot": U(f"gdef{i}_s{k}"), "set": [], "step": k, "fire": None})
    jobs, case_specs = [], []
    for fi, f in enumerate(plan["fields"]):
        for ci, c in enumerate(f["cases"]):
            for k in visible.get(f["path"], [0]):
                shot = F(f"f{fi}_c{ci}_s{k}")
                if f["type"] == "trigger":
                    case_specs.append(spec(f["path"], None, k, shot, fire=f["path"]))
                else:
                    case_specs.append(spec(f["path"], c["value"], k, shot))
                if f["type"] in ("string", "number"):
                    tag = f"{fi}_c{c['name']}_s{k}".replace(" ", "_")
                    ucase.append(spec(f["path"], c["value"], k, U(f"uf{tag}")))
                    gspecs[ti[f["path"]]].append(spec(f["path"], c["value"], k, U(f"gf{tag}")))
                    aspecs.append(spec(f["path"], c["value"], k, U(f"af{tag}")))
                    uaspecs.append(spec(f["path"], c["value"], k, U(f"ga{tag}")))
                jobs.append((fi, f, c, k, shot))
    # all text together: each combination once as it airs, then (without clipping) once more in
    # each field's transparent copy, which isolates each field's pixels
    combo_steps = sorted({k for f in textlike for k in visible.get(f["path"], [0])})
    for ci, cb in enumerate(plan["combos"]):
        vals = [(p_, v, ftype[p_]) for p_, v in cb["values"].items() if p_ in ftype]
        for k in combo_steps:
            case_specs.append({"shot": F(f"combo{ci}_s{k}"), "set": vals, "step": k, "fire": None})
            ucase.append({"shot": U(f"ucombo{ci}_s{k}"), "set": vals, "step": k, "fire": None})
            aspecs.append({"shot": U(f"acombo{ci}_s{k}"), "set": vals, "step": k, "fire": None})
            for i, f in enumerate(textlike):
                # a part that only shows on its own trigger isn't up in a combination: skip it
                if k in visible.get(f["path"], [0]) and f["path"] in cb["values"] and f["path"] not in offstage:
                    gspecs[i].append({"shot": U(f"gcombo{ci}_s{k}_m{i}"), "set": vals, "step": k, "fire": None})
    try:
        rend.cases(project, case_specs, "orig_cases")
        rend.cases(unclipped, ucase, "unclipped")
        rend.cases(ghost_all, aspecs, "ghost_all")
        rend.cases(ghost_uall, uaspecs, "ghost_uall")
        for i, gp in ghost_u.items():
            rend.cases(gp, gspecs[i], f"ghost_u{i}")
        if rend is clir:
            perf_rows = cli_performance(cli, project, plan, ftype)
        else:
            perf_rows = rend.performance(plan, steps, ftype)
    finally:
        if rend is not clir:
            rend.close()

    results = []
    used = bound_ids(project)
    unbound = {p_ for pid, p_ in paths.items() if pid not in used}

    def near_colour(a, b, thr=24):
        try:
            ca, cb_ = (int(str(v).lstrip("#")[-6:], 16) for v in (a, b))
        except (TypeError, ValueError):
            return False
        return all(abs((ca >> sh & 255) - (cb_ >> sh & 255)) <= thr for sh in (0, 8, 16))

    def res(section, label, frame, status, note="", value=None, **kw):
        r = dict(section=section, label=label, frame=frame, status=status, note=note, value=value)
        r.update(kw)
        results.append(r)
        return r

    T = "Transport states"
    blank = lambda p: rend.alpha[p] == 0 if p in rend.alpha else count(graphic_mask(load(p))) <= 10
    res(T, "cued (after LOAD)", F("t_cued"), "PASS" if blank(F("t_cued")) else "FAIL",
        "blank" if blank(F("t_cued")) else "something shows before CONTINUE")
    res(T, "In midway", F("t_in_mid"), "INFO", f"frame {t['inMidFrames']}")
    for k in range(steps):
        if k:
            res(T, f"step {k} mid-change", F(f"t_step{k}_mid"), "INFO", f"{t['stepMidFrames']} frames in")
        ok = not blank(F(f"t_step{k}"))
        res(T, f"step {k} settled", F(f"t_step{k}"), "PASS" if ok else "FAIL", "" if ok else "nothing on screen")
    res(T, "Out midway", F("t_out_mid"), "INFO", f"frame {t['outMidFrames']}")
    res(T, "out (after Out)", F("t_out"), "PASS" if blank(F("t_out")) else "FAIL",
        "blank" if blank(F("t_out")) else "something is left on screen")
    d = count(diffmask(load(F("t_reIn")), load(F("t_step0")))) / (size[0] * size[1])
    res(T, "second In", F("t_reIn"), "PASS" if d < 0.005 else "FAIL", f"{d * 100:.2f}% differs from the first step 0")

    E = "Engine compatibility"
    limits = engine_limits(project)
    for typ, st_, why, n, fn, names in limits:
        res(E, f"{typ} ×{n} in {fn}", None, st_, why + (f" ({', '.join(names[:4])})" if names else ""))
    if not limits:
        res(E, "layer masks, bitmap caches, meshes", None, "PASS", "none used: everything draws the same in the engine")

    P = "Performance"
    pw_, pf_ = plan.get("performance", {}).get("warnPct", 50), plan.get("performance", {}).get("failPct", 100)
    for m in perf_rows:
        if "loadMs" in m:
            res(P, m["phase"], None, "INFO", f"median {m['loadMs']:.0f} ms, slowest {m['loadMaxMs']:.0f} ms", perf=m)
            continue
        b = m.get("budget") or 1000 / 59.94
        problems, warns = [], []
        for key, nm in (("cpuMax", "CPU"), ("gpuMax", "GPU")):
            if m.get(key) is not None and m[key] > b * pf_ / 100:
                nm = "render" if m["source"] == "cli" else nm
                # a slow frame the engine absorbs is a warning; a skipped frame (below) is the failure
                warns.append(f"{nm} max {m[key]:.1f} ms is over the {b:.1f} ms frame"
                             + ("" if m.get("skipped") else " (absorbed: no frame skipped)"))
        for key, nm in (("cpuAvg", "CPU"), ("gpuAvg", "GPU")):
            if m.get(key) is not None and m[key] > b * pw_ / 100:
                warns.append(f"{nm} average {m[key]:.1f} ms is over {pw_}% of the frame")
        if m.get("skipped"):
            problems.append(f"{m['skipped']} frame(s) skipped")
        elif m.get("overruns"):
            warns.append(f"{m['overruns']} overrun(s), no skipped frames")
        parts = []
        if m.get("cpuAvg") is not None:
            what = "render" if m["source"] == "cli" else "CPU"
            parts.append(f"{what} {m['cpuAvg']:.2f} avg / {m['cpuMax']:.2f} max ms")
        if m.get("gpuAvg") is not None:
            parts.append(f"GPU {m['gpuAvg']:.2f} avg / {m['gpuMax']:.2f} max ms")
        if m.get("p95") is not None:
            parts.append(f"p95 {m['p95']:.2f} ms")
        if m["source"] == "engine":
            parts.append(f"skipped {m.get('skipped', 0)}")
        figures = ", ".join(parts) + f" (frame {b:.2f} ms)"
        status = "FAIL" if problems else "WARN" if warns else ("INFO" if m["source"] == "cli" else "PASS")
        note = "; ".join(problems + warns + [figures]) if (problems or warns) else figures
        if m["source"] == "cli" and status == "INFO":
            note += "; headless on this machine, indicative only"
        res(P, m["phase"], None, status, note, perf=m)

    own_px = {}  # (field index, step) -> mask of that field's default text

    def own(j, k):
        if (j, k) not in own_px:
            own_px[(j, k)] = diffmask(load(U(f"udef_s{k}")), load(U(f"gdef{j}_s{k}")))
        return own_px[(j, k)]

    safe = plan["safeArea"]
    tol, minpx = ov["tolerancePx"], ov["minPixels"]
    overhang = ov.get("overhangPx", 16)

    def box_overrun(m, fbox, gmask):
        """Text pixels outside the field's box. ("fail", mask) if any is more than `overhang` px
        out or lands on nothing; ("warn", mask) for a small overhang on the graphic (an italic j's
        tail, a swash); (None, None) when it stays inside."""
        out = m
        for b in fbox:
            out = cut(out, [b[0] - tol, b[1] - tol, b[2] + tol, b[3] + tol])
        if count(out) < minpx:
            return None, None
        far = out
        for b in fbox:
            far = cut(far, [b[0] - overhang, b[1] - overhang, b[2] + overhang, b[3] + overhang])
        off = ImageChops.darker(out, ImageChops.invert(gmask))
        return ("fail" if count(far) >= minpx or count(off) >= minpx else "warn"), out
    default_h = {}

    def glyph_issues(path, value):
        bad = sorted({ch for ch in str(value) if ch in bad_chars.get(path, {})})
        return [ch for ch in bad if ch in ENGLISH], [ch for ch in bad if ch not in ENGLISH]

    CS = "All text together"
    grow = lambda m: m.filter(ImageFilter.MaxFilter(3))
    every_box = [b for bs in boxes.values() for b in bs]
    for ci, cb in enumerate(plan["combos"]):
        for k in combo_steps:
            shot = F(f"combo{ci}_s{k}")
            label = cb["name"] + (f" · step {k}" if steps > 1 else "")
            value = None if not cb["name"].startswith("random") else \
                ", ".join(f"{p_.split('/')[-1]}={n_}" for p_, n_ in cb.get("cases", {}).items())
            if shot in rend.errors:
                res(CS, label, shot, "FAIL", rend.errors[shot], value)
                continue
            uc = load(U(f"ucombo{ci}_s{k}"))
            gbase = graphic_mask(load(U(f"acombo{ci}_s{k}")))  # the graphic with these values, text unseen
            masks = {}
            for i in range(len(textlike)):
                mp = U(f"gcombo{ci}_s{k}_m{i}")
                if os.path.exists(mp):
                    masks[i] = diffmask(uc, load(mp))
            problems, warns, red = [], [], []
            for i, m in masks.items():
                pth = textlike[i]["path"]
                fbox = boxes.get(pth, [])
                if fbox:
                    kind, o = box_overrun(m, fbox, gbase)
                    if kind == "fail":
                        problems.append(f"{pth} overruns its text box")
                        red.append(o)
                    elif kind == "warn":
                        warns.append(f"{pth}: a glyph overhangs its text box onto the graphic")
                else:
                    o = ImageChops.darker(m, ImageChops.invert(gbase))
                    if count(o) >= minpx:
                        problems.append(f"{pth} overruns the graphic onto nothing")
                        red.append(o)
                u = cut(m, safe)
                if count(u) >= minpx:
                    problems.append(f"{pth} outside title safe")
                    red.append(u)
                core, other = glyph_issues(pth, cb["values"].get(pth, ""))
                if core:
                    problems.append(f"{pth}: font can't draw " + " ".join(core))
                elif other:
                    warns.append(f"{pth}: font can't draw " + " ".join(other) + " (outside standard English)")
            idx = sorted(masks)
            grown = {i: grow(masks[i]) for i in idx}
            for x in idx:
                for y in idx:
                    if y <= x:
                        continue
                    hit = ImageChops.darker(grown[x], grown[y])
                    if count(hit) >= minpx:
                        problems.append(f"{textlike[x]['path']} runs into {textlike[y]['path']}")
                        red.append(hit)
            mask = None
            for m in red:
                mask = m if mask is None else ImageChops.lighter(mask, m)
            status = "FAIL" if problems else ("WARN" if warns else "PASS")
            note = "; ".join(problems + warns) or "no overrun or collision"
            res(CS, label, shot, status, note, value, boxes=every_box, overrun_mask=mask)
    for fi, f, c, k, shot in jobs:
        section = f"{f['path']} ({f['type']})"
        label = c["name"] + (f" · step {k}" if steps > 1 else "")
        value = fmt(c["value"])
        img = load(shot)
        step_img = load(F(f"t_step{k}"))
        fbox = boxes.get(f["path"], [])
        if f["type"] in ("string", "number"):
            i = ti[f["path"]]
            tag = f"{fi}_c{c['name']}_s{k}".replace(" ", "_")
            dm = diffmask(load(U(f"uf{tag}")), load(U(f"gf{tag}")))  # this text's glyphs only
            gmask = graphic_mask(load(U(f"af{tag}")))  # the graphic as laid out for this value
            n = count(dm)
            on_nothing = ImageChops.darker(dm, ImageChops.invert(gmask))
            for b in fbox:
                on_nothing = cut(on_nothing, [b[0] - tol, b[1] - tol, b[2] + tol, b[3] + tol])
            unsafe = cut(dm, safe)
            problems, warns, mask = [], [], None
            kind, outside = box_overrun(dm, fbox, gmask) if fbox else (None, None)
            if kind:
                bb = outside.getbbox()
                if kind == "fail":
                    problems.append(f"overruns its text box ({count(outside)} px, x {bb[0]}–{bb[2]})")
                else:
                    warns.append(f"a glyph overhangs its text box onto the graphic ({count(outside)} px, "
                                 f"x {bb[0]}–{bb[2]}): an italic or a descender's curl is usually fine")
                mask = outside
            if not fbox and count(on_nothing) >= minpx:
                problems.append(f"overruns the graphic onto nothing ({count(on_nothing)} px)")
                mask = on_nothing
            # the other texts where they are in THIS layout (a hugging layout moves them as this
            # text grows): every bound text's pixels for these values, minus this text's own
            others = ImageChops.darker(diffmask(load(U(f"uf{tag}")), load(U(f"ga{tag}"))), ImageChops.invert(dm))
            for j, g in enumerate(textlike):  # minus text that waits out of sight in this state
                if j != i and g["path"] in offstage and not (reveal.get(f["path"]) and
                                                             reveal.get(g["path"]) == reveal.get(f["path"])):
                    others = ImageChops.darker(others, ImageChops.invert(grow(own(j, k))))
            hit = ImageChops.darker(grow(dm), others)
            if count(hit) >= minpx:
                hb = hit.getbbox()
                gap = {}  # name the field whose default text sits nearest the collision
                for j, g in enumerate(textlike):
                    ob = own(j, k).getbbox() if j != i and k in visible.get(g["path"], [0]) else None
                    if ob:
                        gap[g["path"]] = max(ob[0] - hb[2], hb[0] - ob[2], 0) + max(ob[1] - hb[3], hb[1] - ob[3], 0)
                names = [p_ for p_, d in gap.items() if d <= min(gap.values()) + 4] if gap else []
                problems.append(f"runs into {', '.join(names) or 'other text'} ({count(hit)} px)")
                mask = hit if mask is None else ImageChops.lighter(mask, hit)
            if count(unsafe) >= minpx:
                problems.append("outside title safe")
                mask = unsafe if mask is None else ImageChops.lighter(mask, unsafe)
            status, note = (("FAIL", "; ".join(problems + warns)) if problems else
                            ("WARN", "; ".join(warns)) if warns else ("PASS", "fits"))
            bad = sorted({ch for ch in str(c["value"]) if ch in bad_chars.get(f["path"], {})})
            core = [ch for ch in bad if ch in ENGLISH]
            other = [ch for ch in bad if ch not in ENGLISH]
            if core:  # a standard English character that won't draw is a failure
                problems.append("font can't draw " + " ".join(core) + ": " + bad_chars[f["path"]][core[0]])
                status, note = "FAIL", "; ".join(problems)
            elif other and status == "PASS":  # accents and other non-English characters: a warning
                status = "WARN"
                note = ("font can't draw " + " ".join(other) + " (outside standard English): "
                        + bad_chars[f["path"]][other[0]])
            elif other:
                note += "; font can't draw " + " ".join(other) + " (outside standard English)"
            if not problems and f["type"] == "string" and c["value"] != "" and n == 0:
                if f["path"] in hidden:  # hidden in the default state, e.g. a box another field turns off
                    status, note = "WARN", ("nothing drawn, and the field shows nothing in the default state either "
                                            "(hidden until another field turns it on?): check it by eye with that field set")
                else:
                    status, note = "FAIL", "nothing drawn (missing glyphs or a broken bind?)"
            if f["path"] in hidden and c["value"] != "":  # never on screen: the copies show it where it waits
                status = "FAIL" if core else "WARN"
                note = (("font can't draw " + " ".join(core) + "; ") if core else "") + \
                    ("never shows in the default state, and no trigger shows it (hidden until another field "
                     "turns it on?), so its fit wasn't measured: check it by eye with it shown")
                mask = None
            if status == "PASS" and f["type"] == "string" and c["name"] in SHRINK_CASES:
                key = (f["path"], k)
                if key not in default_h:
                    db = diffmask(load(U(f"udef_s{k}")), load(U(f"gdef{i}_s{k}"))).getbbox()
                    default_h[key] = (db[3] - db[1]) if db else 0
                bb = dm.getbbox()
                if bb and default_h[key]:
                    ratio = (bb[3] - bb[1]) / default_h[key]
                    note = f"fits, at {ratio * 100:.0f}% of the default size"
                    if ratio < ov["shrinkWarn"]:
                        status = "WARN"
                        note = f"fits but shrinks to {ratio * 100:.0f}% of the default size: check legibility"
            if not fbox and status == "PASS":
                note += " (no fixed text box: checked against the graphic)"
            if shot in rend.errors:
                status, note = "FAIL", rend.errors[shot]
            res(section, label, shot, status, note, value, boxes=fbox, overrun_mask=mask)
        else:
            if shot in rend.errors:
                res(section, label, shot, "FAIL", rend.errors[shot], value)
                continue
            if f["path"] in unbound:
                res(section, label, shot, "INFO", "not used by this graphic (nothing binds it)", value)
                continue
            changed = count(diffmask(img, step_img))
            same_as_default = fmt(c["value"]).upper().lstrip("#") == fmt(f.get("default")).upper().lstrip("#")
            near = f["type"] == "color" and not same_as_default and near_colour(c["value"], f.get("default"))
            if changed == 0 and near:  # e.g. black against a near-black default: below the diff threshold
                res(section, label, shot, "INFO", "too close to the default to see a change", value)
            elif changed == 0 and not same_as_default:
                res(section, label, shot, "WARN", "no visible change from the default", value)
            else:
                res(section, label, shot, "INFO", f"{changed / (size[0] * size[1]) * 100:.1f}% of pixels change"
                    if changed else "same as default", value)
    # text padding: a panel that hugs its text should leave equal space either side
    PD = "Text padding"
    pad_tol = ov.get("paddingTolerancePx", 3)
    for i, f in enumerate(textlike):
        if f["path"] in offstage:  # its default ink is measured where it waits, not where it airs
            continue
        k = visible.get(f["path"], [0])[0]
        fi = next(n_ for n_, g in enumerate(plan["fields"]) if g["path"] == f["path"])
        short = next((c["name"] for c in f["cases"] if c["name"] == "very short"), None)
        ink_m = diffmask(load(U(f"udef_s{k}")), load(U(f"gdef{i}_s{k}")))
        bb = ink_m.getbbox()
        if not bb or not short:
            continue
        panel = load(U(f"adef_s{k}"))
        y0, y1 = bb[1] + (bb[3] - bb[1]) // 3, bb[3] - (bb[3] - bb[1]) // 3  # the middle third of the text
        band = ink_m.crop((0, y0, panel.size[0], y1 + 1)).getbbox()
        if not band:
            continue
        ink_l, ink_r = band[0], band[2] - 1

        def run_edges(img, x_in, y):
            """Left and right edge of the run of the panel colour through (x_in, y)."""
            px, w = img.load(), img.size[0]
            ref = px[x_in, y]
            same = lambda x: all(abs(a_ - b_) <= 24 for a_, b_ in zip(px[x, y][:3], ref[:3]))
            l_, r_ = x_in, x_in
            while l_ > 0 and same(l_ - 1):
                l_ -= 1
            while r_ < w - 1 and same(r_ + 1):
                r_ += 1
            return l_, r_

        ym = (y0 + y1) // 2
        if graphic_mask(panel).getpixel(((ink_l + ink_r) // 2, ym)) == 0:
            continue  # the text isn't on a panel
        pl, pr = run_edges(panel, (ink_l + ink_r) // 2, ym)
        tag = f"{fi}_c{short}_s{k}".replace(" ", "_")
        if not os.path.exists(U(f"af{tag}")):
            continue
        sl, sr = run_edges(load(U(f"af{tag}")), (ink_l + ink_r) // 2, ym)
        if abs((pr - pl) - (sr - sl)) <= 2:
            continue  # the panel doesn't follow the text: padding is the design's, not a fit
        left, right = ink_l - pl, pr - ink_r
        ok = abs(left - right) <= pad_tol
        res(PD, f["path"], None, "PASS" if ok else "WARN",
            f"left {left} px, right {right} px at the default value" + ("" if ok else
            f": a panel that hugs its text should leave equal space (within {pad_tol} px). An italic leans "
            "right, so move a px or two of padding from left to right; with fitFontSize give the text "
            "alignValue=\"center\" so the slack doesn't collect on one side"))

    for p, n in notes.items():
        for r in results:
            if r["section"].startswith(p + " ("):
                r["note"] = (r["note"] + "; " if r["note"] else "") + n
                if r["status"] == "PASS" and "never visible" in n:
                    r["status"] = "WARN"

    # 5. contact sheet crop: everything the graphic ever drew, plus a margin
    union = None
    for r in results:
        if r.get("frame") is None:
            continue
        bb = graphic_mask(load(r["frame"])).getbbox()
        if bb:
            union = bb if union is None else (min(union[0], bb[0]), min(union[1], bb[1]),
                                              max(union[2], bb[2]), max(union[3], bb[3]))
    union = union or (0, 0, size[0], size[1])
    m = 30
    crop = (max(0, union[0] - m), max(0, union[1] - m), min(size[0], union[2] + m), min(size[1], union[3] + m))
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M") + "   ·   " + rend.label
    n_pages = contact_sheet(results, plan, crop, out, stamp, freport)

    # 6. reports
    counts = {s: sum(1 for r in results if r["status"] == s) for s in BADGE}
    with open(os.path.join(out, "results.json"), "w", encoding="utf-8") as fh:
        json.dump({"graphic": plan["graphic"], "when": stamp, "counts": counts, "boxes": boxes,
                   "fonts": {os.path.basename(k): v for k, v in freport.items()},
                   "results": [{k: v for k, v in r.items() if k not in ("overrun_mask",)} for r in results]},
                  fh, indent=2, ensure_ascii=False)
    with open(os.path.join(out, "results.md"), "w", encoding="utf-8") as fh:
        fh.write(f"# {plan['graphic']}: graphic test ({stamp})\n\n")
        fh.write(" · ".join(f"**{counts[s]} {s}**" for s in ("FAIL", "WARN", "PASS", "INFO")) + "\n\n")
        fh.write("## Fonts\n\n")
        for fp, rep in sorted(freport.items()):
            if rep is None:
                fh.write(f"- {os.path.basename(fp)}: not checked (install fonttools)\n")
            else:
                fh.write(f"- {os.path.basename(fp)}: drawn without accents in Rive: `{rep['nested'] or 'none'}`; "
                         f"missing: `{rep['missing'] or 'none'}`\n")
        sec = None
        for r in results:
            if r["section"] != sec:
                sec = r["section"]
                fh.write(f"\n## {sec}\n\n| Case | Value | Result | Note |\n|---|---|---|---|\n")
            v = "" if r.get("value") is None else r["value"].replace("|", "\\|")
            fh.write(f"| {r['label']} | {v} | {r['status']} | {r['note']} |\n")
    print(f"{plan['graphic']}: {counts['FAIL']} FAIL, {counts['WARN']} WARN, {counts['PASS']} PASS, {counts['INFO']} INFO")
    for r in results:
        if r["status"] in ("FAIL", "WARN"):
            v = f" \"{r['value']}\"" if r.get("value") is not None else ""
            print(f"  {r['status']}  {r['section']} · {r['label']}{v}: {r['note']}")
    print(f"contact sheet: {os.path.join(out, 'contact_sheet.pdf')} ({n_pages} pages)")
    sys.exit(1 if counts["FAIL"] else 0)


if __name__ == "__main__":
    main()
