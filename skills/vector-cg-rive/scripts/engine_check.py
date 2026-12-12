#!/usr/bin/env python3
"""Step a .riv through a running VECTOR CG test engine and save a snapshot of every stage.

    python engine_check.py <file.riv> [--api http://127.0.0.1:8080/api] [--fields '{"name":"X"}']
                           [--update '{"name":"A VERY LONG NAME"}'] [--out <dir>] [--keep]
                           [--in-trigger Bout/in --out-trigger Bout/out]

Trigger map: for a graphic taken in and out by triggers instead of onAir (a memory map driven
score graphic), --in-trigger / --out-trigger name them: a memory map key ("Bout/in", fired with
PATCH /api/memory-map) or a trigger field of the graphic's view model ("show", fired with FIRE).
The In is then CONTINUE plus the In trigger (CONTINUE only so the engine's step counter works;
the graphic should ignore onAir), and the Out is the Out trigger plus OUT. --update keys with a
"/" go to the memory map, the rest are fields.

What it does (the guide's section 4.7, automated):
  1. checks that the engine answers and isn't on air (mcp.onAirLock), then sends the .riv
     as its bytes (POST /graphic/describe and /graphic/load with "data"), so nothing is left in
     the graphics folder. An older engine without uploads gets a copy in <graphics folder>/test/
  2. describe: contract checks, fields, memory map keys, warnings (no load on air)
  3. LOAD (with --fields), snapshot: cued must be blank
  4. CONTINUE (In), snapshot the In midway and settled at step 0
  5. CONTINUE through every step (live stepCount), snapshot each
  6. optional UPDATE (--update) on the last step, snapshot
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
    a = ap.parse_args()
    if bool(a.in_trigger) != bool(a.out_trigger):
        ap.error("--in-trigger and --out-trigger go together")

    api = a.api.rstrip("/")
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

    def fire(name):
        name = name[8:] if name.startswith("globals/") else name
        if "/" in name:
            st, r = call(api, "PATCH", "/memory-map", {name: True})
        else:
            st, r = call(api, "POST", "/graphic/fire", {"field": name})
        check(f"fire {name}", st == 200 and r.get("ok", True), r.get("error", ""))

    def take_in():
        gr = command("/graphic/continue")
        if a.in_trigger:
            fire(a.in_trigger)
        return gr

    def take_out():
        """The Out: with a trigger map the Out trigger then OUT; else the last step's CONTINUE."""
        if a.out_trigger:
            fire(a.out_trigger)
            return command("/graphic/out")
        return command("/graphic/continue")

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
    print("  fields:   " + ", ".join(f"{f['name']}:{f['type']}" for f in g.get("fields", [])))
    if g.get("memoryMap"):
        print("  memory map keys: " + ", ".join(f"{f['name']}:{f['type']}" for f in g["memoryMap"]))
    if not g.get("contract"):
        json.dump(report, open(os.path.join(out, "report.json"), "w"), indent=2)
        return 1

    # 3. load, cued blank
    body = dict(source)
    if a.fields:
        body["fields"] = json.loads(a.fields)
    gr = command("/graphic/load", body)
    if gr is None:
        json.dump(report, open(os.path.join(out, "report.json"), "w"), indent=2)
        return 1
    check("no warnings after LOAD", not gr.get("warnings"), "; ".join(gr.get("warnings") or []))
    time.sleep(0.3)
    snap("cued", "blank")

    # 4. In
    take_in()
    time.sleep(0.25)
    snap("in_midway", None)
    time.sleep(a.settle)
    first = snap("step0", "visible")

    # 5. steps
    st, cur = call(api, "GET", "/graphic")
    count = int(cur["graphic"]["stepCount"])
    report["stepCount"] = count
    for n in range(1, count):
        time.sleep(LOCKOUT_S)
        gr = command("/graphic/continue")
        time.sleep(a.settle)
        check(f"engine at step {n}", gr is not None and gr["step"] == n)
        snap(f"step{n}", "visible")

    # 6. update on air
    if a.update:
        upd = json.loads(a.update)
        mm = {k: v for k, v in upd.items() if "/" in k}
        fl = {k: v for k, v in upd.items() if "/" not in k}
        if fl:
            st, r = call(api, "PATCH", "/graphic/fields", fl)
            check("UPDATE on air", st == 200 and r.get("ok"), r.get("error", ""))
        if mm:
            st, before = call(api, "GET", "/memory-map")
            restore_mm.update({k: (before.get("values") or {}).get(k) for k in mm})
            st, r = call(api, "PATCH", "/memory-map", mm)
            check("memory map write on air", st == 200 and r.get("ok", True), r.get("error", ""))
        time.sleep(0.5)
        snap("updated", "visible")

    # 7. the Out: the last CONTINUE, or the Out trigger
    time.sleep(LOCKOUT_S)
    gr = take_out()
    check("Out trigger plays the Out" if a.out_trigger else "last CONTINUE is the Out",
          gr is not None and gr["state"] == "cued")
    time.sleep(a.settle + 0.5)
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
    take_out() if a.out_trigger else command("/graphic/out")
    time.sleep(a.settle)
    if not a.keep:
        command("/graphic/unload")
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
