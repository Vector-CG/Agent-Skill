# Getting video out

Read this when the user wants a video of a graphic: a frame-accurate render from the CLI, a recording of the engine's real output, or a file to post on Slack or the web.

- **Rive CLI:** there is no video export. Render every frame with `--commands` ([design-matching.md](design-matching.md#reviewing-an-animation-frame-by-frame)), then join the frames: `ffmpeg -framerate 60 -i in_%03d.png -c:v libx264 -pix_fmt yuv420p -crf 18 -movflags +faststart out.mp4`. This shows the animation exactly as authored, frame-accurate, and needs no engine.
- **VECTOR CG engine:** it has no recorder. `snapshot` with `count` / `intervalMs` takes up to 8 frames at least 16 ms apart, which is fine for spot checks but not a video. To record what the engine actually plays, record its output: its **NDI** output with an NDI recorder (NDI Tools Studio Monitor, or OBS with an NDI source), which keeps alpha, or its **DeckLink** fill and key with capture hardware. The user runs the recorder; the agent drives the graphic.
- **Warm-up pass first:** an uploaded `.riv` isn't shader-warmed, so the first time each look appears, Rive compiles shaders and the output hitches. Play the whole sequence once, then play it again for the recorded take. Read `GET /api/performance` before and after the take: if `skippedFrames.total` and `overruns.total` haven't changed, the take dropped no frames.
- **A driver script for the take:** load the `.riv` as bytes, CONTINUE, then fire triggers and memory map values with fixed pauses, logging a timestamp for each step, so the user can find each animation in the recording. Afterwards unload and clear the memory map keys you wrote (`PATCH` them to `null`).
- **Recordings for Slack or the web:** NDI recordings are large `.mov` files (SpeedHQ with alpha). H.264 has no alpha, so composite over black:
  ```
  ffmpeg -i rec.mov -f lavfi -i "color=black:s=1920x1080:r=60000/1001" \
    -filter_complex "[1][0]overlay=shortest=1:format=auto,format=yuv420p[v]" \
    -map "[v]" -an -c:v libx264 -preset slow -crf 20 -movflags +faststart out.mp4
  ```
  Match the colour source's `r=` to the recording's rate. For a small corner graphic, also make a close-up: add `crop=w:h:x:y` after the overlay, at an even size, with no upscaling. Drop silent audio with `-an`.
