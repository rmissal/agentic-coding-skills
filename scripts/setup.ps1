# setup.ps1 — PowerShell launcher for scripts/setup.sh.
# The real logic lives in setup.sh, which runs natively under Git Bash on
# Windows (directory junctions via mklink /J need no admin rights).
$ErrorActionPreference = "Stop"

$bashPath = $null
$cmd = Get-Command bash -ErrorAction SilentlyContinue
if ($cmd) {
    $bashPath = $cmd.Source
} else {
    $candidates = @(
        (Join-Path $env:ProgramFiles "Git\bin\bash.exe"),
        (Join-Path ${env:ProgramFiles(x86)} "Git\bin\bash.exe"),
        (Join-Path $env:LOCALAPPDATA "Programs\Git\bin\bash.exe")
    )
    foreach ($candidate in $candidates) {
        if ($candidate -and (Test-Path $candidate)) {
            $bashPath = $candidate
            break
        }
    }
}

if ($bashPath) {
    & $bashPath "$PSScriptRoot/setup.sh" @args
    exit $LASTEXITCODE
} else {
    Write-Error "Git Bash not found. Install Git for Windows (https://git-scm.com/download/win), then re-run, or run scripts/setup.sh from any bash shell."
    exit 1
}
