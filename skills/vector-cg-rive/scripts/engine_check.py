#!/usr/bin/env python3
"""Step a .riv through a running VECTOR CG test engine and save a snapshot of every stage.

    python engine_check.py <file.riv or project dir> [--api http://127.0.0.1:8080/api] [--fields '{"name":"X"}']
                           [--update '{"name":"A VERY LONG NAME"}'] [--out <dir>] [--keep]
                           [--in-trigger Bout/in --out-trigger Bout/out]
                           [--layer 5] [--with other.riv@3 ...] [--memory-map '{"Brand/logo":{"image":"@logo.png"}}']
                           [--no-text-check]

Trigger map: for a graphic taken in and out by triggers instead of onAir (a memory map driven
score graphic), --in-trigger / --out-trigger name them: a memory map key ("Bout/in", fired with
PATCH /api/memory-map) or a trigger field of the graphic's view model ("show", fired with FIRE).
The In is then CONTINUE plus the In trigger (CONTINUE only so the engine's step counter works;
the graphic should ignore onAir), and the Out is the Out trigger plus OUT. --update and
trigger names the graphic lists as fields, nested ones too ("card1/photo"), are fields; any other
name with a "/" is a memory map key.

Packages: --layer runs the graphic on that layer (default: the engine's default layer).
--with <file.riv or project dir>@<layer> (repeatable) loads another graphic on another layer and
takes it in first, so the snapshots show the stack as it will go to air: check overlaps there.
The checks then compare with a snapshot of the others alone instead of expecting blank.
--memory-map writes memory map keys before LOAD (brand colours, globals, images) and puts back
what they held at the end (a key that wasn't set is removed). An image value {"image": "@<file>"}
is sent as a data URI, so the file needn't be in the engine's graphic.folders; {"image": ""} is
no image. Removing a key doesn't change what a loaded graphic shows: only a LOAD brings back the
authored image.

What it does (the guide's section 4.7, automated):
  1. checks that the engine answers and isn't on air (mcp.onAirLock), then sends the .riv
     as its bytes (POST /graphic/describe and /graphic/load with "data"), so nothing is left in
     the graphics folder. An older engine without uploads gets a copy in <graphics folder>/test/
  2. describe: contract checks, fields, memory map keys, warnings (no load on air)
  3. LOAD (with --fields), snapshot: cued must be blank
  4. CONTINUE (In), snapshot the In midway and settled at step 0
  5. CONTINUE through every step (live stepCount), snapshot each. At each step every string
     field is set to a probe value and back: a field that changes nothing at any step FAILs
     (text that doesn't draw, e.g. a font the engine can't load). --no-text-check skips it
  6. optional UPDATE (--update) on the last step, snapshot; if it raised stepCount (a longer
     list), CONTINUE through the new steps too
  7. CONTINUE on the last step plays the Out, snapshot: must be blank
  8. CONTINUE again (the second In), snapshot: must match the first step 0
  9. OUT, then UNLOAD unless --keep; read /api/performance
Writes PNGs and report.json to --out, prints a summary, exits 1 if a check failed.

Only standard-library Python. Point it at a TEST engine: LOAD replaces whatever is loaded.
"""
import argparse
import base64
import json
import os
import re
import shutil
import struct
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib

LOCKOUT_S = 0.85  # engine's double-press lockout is 0.7 s by default


def call(api, method, path, body=None, timeout=40):
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(api + path, data=data, method=method)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            status = r.status
            ctype = r.headers.get("Content-Type", "")
    except urllib.error.HTTPError as e:
        raw = e.read()
        status = e.code
        ctype = e.headers.get("Content-Type", "")
    except OSError as e:  # URLError, connection refused, timeout: the engine isn't answering
        return 0, {"ok": False, "error": str(getattr(e, "reason", e))}
    if ctype.startswith("image/"):
        return status, raw
    try:
        return status, json.loads(raw.decode("utf-8") or "{}")
    except ValueError:
        return status, {"ok": False, "error": raw[:200].decode("utf-8", "replace")}


def png_alpha_stats(png):
    """Return (coverage, max_alpha): the share of pixels with alpha > 0, from an 8-bit RGBA PNG."""
    if png[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    pos, idat = 8, b""
    w = h = 0
    bitdepth = ctype = None
    while pos < len(png):
        length, kind = struct.unpack(">I4s", png[pos:pos + 8])
        chunk = png[pos + 8:pos + 8 + length]
        if kind == b"IHDR":
            w, h, bitdepth, ctype = struct.unpack(">IIBB", chunk[:10])
        elif kind == b"IDAT":
            idat += chunk
        elif kind == b"IEND":
            break
        pos += 12 + length
    if bitdepth != 8 or ctype not in (2, 6):
        raise ValueError("unsupported PNG format")
    bpp = 4 if ctype == 6 else 3
    if bpp == 3:
        return 1.0, 255  # no alpha channel: opaque output
    raw = zlib.decompress(idat)
    stride = w * bpp
    prev = bytearray(stride)
    covered = 0
    max_a = 0
    i = 0
    for _ in range(h):
        f = raw[i]
        line = bytearray(raw[i + 1:i + 1 + stride])
        i += 1 + stride
        if f == 1:
            for x in range(bpp, stride):
                line[x] = (line[x] + line[x - bpp]) & 255
        elif f == 2:
            for x in range(stride):
                line[x] = (line[x] + prev[x]) & 255
        elif f == 3:
            for x in range(stride):
                a = line[x - bpp] if x >= bpp else 0
                line[x] = (line[x] + ((a + prev[x]) >> 1)) & 255
        elif f == 4:
            for x in range(stride):
                a = line[x - bpp] if x >= bpp else 0
                b = prev[x]
                c = prev[x - bpp] if x >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[x] = (line[x] + pr) & 255
        alphas = line[3::4]
        m = max(alphas)
        if m:
            max_a = max(max_a, m)
            covered += sum(1 for v in alphas if v)
        prev = line
    return covered / float(w * h), max_a


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("riv")
    ap.add_argument("--api", default="http://127.0.0.1:8080/api")
    ap.add_argument("--fields", default=None, help="JSON object of field values for LOAD")
    ap.add_argument("--update", default=None, help="JSON object to PATCH on the last step")
    ap.add_argument("--out", default=None, help="folder for snapshots and report.json")
    ap.add_argument("--settle", type=float, default=1.2, help="seconds to wait for an In or step move")
    ap.add_argument("--keep", action="store_true", help="leave the graphic loaded (cued) at the end")
    ap.add_argument("--in-trigger", help="trigger that takes the graphic in (memory map key or trigger field)")
    ap.add_argument("--out-trigger", help="trigger that takes the graphic out")
    ap.add_argument("--layer", type=int, help="layer to run the graphic on (default: the engine's default layer)")
    ap.add_argument("--with", dest="others", action="append", default=[], metavar="FILE@LAYER",
                    help="another graphic (.riv or project dir) taken in on that layer first, to check the stack")
    ap.add_argument("--memory-map", help="JSON of memory map keys to write before LOAD (restored at the end); "
                    'an image value {"image":"@file.png"} is sent as a data URI')
    ap.add_argument("--no-text-check", action="store_true", help="skip the per-step check that string fields draw")
    a = ap.parse_args()
    if bool(a.in_trigger) != bool(a.out_trigger):
        ap.error("--in-trigger and --out-trigger go together")
    def resolve(path):
        if os.path.isdir(path):  # a project folder: use its published build/<name>.riv
            pname = os.path.basename(os.path.abspath(path))
            yaml = os.path.join(path, "rive.yaml")
            if os.path.exists(yaml):
                m = re.search(r"^name:\s*(\S+)", open(yaml, encoding="utf-8").read(), re.M)
                pname = m.group(1) if m else pname
            riv = os.path.join(path, "build", pname + ".riv")
            if not os.path.exists(riv):
                ap.error(f"{path} is a project folder with no {riv}: publish it first (rive {path} --publish), "
                         "or pass the .riv itself")
            return riv
        if not os.path.isfile(path):
            ap.error(f"{path} doesn't exist: pass the published .riv (build/<name>.riv) or its project folder")
        return path

    if os.path.isdir(a.riv):  # scripts don't run on an engine without scripting support; older engines don't warn at LOAD
        scripted = sorted({m for root, dirs, files in os.walk(a.riv) if "build" not in root
                           for fn in files if fn.endswith(".rml")
                           for m in re.findall(r"<(ScriptAsset|ScriptedDataConverter|Scripted\w+)\b",
                                               open(os.path.join(root, fn), encoding="utf-8").read())})
        if scripted:
            print(f"  note: the project uses Luau scripts ({', '.join(scripted)}). On an engine without "
                  "scripting support they don't run (we measured the whole graphic going blank); newer engines name them "
                  "in the load warnings. The file must be published with --publish (signed).")
    a.riv = resolve(a.riv)
    others = []
    for w in a.others:
        path, _, layer = w.rpartition("@")
        if not path or not layer.isdigit():
            ap.error(f"--with {w}: give it as <file.riv or project dir>@<layer>")
        if a.layer is not None and int(layer) == a.layer:
            ap.error(f"--with {w}: layer {layer} is the graphic under test's layer")
        others.append((resolve(path), int(layer)))
    mm_load = {}
    if a.memory_map:
        for k, v in json.loads(a.memory_map).items():
            if isinstance(v, dict) and str(v.get("image", "")).startswith("@"):
                f = v["image"][1:]
                if not os.path.isfile(f):
                    ap.error(f"--memory-map {k}: no file {f}")
                mime = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp"}.get(
                    f.rsplit(".", 1)[-1].lower(), "application/octet-stream")
                v = {"image": f"data:{mime};base64," + base64.b64encode(open(f, "rb").read()).decode("ascii")}
            mm_load[k[8:] if k.startswith("globals/") else k] = v

    api = a.api.rstrip("/")
    G = "/graphic" if a.layer is None else f"/layers/{a.layer}/graphic"  # the graphic under test's routes
    name = os.path.splitext(os.path.basename(a.riv))[0]
    out = a.out or os.path.join(os.path.dirname(os.path.abspath(a.riv)), "engine_check")
    os.makedirs(out, exist_ok=True)
    for old in os.listdir(out):  # snapshots from an earlier run would mix with this one's
        if old.endswith(".png") or old == "report.json":
            os.remove(os.path.join(out, old))
    report = {"file": a.riv, "checks": [], "snapshots": []}
    failed = []

    def check(label, ok, detail=""):
        report["checks"].append({"check": label, "ok": bool(ok), "detail": detail})
        print(("  ok   " if ok else "  FAIL ") + label + (f": {detail}" if detail else ""))
        if not ok:
            failed.append(label)

    def snap(tag, expect):
        """expect: 'blank', 'visible' or None"""
        st, png = call(api, "GET", "/output/snapshot")
        if st != 200 or not isinstance(png, bytes):
            check(f"snapshot {tag}", False, f"HTTP {st}")
            return None
        path = os.path.join(out, f"{len(report['snapshots']):02d}_{tag}.png")
        with open(path, "wb") as f:
            f.write(png)
        cov, max_a = png_alpha_stats(png)
        report["snapshots"].append({"tag": tag, "file": path, "coverage": round(cov, 5), "maxAlpha": max_a})
        if expect == "blank":
            check(f"{tag} is blank", max_a == 0, f"{cov:.2%} of pixels have alpha")
        elif expect == "visible":
            check(f"{tag} shows something", max_a > 0, f"{cov:.2%} coverage")
        else:
            print(f"  ..   {tag}: {cov:.2%} coverage")
        return png

    def command(path, body=None):
        st, r = call(api, "POST", path, body)
        if st != 200 or not r.get("ok"):
            check(f"POST {path}", False, f"HTTP {st}: {r.get('error')}")
            return None
        return r["graphic"]

    restore_mm = {}  # memory map keys this run wrote, and what they held before (None = absent)

    own_fields = set()  # the graphic's fields by path, nested ones included ("card1/photo")

    def is_memory_map(name):
        return "/" in name and name not in own_fields

    def fire(name):
        forced = name.startswith("globals/")
        name = name[8:] if forced else name
        if forced or is_memory_map(name):
            st, r = call(api, "PATCH", "/memory-map", {name: True})
        else:
            st, r = call(api, "POST", G + "/fire", {"field": name})
        check(f"fire {name}", st == 200 and r.get("ok", True), r.get("error", ""))

    def take_in():
        gr = command(G + "/continue")
        if a.in_trigger:
            fire(a.in_trigger)
        return gr

    def take_out():
        """The Out: with a trigger map the Out trigger then OUT; else the last step's CONTINUE."""
        if a.out_trigger:
            fire(a.out_trigger)
            return command(G + "/out")
        return command(G + "/continue")

    # 1. engine and file
    st, status = call(api, "GET", "/status")
    if st != 200:
        why = f"HTTP {st}" if st else status.get("error", "no connection")
        print(f"Engine not answering at {api} ({why}). Ask the user to start a test engine (VectorCG.exe).")
        return 2
    if (status["app"].get("mcp") or {}).get("onAirLock"):
        print(f"The engine at {api} has mcp.onAirLock set: it is ON AIR. Nothing was sent to it. "
              "Don't work around the lock or reach this engine another way; ask the user for a test engine.")
        return 2
    report["engine"] = {k: status["app"].get(k) for k in ("instanceId", "resolution", "frameRate")}
    with open(a.riv, "rb") as f:
        source = {"data": base64.b64encode(f.read()).decode("ascii"), "name": os.path.basename(a.riv)}
    if others:
        report["layers"] = {"test": a.layer if a.layer is not None else status["app"].get("defaultLayer"),
                            "with": [{"file": f, "layer": l} for f, l in others]}

    # 2. describe (bytes; an engine without uploads answers 404/405, so copy the file in)
    st, d = call(api, "POST", "/graphic/describe", source)
    if st in (404, 405):
        st, lst = call(api, "GET", "/graphics")
        dest_dir = os.path.join(lst["folder"], "test")
        os.makedirs(dest_dir, exist_ok=True)
        dest = os.path.join(dest_dir, os.path.basename(a.riv))
        if os.path.abspath(dest) != os.path.abspath(a.riv):
            shutil.copyfile(a.riv, dest)
        rel = "test/" + os.path.basename(a.riv)
        source = {"file": "graphics/" + rel}
        st, d = call(api, "GET", "/graphics/" + urllib.parse.quote(rel))
    print(f"Engine {report['engine']}  <-  {source.get('file') or 'upload:' + source['name']}")
    if st != 200:
        check("describe", False, f"HTTP {st}: {d.get('error')}")
        json.dump(report, open(os.path.join(out, "report.json"), "w"), indent=2)
        return 1
    g = d["graphic"]
    report["describe"] = g
    check("contract graphic (artboard Main)", g.get("contract"), "plays as a plain file" if not g.get("contract") else "")
    check("no load warnings", not g.get("warnings"), "; ".join(g.get("warnings") or []))
    own_fields.update(f["name"] for f in g.get("fields", []))
    print("  fields:   " + ", ".join(f"{f['name']}:{f['type']}" for f in g.get("fields", [])))
    if g.get("memoryMap"):
        print("  memory map keys: " + ", ".join(f"{f['name']}:{f['type']}" for f in g["memoryMap"]))
    if not g.get("contract"):
        json.dump(report, open(os.path.join(out, "report.json"), "w"), indent=2)
        return 1

    # 3. memory map (restored at the end), load, cued blank
    if mm_load:
        st, before = call(api, "GET", "/memory-map")
        for k in mm_load:
            old = (before.get("values") or {}).get(k)
            restore_mm[k] = old  # None: the key wasn't set, so it is removed again
        st, r = call(api, "PATCH", "/memory-map", mm_load)
        check("memory map write before LOAD", st == 200 and r.get("ok", True), r.get("error", ""))
    body = dict(source)
    if a.fields:
        body["fields"] = json.loads(a.fields)
    gr = command(G + "/load", body)
    if gr is None:
        json.dump(report, open(os.path.join(out, "report.json"), "w"), indent=2)
        return 1
    check("no warnings after LOAD", not gr.get("warnings"), "; ".join(gr.get("warnings") or []))
    time.sleep(0.3)
    snap("cued", "blank")

    # 3b. the other graphics of the stack, taken in on their layers
    base = None  # snapshot of the other layers alone
    for f, layer in others:
        with open(f, "rb") as fh:
            src = {"data": base64.b64encode(fh.read()).decode("ascii"), "name": os.path.basename(f)}
        if command(f"/layers/{layer}/graphic/load", src) is not None:
            command(f"/layers/{layer}/graphic/continue")
    if others:
        time.sleep(a.settle)
        base = snap("others_only", None)

    def same_as_base(png):
        return png is not None and base is not None and png == base

    # 4. In
    take_in()
    time.sleep(0.25)
    snap("in_midway", None)
    time.sleep(a.settle)
    first = snap("step0", "visible")
    if others and same_as_base(first):
        check("step0 shows the graphic over the others", False, "the snapshot matches the other layers alone")

    # 5. steps; at each, check that every string field draws
    st, cur = call(api, "GET", G)
    count = int(cur["graphic"]["stepCount"])
    report["stepCount"] = count
    strings = [f["name"] for f in cur["graphic"].get("fields", []) if f.get("type") == "string"]
    undrawn = set() if a.no_text_check else set(strings)

    def text_check(shot):
        """Set each string field not yet seen to draw to a probe value; keep those that change nothing."""
        if not undrawn or shot is None:
            return
        st, now = call(api, "GET", G)
        values = now["graphic"].get("values", {})
        for fname in sorted(undrawn):
            old = values.get(fname)
            probe = "WWWW 0123" if old != "WWWW 0123" else "MMMM 4567"
            call(api, "PATCH", G + "/fields", {fname: probe})
            time.sleep(0.3)
            st, png = call(api, "GET", "/output/snapshot")
            call(api, "PATCH", G + "/fields", {fname: old if old is not None else ""})
            if isinstance(png, bytes) and png != shot:
                undrawn.discard(fname)
        time.sleep(0.3)

    text_check(first)
    for n in range(1, count):
        time.sleep(LOCKOUT_S)
        gr = command(G + "/continue")
        time.sleep(a.settle)
        check(f"engine at step {n}", gr is not None and gr["step"] == n)
        text_check(snap(f"step{n}", "visible"))

    # 6. update on air
    if a.update:
        upd = json.loads(a.update)
        mm = {k: v for k, v in upd.items() if is_memory_map(k)}
        fl = {k: v for k, v in upd.items() if k not in mm}
        if fl:
            st, r = call(api, "PATCH", G + "/fields", fl)
            check("UPDATE on air", st == 200 and r.get("ok"), r.get("error", ""))
        if mm:
            st, before = call(api, "GET", "/memory-map")
            restore_mm.update({k: (before.get("values") or {}).get(k) for k in mm if k not in restore_mm})
            st, r = call(api, "PATCH", "/memory-map", mm)
            check("memory map write on air", st == 200 and r.get("ok", True), r.get("error", ""))
        time.sleep(0.5)
        text_check(snap("updated", "visible"))
        # a longer list can raise stepCount on air: play the new steps before the Out
        st, cur = call(api, "GET", G)
        new_count = int(cur["graphic"]["stepCount"])
        if new_count != count:
            print(f"  ..   stepCount {count} -> {new_count} after the update")
            report["stepCountAfterUpdate"] = new_count
        for n in range(count, new_count):
            time.sleep(LOCKOUT_S)
            gr = command(G + "/continue")
            time.sleep(a.settle)
            check(f"engine at new step {n}", gr is not None and gr["step"] == n)
            text_check(snap(f"step{n}", "visible"))
        count = max(count, new_count)
    for fname in sorted(undrawn):
        check(f"text field {fname} draws", False,
              "setting it changed nothing on screen at any step: its text isn't drawing "
              "(a font the engine can't load? a broken bind?) or it is hidden in every step")
    if strings and not undrawn and not a.no_text_check:
        check("every string field draws", True, ", ".join(strings))

    # 7. the Out: the last CONTINUE, or the Out trigger
    time.sleep(LOCKOUT_S)
    gr = take_out()
    check("Out trigger plays the Out" if a.out_trigger else "last CONTINUE is the Out",
          gr is not None and gr["state"] == "cued")
    time.sleep(a.settle + 0.5)
    if others:
        outpng = snap("out", None)
        check("out leaves only the other layers", same_as_base(outpng) or outpng is None,
              "" if same_as_base(outpng) else "differs from the others-only snapshot (a looping graphic below? compare the PNGs)")
    else:
        snap("out", "blank")

    # 8. second In matches the first
    gr = take_in()
    time.sleep(a.settle)
    again = snap("step0_again", "visible")
    if first is not None and again is not None and not a.update:
        c1, c2 = report["snapshots"][-1]["coverage"], next(s["coverage"] for s in report["snapshots"] if s["tag"] == "step0")
        same = first == again
        check("second In ends like the first", same or abs(c1 - c2) < 0.005,
              "byte-identical" if same else f"coverage {c2:.2%} then {c1:.2%} (pixels differ: normal for a looping graphic; compare the PNGs)")

    # 9. out, unload, performance
    time.sleep(LOCKOUT_S)
    take_out() if a.out_trigger else command(G + "/out")
    time.sleep(a.settle)
    if not a.keep:
        command(G + "/unload")
    for f, layer in others:
        command(f"/layers/{layer}/graphic/out")
    if others:
        time.sleep(a.settle)
        if not a.keep:
            for f, layer in others:
                command(f"/layers/{layer}/graphic/unload")
    if restore_mm:
        call(api, "PATCH", "/memory-map", restore_mm)
    st, perf = call(api, "GET", "/performance")
    if st == 200:
        report["performance"] = perf
        print(f"  perf: {perf.get('fps')} fps, cpu avg {perf.get('cpuMs', {}).get('avg')} ms, "
              f"gpu avg {(perf.get('gpuMs') or {}).get('avg')} ms, budget {perf.get('budgetMs')} ms")

    report["passed"] = not failed
    with open(os.path.join(out, "report.json"), "w") as f:
        json.dump(report, f, indent=2)
    print(("PASS" if not failed else f"FAIL ({len(failed)}): " + "; ".join(failed)) + f"   snapshots in {out}")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
