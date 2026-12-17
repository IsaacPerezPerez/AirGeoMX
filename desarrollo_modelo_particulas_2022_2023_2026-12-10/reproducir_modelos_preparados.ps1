$ErrorActionPreference = 'Stop'
$dev = $PSScriptRoot
$root = Split-Path -Parent $dev
$envDir = Join-Path $dev '.venv'
$python = Join-Path $envDir 'Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) {
    $base = $null
    $pyCmd = Get-Command py -ErrorAction SilentlyContinue
    if ($pyCmd) {
        & $pyCmd.Source -3.11 -c "import sys; assert sys.version_info[:3] == (3,11,9)" 2>$null
        if ($LASTEXITCODE -eq 0) { & $pyCmd.Source -3.11 -m venv $envDir; if ($LASTEXITCODE -eq 0) { $base = $true } }
    }
    if (-not $base) {
        $candidate = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python311\python.exe'
        if (Test-Path -LiteralPath $candidate) { & $candidate -c "import sys; assert sys.version_info[:3] == (3,11,9)" 2>$null; if ($LASTEXITCODE -eq 0) { & $candidate -m venv $envDir; if ($LASTEXITCODE -eq 0) { $base = $true } } }
    }
    if (-not $base) {
        $candidate = (Get-Command python -ErrorAction SilentlyContinue).Source
        if ($candidate) { & $candidate -c "import sys; assert sys.version_info[:3] == (3,11,9)" 2>$null; if ($LASTEXITCODE -eq 0) { & $candidate -m venv $envDir; if ($LASTEXITCODE -eq 0) { $base = $true } } }
    }
    if (-not $base) { throw 'No se encontró Python 3.11.9.' }
}
& $python -c "import sys; assert sys.version_info[:3] == (3,11,9)"
if ($LASTEXITCODE -ne 0) { throw 'El entorno no usa Python 3.11.9.' }
$wheelhouse = Join-Path $root 'app_zmvm_anual\wheelhouse'
& $python -m pip install --no-index --find-links $wheelhouse -r (Join-Path $dev 'requirements-lock.txt')
if ($LASTEXITCODE -ne 0) { throw 'Falló la instalación offline de dependencias.' }
Push-Location $dev
try {
    & $python 'scripts\train_select_2022.py'
    if ($LASTEXITCODE -ne 0) { throw 'Falló el ajuste y la selección con validación 2022.' }
    & $python 'scripts\evaluate_external_2023.py'
    if ($LASTEXITCODE -ne 0) { throw 'Falló la evaluación externa 2023.' }
    & $python 'scripts\demo_adapter_prediction.py'
    if ($LASTEXITCODE -ne 0) { throw 'Falló la demostración del adaptador.' }
} finally { Pop-Location }
