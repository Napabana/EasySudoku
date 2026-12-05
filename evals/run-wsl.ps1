[CmdletBinding()]
param(
    [ValidateSet('smoke', 'pilot', 'standard480', 'small', 'edge', 'verification', 'dialogue', 'ocr')]
    [string]$Suite = 'smoke',
    [string]$RunId,
    [int]$Budget,
    [string]$Distribution = 'Ubuntu-22.04-Recovered',
    [switch]$DryRun,
    [switch]$Retry
)
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$linuxRepo = (wsl.exe -d $Distribution --exec wslpath -a $repo).Trim()
if ($LASTEXITCODE) { exit $LASTEXITCODE }
$params = @('python3', '-m', 'evals.run', '--suite', $Suite)
if ($DryRun) {
    $params += '--dry-run'
} else {
    if (!$RunId -or !$Budget) { throw 'Supply -RunId and -Budget for live runs.' }
    $linuxUserHome = (wsl.exe -d $Distribution --exec printenv HOME).Trim()
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
    $cli = "$linuxUserHome/easysudoku-eval/bin/package/vendor/x86_64-unknown-linux-musl/bin/codex"
    $params += @('--codex', $cli, '--budget', $Budget, '--run-id', $RunId)
    if ($Retry) { $params += '--retry' }
}
wsl.exe -d $Distribution --cd $linuxRepo --exec @params
exit $LASTEXITCODE
