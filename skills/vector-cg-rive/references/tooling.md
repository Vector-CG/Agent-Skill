# Tooling: write the RML yourself, and Windows gotchas

Read this before starting a large graphic, and when working on Windows with Python, Git Bash and ffmpeg.

## Write the RML directly; don't build a generator

**Don't write Python (or other) tools that build the graphic for you**: no script that emits or rewrites the `.rml` files, no layout or animation generator, no "build_graphic.py". Write and edit the RML yourself with your file-editing tools, one change at a time, checking each with `--verify` and a capture.

Why:

- **The RML is the source.** Designers open it through `rive push` and the Rive editor, and `rive pull` brings their changes back into the `.rml` files. A generator's next run silently overwrites their work, and anything changed in the editor has to be ported back into the script by hand.
- **The next person can't follow it.** Someone picking up the graphic, another agent or a colleague, sees generated markup with no obvious source. They have to find, read and trust the script before they can change anything.
- **The CLI's tools work on RML.** `rive docs` and `rive schema`, the `--verify` and `inspect` problems with file and line numbers, the gotchas, and `rive pull` all point at the `.rml`, not at the code that made it. Debugging through a generator adds a layer to every error.
- **Generators drift.** They grow ad-hoc helpers, regenerate ids, and turn a one-line fix into a script change plus a rebuild. It's slower over many rounds of changes, not faster.

For repetition, use RML and Rive themselves:

- **Copy a working block and edit it:** a layer, a shape with its fill, a set of keyframes. Start from the template and the recipes.
- **A component (nested artboard) for repeated parts:** put a part you'd repeat (a row, a tag) in its own artboard and place it several times.
- **Ids by hand:** keep a block of ids per file (`1:x`, `2:x`, `3:x`…, see [rml-contract-recipes.md](rml-contract-recipes.md#id-convention)). The CLI reports a duplicate id with both locations.

**Scripts are fine around the graphic, not for building it.** These are all fine:

- the skill's own `graphic_test.py`, `engine_put.py`, `engine_check.py` and `design_compare.py`;
- a `--commands` file listing the frames to capture;
- contact sheets made with Pillow;
- a driver script that plays a sequence on a test engine for a recording;
- ffmpeg encodes;
- a one-off asset conversion, such as cropping a flag image to its slot.

None of these writes the `.rml`.

## Tooling on Windows

- **Bash from Python:** `subprocess.run(["bash", ...])` can resolve to **WSL** bash, not Git Bash, and then fails to see Windows paths or the Rive CLI. Call Git Bash by its full path (`C:\Program Files\Git\usr\bin\bash.exe`), or call `rive.exe` directly.
- **ffmpeg:**
  - `-vsync` is removed in current builds, so use `-fps_mode passthrough` (or `cfr`).
  - The `drawtext` filter can crash on Windows builds without a fontconfig setup, so draw labels on frames with Pillow instead.
- **Python packages:** Pillow is needed for contact sheets. Don't assume numpy is installed; Pillow's `getbbox()` and `ImageChops` cover most image measuring.
- **Paths:** Python on Windows doesn't understand `/tmp/...` or `/c/...` paths from Git Bash. Use `C:/...` inside scripts.
