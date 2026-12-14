#!/usr/bin/env bash
# Install the vector-cg-rive skill into an agent's skills folder by linking (or copying) the
# skills/vector-cg-rive folder of this checkout. Claude Code and Codex can also install it as a
# plugin (see README.md); this script is for agents that read skill folders, or for a checkout
# you are editing.
#
#   ./install.sh [--agent claude|codex|agents] [--project <dir>] [--dest <skills dir>] [--copy] [--force]
#
#   --agent    which skills folder to use (default: agents)
#                claude:  ~/.claude/skills        or <project>/.claude/skills
#                codex:   ~/.codex/skills         or <project>/.agents/skills
#                agents:  ~/.agents/skills        or <project>/.agents/skills (read by many open agents)
#   --project  install for one project instead of for the user
#   --dest     any other skills folder (overrides --agent and --project)
#   --copy     copy instead of linking (a link follows this checkout as it changes)
#   --force    replace an existing install
#   --uninstall  remove the install from that folder
#
# On Windows use install.ps1; from Git Bash this script copies, because Git Bash can't
# reliably make links.
set -euo pipefail

name="vector-cg-rive"
src="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/skills/$name"
agent="agents" project="" dest="" mode="link" force=0 uninstall=0

die() { echo "install.sh: $*" >&2; exit 1; }
while [ $# -gt 0 ]; do
  case "$1" in
    --agent) agent="${2:-}"; shift 2 ;;
    --project) project="${2:-}"; shift 2 ;;
    --dest) dest="${2:-}"; shift 2 ;;
    --copy) mode="copy"; shift ;;
    --force) force=1; shift ;;
    --uninstall) uninstall=1; shift ;;
    -h|--help) sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) die "unknown option $1 (see --help)" ;;
  esac
done

[ -f "$src/SKILL.md" ] || die "no skill at $src: run this script from a checkout of the repository"

if [ -z "$dest" ]; then
  if [ -n "$project" ]; then
    [ -d "$project" ] || die "no project folder $project"
    project="$(cd "$project" && pwd)"
    case "$agent" in
      claude) dest="$project/.claude/skills" ;;
      codex|agents) dest="$project/.agents/skills" ;;
      *) die "--agent must be claude, codex or agents" ;;
    esac
  else
    case "$agent" in
      claude) dest="$HOME/.claude/skills" ;;
      codex) dest="$HOME/.codex/skills" ;;
      agents) dest="$HOME/.agents/skills" ;;
      *) die "--agent must be claude, codex or agents" ;;
    esac
  fi
fi
target="$dest/$name"

if [ "$uninstall" = 1 ]; then
  if [ -L "$target" ]; then rm "$target"
  elif [ -d "$target" ]; then
    [ -f "$target/SKILL.md" ] || die "$target doesn't look like this skill; not removing it"
    rm -rf "$target"
  else echo "Nothing installed at $target"; exit 0
  fi
  echo "Removed $target"; exit 0
fi

case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) [ "$mode" = link ] && { mode="copy"; echo "Git Bash: copying instead of linking (use install.ps1 for a link)"; } ;; esac

if [ -L "$target" ] && [ "$(readlink "$target")" = "$src" ] && [ "$mode" = link ]; then
  echo "Already installed: $target -> $src"; exit 0
fi
if [ -e "$target" ] || [ -L "$target" ]; then
  [ "$force" = 1 ] || die "$target already exists; rerun with --force to replace it"
  if [ -L "$target" ]; then rm "$target"
  else
    [ -f "$target/SKILL.md" ] || die "$target doesn't look like this skill; not replacing it"
    rm -rf "$target"
  fi
fi

mkdir -p "$dest"
if [ "$mode" = link ]; then
  ln -s "$src" "$target"
  echo "Linked $target -> $src"
else
  mkdir -p "$target"
  (cd "$src" && tar --exclude='./build' --exclude='*/build' --exclude='__pycache__' --exclude='.ids.lock' -cf - .) \
    | (cd "$target" && tar -xf -)
  echo "Copied the skill to $target"
fi
echo "Start a new agent session so it picks the skill up."
