# Agent instructions

This repository is the **vector-cg-rive** agent skill: it builds and tests broadcast graphics for the Vector-CG engine as Rive files written in RML with the Rive CLI.

## Building or testing a graphic

If you were asked to make, change or test a Vector-CG graphic (a lower third, bug, score bug, ticker, topic bar, or any `.riv` for the engine), and your agent didn't already load the skill:

1. Read [`skills/vector-cg-rive/SKILL.md`](skills/vector-cg-rive/SKILL.md) in full and follow it. It is the entry point: the workflow, the rules for test engines, and the rules that build clean but break on air.
2. Read the files under `skills/vector-cg-rive/references/` **only when SKILL.md's table says to**. Don't load them all at once.
3. Run the scripts as `python skills/vector-cg-rive/scripts/<script>.py`, or from wherever the skill is installed (`<skill-dir>/scripts/...`).
4. Never touch an engine that is on air (`mcp.onAirLock`), and ask before running anything against an engine. SKILL.md explains.

You need to be able to run shell commands and edit files. Seeing images helps a lot: the checks produce screenshots and contact sheets to review.

## Developing the skill itself

If you were asked to change the skill (its docs, scripts, examples or packaging), you aren't building a graphic, so don't follow SKILL.md's workflow. Keep these intact:

- `skills/vector-cg-rive/` stays one self-contained folder: `SKILL.md`, `references/`, `scripts/`, `templates/`, `examples/`. Installs copy or link only this folder, so nothing in it may depend on files outside it.
- The packaging: `.claude-plugin/` (Claude Code), `plugin.json` and `.agents/plugins/marketplace.json` (Codex), `.mcp.json` (MCP servers for the Claude Code plugin). Keep the version the same in both `plugin.json` files.
- Don't add a `SKILL.md` at the repository root (a plugin would load the whole repo as one skill), and don't add a `bin/` folder (Claude Code plugins put it on the user's `PATH`).
- `tests/` holds graphics made while developing the skill. It is ignored by git and isn't part of the skill.
