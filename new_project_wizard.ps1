Param(
    [string]$ProjectName,
    [string]$WorkspaceRoot = "C:\development",
    [switch]$NonInteractive,
    [switch]$Json,
    [switch]$OpenVSCode,
    [switch]$EnableFullLogging
)

$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$wizardPath = Join-Path $scriptDir "bootstrap_wizard.py"

if (-not (Test-Path $wizardPath)) {
    Write-Error "bootstrap_wizard.py not found at $wizardPath"
}

$pyCommand = Get-Command py -ErrorAction SilentlyContinue
if (-not $pyCommand) {
    Write-Error "Python launcher 'py' was not found. Install Python and ensure 'py' is available."
}

$argsList = @($wizardPath)
if ($ProjectName) {
    $argsList += @("--project-name", $ProjectName)
}
if ($WorkspaceRoot) {
    $argsList += @("--workspace-root", $WorkspaceRoot)
}
if ($NonInteractive) {
    $argsList += "--non-interactive"
}
if ($Json) {
    $argsList += "--json"
}
if ($OpenVSCode) {
    $argsList += @("--open-vscode", "true")
}
if ($EnableFullLogging) {
    $argsList += @("--enable-full-logging", "true")
}

Push-Location $scriptDir
try {
    & py -3 @argsList
    $exitCode = $LASTEXITCODE
} finally {
    Pop-Location
}

if ($exitCode -ne 0) {
    Write-Host ""
    Write-Host "Bootstrap wizard failed." -ForegroundColor Red
    exit $exitCode
}

Write-Host ""
Write-Host "Done." -ForegroundColor Green
