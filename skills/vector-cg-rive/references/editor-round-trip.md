# Round trip with the Rive editor (verified)

Read this when the user has said yes to having the finished graphic in the Rive editor (workflow step 8), or when pulling a designer's changes back into RML.

The graphic is built and tested with the CLI first. The editor is where people look at it and change it afterwards, not how you build it: even with an editor open, keep working in the RML and the CLI.

Designers work in the editor and the agent works in RML, on the same file:

1. **Before handing over, set realistic authored text.** The editor's canvas and `capture_artboard` show the setup pose without data, so literal probes (`NAME-LITERAL`) are what the designer sees. Switch them to the `Default` values once the binds are proven.
2. **Commit the project to git**, then `rive push <dir> --project=<id> --yes --name="<label>"`. Ask the user which project. The first push creates a new file and records `push.fileId` in `rive.yaml`. It also writes an `id` into every RML element, so commit again after it.
3. **The user opens the file in the Rive desktop app.** `rive open <fileId>` opens the web editor in the browser instead. If the editor's MCP is configured, `session_info` shows which file is the active tab.
4. **Make changes in the RML, then push again.** Use the editor's MCP only when the user asks you to work in the open editor, and pull the result back into RML straight after. The MCP (`http://127.0.0.1:9791/mcp`) isn't registered by the plugin; the user adds it if they want it. It can inspect and edit the file: `validate_structure`, `list_artboards`, `viewmodel_editor` (`listViewModels`, `listDataBinds`, `modifyDataBind`), `find_objects`, `query_objects`, `set_property_values` (a `propertyValues` map), and `animation_editor` (`queryKeyFrames`, `modifyKeyFrames`). Keyframes move only through `modifyKeyFrames` `change`. After any write, `queryKeyFrames` to check no stray keys appeared.
5. **`rive pull <dir> --yes`** brings the editor's version back, file by file, with stable ids. `git diff` shows the real changes. Expect noise, not losses:
   - comments and blank lines are gone;
   - attributes at their default values are omitted;
   - numbers come back as float32 (`-2.44825` → `-2.4482501`);
   - text styles gain `familyName`/`styleName`;
   - font files are re-downloaded under their asset names (`Archivo Black.ttf`), and pull lists the old ones as "not in the remote file". Delete those.
6. **Rebuild and prove it:** `--verify`, `inspect`, `--screenshot --compare=<render from before>` (only the edited areas should differ), `--publish`, `engine_check.py`.

**Relative binds survive.** A bind the designer makes relative comes back as `nameBased="true"` with its id path intact. It builds, renders under `--data`, and plays and updates in the engine (tested on CLI 1.14.1). The CLI docs' warning applies to *hand-written* `nameBased` binds, which have no names table; leave the flag off in RML you write.
