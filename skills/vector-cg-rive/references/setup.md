# Setup: the Rive CLI, signing in, and finding docs

Read this when the CLI is missing or signed out, when publishing asks about a workspace, or when you need Rive documentation beyond the CLI's own.

## Checks before you start

- `rive --version` (installed in `~/.rive/bin`; on Windows add it to `PATH` for the shell if needed). `rive doctor` checks the install. If the CLI isn't there, see **Installing the Rive CLI** below.
- **A `.riv` needs a signed-in CLI.** Signed out, `--verify`, `inspect` and `--screenshot` all work, but nothing is written to disk. The user runs `rive login` once (it opens a browser). Then `rive <dir> --publish` writes `build/<name>.riv`.
- **Workspace and watermark:** `--publish` asks which workspace to count against when the account has several. Ask the user which one, then set it with `rive workspace <id>` (it's remembered). A workspace below the Cadet plan adds a Rive watermark. A watermarked file must never go to air, so check the first engine snapshot. A file without scripts publishes unsigned, the same size as the local build.
- On Windows the installer's `PATH` change only reaches new terminals (VS Code keeps the PATH it started with). Until then, use `& "$env:USERPROFILE\.rive\bin\rive.exe"`.
- The engine (`VectorCG.exe`) must be a **test engine**, never one on air: LOAD replaces whatever is loaded. See **Locked engines** in SKILL.md.
- **Don't put drafts in the engine's graphics folder.** The scripts send the `.riv` as its bytes (`POST /api/graphic/load` and `/api/graphic/describe` with `"data"` base64 and `"name"`); the engine keeps them in memory only, as `upload:<name>`. Uploads aren't shader-warmed, so their first frames may hitch. Only an older engine without uploads gets a copy in `graphics/test/`.

## Installing the Rive CLI

Look for it first: `rive --version`, then `~/.rive/bin/rive` (`%USERPROFILE%\.rive\bin\rive.exe` on Windows), since a fresh install may not be on this shell's `PATH` yet. If it isn't installed, **ask the user before installing**, because the installer downloads and runs a script from Rive. Then use Rive's official installer (from `rive docs getting-started`):

| Platform | Command |
|---|---|
| Windows x64 (PowerShell) | `irm https://releases.rive.app/cli/install.ps1 \| iex` |
| macOS (Apple Silicon) / Linux x64 | `curl -fsSL https://releases.rive.app/cli/install.sh \| sh` |

- **Windows:** use the PowerShell installer, even from Git Bash, where `install.sh` stops and points to `install.ps1`. The installer adds `%USERPROFILE%\.rive\bin` to the user `PATH` and to the current session. Other terminals, and VS Code until it restarts, keep their old `PATH`, so call the CLI by its full path there.
- **macOS / Linux:** the installer prints an `export PATH=...` line if `~/.rive/bin` isn't on `PATH`. Add it to the shell profile.
- **Platforms:** releases ship only for Windows x64, macOS on Apple Silicon and Linux x64.
- **After installing:** run `rive --version` and `rive doctor`. The user then runs `rive login` themselves, because it opens a browser to approve. Without it, nothing is written to disk.
- **Updates:** `rive update` installs the latest release. A build below the required minimum exits with code 8 until it's updated.

## Finding documentation

The authoritative docs ship with the engine, in the `docs/` folder next to `VectorCG.exe` (use the copy from the engine you test against): `RENDERER_CONTRACT.md` (what a file must contain), `RIVE_GRAPHICS_GUIDE.md` (how graphics are structured) and `CONTROL_API.md` (REST and MCP). Read the contract before your first graphic. For RML itself, use the CLI's own reference rather than memory: `rive docs <topic>`, `rive schema <Type>`, `rive docs gotchas` (`rive docs --search <text>` greps every topic).

**Searching Rive's website.** For anything the CLI docs don't cover (editor features, runtime APIs, concepts such as data binding or layouts), search rive.app's docs through its agent search API rather than crawling pages:

```
GET https://rive.app/docs/.well-known/search?q=<keywords or a natural-language question, URL-encoded>
```

It returns ranked results as Markdown, each with its `Source:` URL. Fetch a source page only if the excerpt isn't enough. Much of the site is about the editor and the app runtimes (Android, iOS, web), so check that a result applies to RML and the C++ runtime the engine uses before relying on it. Search with generic Rive terms, never the user's names, project or show details. (Endpoint published by rive.app per [Cloudflare AI Search for agents](https://developers.cloudflare.com/ai-search/how-to/search-for-agents/).)
