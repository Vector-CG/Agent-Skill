#!/usr/bin/env python3
"""Put a graphic on a VECTOR CG test engine to look at it: build, load, and take it if asked.

    python engine_put.py <project dir or file.riv> [--api http://127.0.0.1:8080/api] [--layer 5]
                         [--take] [--fields '{"name":"X","logo":"@logo.png"}' | --fields @values.json]
                         [--snapshot out.png] [--over picture.png] [--no-build]

For showing a change while you work. It isn't a test: engine_check.py steps through the whole graphic.

  1. checks that the engine answers and isn't on air (mcp.onAirLock); if it is, nothing is sent
  2. publishes a project folder with the Rive CLI (--no-build uses the .riv already in build/)
  3. LOADs the .riv as its bytes, so nothing is left in the engine's graphics folder. It replaces
     the layer's graphic, which plays its Out first if it's on air. The new one arrives cued (hidden)
  4. --take: CONTINUE, waits for the In, then reports the frame rate with everything that's up
  5. --snapshot saves the engine's output, every layer, with its transparency. --over also lays it
     over a picture (as <snapshot>_over.png), to judge see-through panels as they'd look on video.
     --over needs Pillow; everything else is standard library

--fields: a string that starts with @ and ends in .png, .jpg, .jpeg or .webp is a picture on this
computer, sent as its bytes. It works inside list items too. Other text is sent as it is ("@handle").

Exit code: 0 done (a slow frame rate is only a warning), 1 failed, 2 wrong arguments.
"""
import argparse
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import time

from engine_check import LOCKOUT_S, call

MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}


def b64(path):
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode("ascii")


def with_pictures(v):
    """Replace every "@picture.png" in the field values with the picture's data URI."""
    if isinstance(v, dict):
        return {k: with_pictures(x) for k, x in v.items()}
    if isinstance(v, list):
        return [with_pictures(x) for x in v]
    if isinstance(v, str) and v.startswith("@"):
        mime = MIME.get(os.path.splitext(v)[1].lower())
        if mime:
            if not os.path.isfile(v[1:]):
                raise ValueError(f"no picture {v[1:]}")
            return f"data:{mime};base64," + b64(v[1:])
    return v


def built_riv(folder):
    """The file rive --publish writes for a project folder: build/<name>.riv."""
    with open(os.path.join(folder, "rive.yaml"), encoding="utf-8") as f:
        m = re.search(r"^name:\s*[\"']?([^\s\"'#]+)", f.read(), re.M)
    name = m.group(1) if m else os.path.basename(os.path.abspath(folder))
    return os.path.join(folder, "build", name + ".riv")


def find_rive():
    exe = shutil.which("rive")
    if exe:
        return exe
    for n in ("rive.exe", "rive"):
        p = os.path.join(os.path.expanduser("~"), ".rive", "bin", n)
        if os.path.isfile(p):
            return p
    return None


def fail(msg):
    print("  FAIL " + msg)
    return 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("graphic", help="project folder or .riv")
    ap.add_argument("--api", default="http://127.0.0.1:8080/api")
    ap.add_argument("--layer", type=int, help="layer to load on (default: the engine's default layer)")
    ap.add_argument("--take", action="store_true", help="take it to air after loading")
    ap.add_argument("--fields", help="JSON object of field values, or @<file>.json")
    ap.add_argument("--snapshot", help="PNG to save the engine's output to")
    ap.add_argument("--over", help="picture to lay the output over, saved next to the snapshot")
    ap.add_argument("--no-build", action="store_true", help="use the .riv already in build/")
    ap.add_argument("--settle", type=float, default=1.5, help="seconds to wait for the In")
    a = ap.parse_args()

    # Everything that can be wrong here is checked before the engine is touched.
    is_project = os.path.isdir(a.graphic)
    if is_project and not os.path.isfile(os.path.join(a.graphic, "rive.yaml")):
        ap.error(f"{a.graphic} has no rive.yaml, so it isn't a Rive project")
    if not is_project and not os.path.isfile(a.graphic):
        ap.error(f"{a.graphic} doesn't exist")
    if a.over:
        if not a.snapshot:
            ap.error("--over needs --snapshot")
        if not os.path.isfile(a.over):
            ap.error(f"no picture {a.over}")
        try:
            from PIL import Image
        except ImportError:
            ap.error("--over needs Pillow: python -m pip install pillow")
    fields = None
    if a.fields:
        try:
            text = a.fields
            if text.startswith("@"):
                with open(text[1:], encoding="utf-8-sig") as f:
                    text = f.read()
            fields = json.loads(text)
            if not isinstance(fields, dict):
                raise ValueError("give a JSON object of names and values")
            fields = with_pictures(fields)
        except (OSError, ValueError) as e:
            ap.error(f"--fields: {e}")

    api = a.api.rstrip("/")
    st, status = call(api, "GET", "/status", timeout=8)
    if st != 200:
        return fail(f"no engine at {api}: {status.get('error', st)}")
    if status.get("app", {}).get("mcp", {}).get("onAirLock"):
        return fail("this engine is on air (mcp.onAirLock is set). Nothing was sent. Ask the user for a test engine.")

    riv = a.graphic
    if is_project:
        riv = built_riv(a.graphic)
        if not a.no_build:
            rive = find_rive()
            if not rive:
                return fail("the Rive CLI isn't installed (or use --no-build)")
            p = subprocess.run([rive, os.path.abspath(a.graphic), "--publish"], capture_output=True,
                               text=True, encoding="utf-8", errors="replace")
            if p.returncode:
                print((p.stdout + p.stderr).strip()[-2000:])
                return fail("the build failed, so nothing was sent")
        if not os.path.isfile(riv):
            return fail(f"no {riv}: publish it first, or leave out --no-build")
    riv = os.path.normpath(riv)
    print(f"  ok   {riv} ({os.path.getsize(riv) // 1024} KB)")

    route = "/graphic" if a.layer is None else f"/layers/{a.layer}/graphic"
    body = {"data": b64(riv), "name": os.path.splitext(os.path.basename(riv))[0]}
    if fields:
        body["fields"] = fields
    st, r = call(api, "POST", route + "/load", body)
    if st != 200 or not r.get("ok", True):
        return fail(f"LOAD: HTTP {st} {r.get('error') or json.dumps(r)[:500]}")
    # A graphic that was on air plays its Out before the new one arrives.
    end = time.time() + 12
    while True:
        st, r = call(api, "GET", route)
        g = r.get("graphic", r) if st == 200 else {}
        if g.get("state") == "cued" and not g.get("load"):
            break
        if time.time() > end:
            return fail(f"loaded, but it isn't cued after 12 s (state: {g.get('state')})")
        time.sleep(0.1)
    where = f"layer {a.layer}" if a.layer is not None else "the default layer"
    print(f"  ok   cued on {where}" + ("" if a.take else " (hidden until it's taken)"))
    for w in g.get("warnings") or []:
        print(f"  WARN {w}")

    if a.take:
        for _ in range(4):  # refused for 0.7 s after the last CONTINUE or OUT
            st, r = call(api, "POST", route + "/continue")
            if st != 409:
                break
            time.sleep(LOCKOUT_S)
        if st != 200:
            return fail(f"CONTINUE: HTTP {st} {r.get('error')}")
        time.sleep(a.settle)
        print("  ok   on air")
        runs = []
        for _ in range(3):  # each reading covers the last half second
            time.sleep(0.55)
            st, p = call(api, "GET", "/performance")
            if st == 200 and p.get("valid", True) and p.get("fps"):
                runs.append(p)
        if runs:
            fps = sorted(p["fps"] for p in runs)[len(runs) // 2]
            target, budget = runs[-1].get("targetFps", 0), runs[-1].get("budgetMs", 0)
            cpu, gpu = (max((p.get(k) or {}).get("avg") or 0 for p in runs) for k in ("cpuMs", "gpuMs"))
            slow = fps < target * 0.97 or max(cpu, gpu) > budget
            print(f"  {'WARN' if slow else 'ok  '} {fps:.1f} of {target:.1f} fps with every layer that's up "
                  f"(CPU {cpu:.1f} ms, GPU {gpu:.1f} ms, budget {budget:.1f} ms)" + (": TOO SLOW for air" if slow else ""))
        else:
            print("  WARN the engine gave no frame timing")

    if a.snapshot:
        st, png = call(api, "GET", "/output/snapshot")
        if st != 200 or not isinstance(png, bytes):
            return fail(f"snapshot: HTTP {st}")
        os.makedirs(os.path.dirname(os.path.abspath(a.snapshot)), exist_ok=True)
        with open(a.snapshot, "wb") as f:
            f.write(png)
        print(f"  ok   {a.snapshot}")
        if a.over:
            top = Image.open(a.snapshot).convert("RGBA")
            under = Image.open(a.over).convert("RGBA").resize(top.size)
            under.alpha_composite(top)
            path = os.path.splitext(a.snapshot)[0] + "_over.png"
            under.convert("RGB").save(path)
            print(f"  ok   {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
