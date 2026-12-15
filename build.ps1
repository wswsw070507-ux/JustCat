# Build from a local Python installation. The bundled art is ready to use.
param(
    [string]$Python = "",
    [switch]$SkipInstall
)
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    if (-not $Python) {
        $Python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
        if (-not (Test-Path -LiteralPath $Python)) {
            python -m venv .venv
            if ($LASTEXITCODE -ne 0) { throw 'Unable to create virtual environment.' }
        }
    }
    if (-not $SkipInstall) {
        & $Python -m pip install -r requirements.txt pyinstaller
        if ($LASTEXITCODE -ne 0) { throw 'Install failed.' }
    }
    & $Python -B -m unittest -v test_justcat
    if ($LASTEXITCODE -ne 0) { throw 'Regression tests failed.' }
    & $Python -B -m PyInstaller --noconfirm .\JustCat.spec
    if ($LASTEXITCODE -ne 0) { throw 'Build failed.' }
    $file = (Resolve-Path -LiteralPath '.\dist\JustCat-2.0.exe').Path
    $proc = Start-Process -FilePath $file -ArgumentList '--self-test' -PassThru -WindowStyle Hidden
    if (-not $proc.WaitForExit(90000)) { throw 'Self-test timed out.' }
    if ($proc.ExitCode -ne 0) { throw 'Self-test failed.' }
    Write-Host "Ready  $file"
} finally {
    Pop-Location
}
