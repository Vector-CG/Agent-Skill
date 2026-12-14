<#
.SYNOPSIS
Install the vector-cg-rive skill into an agent's skills folder.

.DESCRIPTION
Links (a directory junction, no admin rights needed) or copies the skills\vector-cg-rive folder
of this checkout into an agent's skills folder. Claude Code and Codex can also install it as a
plugin (see README.md); this script is for agents that read skill folders, or for a checkout
you are editing.

  -Agent    which skills folder to use (default: agents)
              claude:  ~\.claude\skills   or <project>\.claude\skills
              codex:   ~\.codex\skills    or <project>\.agents\skills
              agents:  ~\.agents\skills   or <project>\.agents\skills (read by many open agents)
  -Project  install for one project instead of for the user
  -Dest     any other skills folder (overrides -Agent and -Project)
  -Copy     copy instead of linking (a link follows this checkout as it changes)
  -Force    replace an existing install
  -Uninstall  remove the install from that folder

.EXAMPLE
.\install.ps1 -Agent claude
.EXAMPLE
.\install.ps1 -Agent codex -Project C:\work\show-graphics
#>
param(
    [ValidateSet("claude", "codex", "agents")] [string] $Agent = "agents",
    [string] $Project,
    [string] $Dest,
    [switch] $Copy,
    [switch] $Force,
    [switch] $Uninstall
)
$ErrorActionPreference = "Stop"
$name = "vector-cg-rive"
$src = Join-Path $PSScriptRoot "skills\$name"
if (-not (Test-Path (Join-Path $src "SKILL.md"))) {
    throw "No skill at ${src}: run this script from a checkout of the repository."
}

if (-not $Dest) {
    if ($Project) {
        if (-not (Test-Path $Project -PathType Container)) { throw "No project folder $Project" }
        $Project = (Resolve-Path $Project).Path
        $Dest = if ($Agent -eq "claude") { Join-Path $Project ".claude\skills" } else { Join-Path $Project ".agents\skills" }
    } else {
        $Dest = switch ($Agent) {
            "claude" { Join-Path $HOME ".claude\skills" }
            "codex"  { Join-Path $HOME ".codex\skills" }
            "agents" { Join-Path $HOME ".agents\skills" }
        }
    }
}
$target = Join-Path $Dest $name

function Test-Link($path) {
    $item = Get-Item -LiteralPath $path -Force -ErrorAction SilentlyContinue
    return $item -and ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)
}
function Remove-Install($path) {
    if (Test-Link $path) {
        # remove the junction only, never what it points to
        [IO.Directory]::Delete($path)
    } else {
        if (-not (Test-Path (Join-Path $path "SKILL.md"))) { throw "$path doesn't look like this skill; not touching it." }
        Remove-Item -LiteralPath $path -Recurse -Force
    }
}

if ($Uninstall) {
    if (Test-Path -LiteralPath $target) { Remove-Install $target; "Removed $target" } else { "Nothing installed at $target" }
    return
}

if (Test-Path -LiteralPath $target) {
    $item = Get-Item -LiteralPath $target -Force
    if (-not $Copy -and (Test-Link $target) -and ($item.Target -contains $src -or "$($item.Target)" -eq $src)) {
        "Already installed: $target -> $src"
        return
    }
    if (-not $Force) { throw "$target already exists; rerun with -Force to replace it." }
    Remove-Install $target
}

New-Item -ItemType Directory -Force -Path $Dest | Out-Null
if ($Copy) {
    New-Item -ItemType Directory -Force -Path $target | Out-Null
    robocopy $src $target /E /XD build __pycache__ /XF .ids.lock /NFL /NDL /NJH /NJS /NP | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "Copy failed (robocopy exit $LASTEXITCODE)" }
    $global:LASTEXITCODE = 0
    "Copied the skill to $target"
} else {
    New-Item -ItemType Junction -Path $target -Target $src | Out-Null
    "Linked $target -> $src"
}
"Start a new agent session so it picks the skill up."
