# VECTOR CG Skill

An agent skill for building broadcast graphics for the **VECTOR CG** engine as Rive files. Codex or Claude writes each graphic in RML, Rive's XML markup, and compiles it with the Rive CLI, so no Rive editor is needed. It then tests the graphic headlessly and plays it through a running test engine.

You can ask Codex or Claude to make or change a lower third, bug, ticker, scoreboard or topic bar. You can also ask it to convert a design into a contract graphic or to check an existing `.riv` against the engine.

## Installing the skill

The skill also needs Python and the Rive CLI: see [Requirements](#requirements) and [Installing the Rive CLI](#installing-the-rive-cli) below.

### Codex

Install the skill from its GitHub repository:

```text
codex plugin marketplace add https://github.com/Vector-CG/Agent-Skill.git
codex plugin add vector-cg-rive@vector-cg-codex
```

This installs the packaged skill and its references, scripts, templates, and examples. Start a new Codex session, then invoke `$vector-cg-rive` or ask for a VECTOR CG graphic. The plugin does not install the Rive CLI or connect an engine; configure the engine's MCP server separately if you want Codex to call it directly.

To use a local checkout instead (for example to try changes), link the whole `skills/vector-cg-rive` directory into Codex's user skills folder. On Windows PowerShell, run from the repository root:

```powershell
New-Item -ItemType Directory -Force -Path "$HOME\.codex\skills" | Out-Null
New-Item -ItemType Junction -Path "$HOME\.codex\skills\vector-cg-rive" -Target (Resolve-Path .\skills\vector-cg-rive)
```

On macOS or Linux, run from the repository root:

```bash
mkdir -p ~/.codex/skills
ln -s "$(pwd)/skills/vector-cg-rive" ~/.codex/skills/vector-cg-rive
```

For one project, place the skill directory at `<project>/.agents/skills/vector-cg-rive` instead. Keep `SKILL.md`, `references/`, `scripts/`, `templates/`, and `examples/` together. Start a new Codex session after linking. The scripts use Python. This repository's `.mcp.json` is for the Claude Code plugin.

### Claude Code

The repo is a plugin marketplace (`.claude-plugin/marketplace.json`) holding one plugin, `vector-cg-rive`. In Claude Code:

```
/plugin marketplace add Vector-CG/Agent-Skill
/plugin install vector-cg-rive@vector-cg
```

Or from a shell: `claude plugin marketplace add Vector-CG/Agent-Skill` (or the full URL, `https://github.com/Vector-CG/Agent-Skill.git`), then `claude plugin install vector-cg-rive@vector-cg`. Append `#<tag>` to the URL to pin a release. `/plugin marketplace update vector-cg` picks up new versions; bump `version` in `.claude-plugin/plugin.json` when you release one. The plugin also registers the engine's MCP server from `.mcp.json` (port 8080), used only when an engine is running. It doesn't register the Rive editor's MCP: the skill builds with the CLI, even when an editor is open, and only offers to send the finished graphic to the editor (`rive push`).

**By hand.** Copy or link `skills/vector-cg-rive` into a Claude skills folder:

- **for all your projects:** `~/.claude/skills/vector-cg-rive`
- **for one project:** `<project>/.claude/skills/vector-cg-rive`

Claude picks it up when a request matches the skill's description. To have Claude drive the engine directly, add the MCP server from `.mcp.json` to your project.

### Other agents

Any agent that can run shell commands and edit files can use the skill, including agents running local models (Ollama and the like). Two routes:

- **Agents that load skill folders:** clone the repository (`git clone https://github.com/Vector-CG/Agent-Skill.git`), then run the install script from the clone. It links the skill folder, so it follows the checkout as you pull, or copies it with `--copy` / `-Copy`.
  ```bash
  ./install.sh                         # ~/.agents/skills/vector-cg-rive (read by many open agents)
  ./install.sh --agent claude          # ~/.claude/skills; --agent codex for ~/.codex/skills
  ./install.sh --project ~/work/show   # <project>/.agents/skills instead of your user folder
  ./install.sh --dest <skills folder>  # anywhere else
  ```
  On Windows, use `.\install.ps1` with `-Agent`, `-Project`, `-Dest`, `-Copy`, `-Force` and `-Uninstall`. It makes a directory junction, which needs no admin rights. Both scripts refuse to overwrite an existing install without `--force` / `-Force`.
- **Agents that only read `AGENTS.md`:** open the agent in this repository. The root [`AGENTS.md`](AGENTS.md) points it to `skills/vector-cg-rive/SKILL.md`.

The skill asks a lot of the model: exact RML by hand, long rules, and judging screenshots. Use a model with a long context window and reliable tool calling, and one that can see images if it is to review the contact sheets.

## What's in it

```
.claude-plugin/                  Claude Code plugin manifest and marketplace: install with /plugin (see below)
.agents/plugins/
  marketplace.json               Codex marketplace entry for this repository
plugin.json                      Codex/ChatGPT plugin manifest for automatic skill installation
AGENTS.md                        entry point for agents that read AGENTS.md rather than skills
install.sh, install.ps1          link or copy the skill into any agent's skills folder
skills/vector-cg-rive/
  SKILL.md                       the core: workflow, locked-engine rules, must-know rules, and which document to read when
  references/                    read on demand, one topic each
    setup.md                     installing the Rive CLI, signing in, workspaces, finding Rive docs
    contract-rules.md            rules that build clean but break the contract, render or engine
    rml-contract-recipes.md      RML for each renderer-contract construct
    layout-recipes.md            equal rows and columns, panels fitted to text, following an edge, wrapping, squeezing, caps, slanted ends, fitted images, windows
    data-recipes.md              converters, formulas, registers, components, lists
    packages.md                  several graphics together: consistent look, brand globals, screen plan, comparing sizes, layers
    testing.md                   CLI rehearsal, test plan and engine check, step by step
    test-plan.md                 what the graphics test plan checks, and its pass/fail rules
    memory-map-graphics.md       graphics fed from the memory map, In/Out on triggers
    animation-patterns.md        sub-element In/Outs, selectable loops, sliding background, clip wipes, designing the Out
    design-matching.md           building from a design image (list, measure, compare), reference videos, AR
    video-out.md                 CLI renders, recording the engine's NDI output, MP4s for Slack/web
    editor-round-trip.md         working with designers in the Rive editor (push / pull)
    tooling.md                   write RML by hand (no generators), Windows gotchas
    workflow-test.md             log of what has been verified, in the CLI and in the engine
  scripts/
    graphic_test.py              runs the test plan and makes a contact sheet (CLI or engine)
    design_compare.py            measures a design image and compares a render with it, in pixels
    engine_put.py                builds a graphic and puts it on a test engine, to look at it
    engine_check.py              steps a .riv through a test engine and saves snapshots
  templates/
    lower_third/                 starting project: Main artboard, Hidden/In/Out, Steps, Default instance
  examples/                      one minimal project per layout or data technique, on plain grey shapes
.mcp.json                        MCP server for a local engine (port 8080)
```

## Requirements

- **Rive CLI** (`rive`, installed in `~/.rive/bin`), signed in with `rive login`. A signed-out CLI can verify and screenshot, but it can't write a `.riv`. Use a workspace on the Cadet plan or above: lower plans watermark the file, and a watermarked file must never go to air. See [Installing the Rive CLI](#installing-the-rive-cli).
- **Python 3** for the scripts. **Pillow** is needed for the contact sheets.
- **A VECTOR CG test engine** (`VectorCG.exe`, a release download is all you need) for the engine stage. Its REST API is at `http://127.0.0.1:8080/api` and its MCP server at `/mcp`.
- **Rive's docs:** the CLI has its own reference (`rive docs <topic>`, `rive docs --search <text>`). For the rest of rive.app's docs, the skill has Claude use the site's agent search API instead of crawling pages: `GET https://rive.app/docs/.well-known/search?q=<query>` returns ranked results as Markdown.
- The engine's docs, in the `docs/` folder next to `VectorCG.exe` in the engine release (`RENDERER_CONTRACT.md`, `RIVE_GRAPHICS_GUIDE.md` and `CONTROL_API.md`). These are the authority, and the skill points to them.

## Installing the Rive CLI

Rive's official installer puts the CLI in `~/.rive/bin`. Builds are published for Windows x64, macOS on Apple Silicon and Linux x64.

**Windows (PowerShell):**

```powershell
irm https://releases.rive.app/cli/install.ps1 | iex
```

This adds `%USERPROFILE%\.rive\bin` to your user `PATH`. Terminals that were already open, and VS Code until you restart it, won't find `rive` until they restart. Use this installer from Git Bash too: `install.sh` refuses to run on Windows.

**macOS / Linux:**

```bash
curl -fsSL https://releases.rive.app/cli/install.sh | sh
```

If `~/.rive/bin` isn't on your `PATH`, the installer prints an `export PATH=...` line. Add it to your shell profile.

**Then check the install and sign in:**

```
rive --version
rive doctor
rive login
```

`rive login` opens a browser for you to approve the sign-in. `rive update` installs new releases. When an agent finds the CLI missing, the skill tells it to ask you before running the installer.

## Using it

Ask for a graphic, for example *"make a two-line lower third with a name and title"* or *"build a score bug from this design"*. The skill takes the agent through these steps:

1. Start from `templates/lower_third` and write the art, fields and timelines in RML.
2. `rive <dir> --verify` after every edit, then `rive <dir> --publish` to write `build/<name>.riv`.
3. **At the very end,** once the look and the animation are approved, run the test plan headlessly and check the contact sheet. Don't run it while you're still iterating: it slows the creative work down, and the next change makes its results stale.
   ```
   python <skill-dir>/scripts/graphic_test.py <project dir>
   ```
4. Play the graphic through a test engine:
   ```
   python <skill-dir>/scripts/engine_check.py <project dir>/build/<name>.riv
   python <skill-dir>/scripts/graphic_test.py <project dir> --engine
   ```
   A graphic that goes In and Out on memory-map triggers (a score bug, say) also needs the trigger names, for example `--in-trigger Bout/in --out-trigger Bout/out`. Here `<skill-dir>` means the installed `vector-cg-rive` folder; quote its path if it contains spaces.

The scripts upload the `.riv` to the engine as bytes, which the engine keeps in memory only. So drafts never land in the engine's graphics folder.

## Safety: test engines only

LOAD replaces whatever graphic is loaded, so the skill and its scripts only ever work against a **test engine**.

An engine on air has `mcp.onAirLock` set. Both scripts check for the lock first and stop before sending anything. The skill also tells Claude never to work around the lock by any route: REST, the console, the memory map, or changing the config.

## Repo notes

- The `tests/` folder holds graphics made while developing the skill, and git ignores it. `workflow-test.md` refers to those projects by path, but they aren't in the repo.
- `build/` output (`.riv` files, logs, contact sheets, snapshots) is ignored everywhere.

## Licence

The skill is free software, licensed under the [GNU General Public License v3.0 or later](LICENSE) (`GPL-3.0-or-later`). A copy of the licence also sits in `skills/vector-cg-rive/LICENSE`, so installed copies carry it.

Two folders are under the [MIT License](skills/vector-cg-rive/templates/LICENSE) instead, so you can build your own graphics from them without the GPL's conditions:

- `skills/vector-cg-rive/templates/` (its licence is `templates/LICENSE`)
- `skills/vector-cg-rive/examples/` (its licence is `examples/LICENSE`)

The bundled font, Montserrat (in `examples/_fonts/` and `templates/lower_third/`), is under neither licence. It keeps its own SIL Open Font License, in the `OFL.txt` beside each copy.
