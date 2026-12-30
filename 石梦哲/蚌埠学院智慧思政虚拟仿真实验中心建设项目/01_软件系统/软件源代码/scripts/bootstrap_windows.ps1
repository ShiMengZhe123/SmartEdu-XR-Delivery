$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$RuntimeRoot = Join-Path $ProjectRoot ".runtime"
$BootstrapPython = Join-Path $RuntimeRoot "uv-bootstrap\Scripts\python.exe"
$UvExe = Join-Path $RuntimeRoot "uv-bootstrap\Scripts\uv.exe"

Write-Host "SmartEdu Windows environment bootstrap"
Write-Host "Project: $ProjectRoot"

if (-not (Test-Path -LiteralPath $VenvPython -PathType Leaf)) {
    if (-not (Test-Path -LiteralPath $BootstrapPython -PathType Leaf)) {
        Write-Host "[1/4] Creating isolated bootstrap environment with existing Python..."
        New-Item -ItemType Directory -Path $RuntimeRoot -Force | Out-Null
        python -m venv (Join-Path $RuntimeRoot "uv-bootstrap")
    }

    if (-not (Test-Path -LiteralPath $UvExe -PathType Leaf)) {
        Write-Host "[2/4] Installing the bootstrap-only uv tool..."
        & $BootstrapPython -m pip install --disable-pip-version-check uv
        if ($LASTEXITCODE -ne 0) {
            throw "Unable to install the isolated uv bootstrap tool."
        }
    }

    Write-Host "[3/4] Installing project-local Python 3.12..."
    $env:UV_PYTHON_INSTALL_DIR = Join-Path $RuntimeRoot "python"
    $env:UV_CACHE_DIR = Join-Path $RuntimeRoot "uv-cache"
    & $UvExe python install 3.12 --no-bin
    if ($LASTEXITCODE -ne 0) {
        throw "Unable to install Python 3.12 into the project runtime."
    }

    $Python312 = & $UvExe python find 3.12
    if ($LASTEXITCODE -ne 0 -or -not $Python312) {
        throw "Unable to locate the project-local Python 3.12 interpreter."
    }

    Write-Host "[4/4] Creating .venv and installing locked dependencies..."
    & $UvExe venv --python $Python312 --seed .venv
    if ($LASTEXITCODE -ne 0) {
        throw "Unable to create the project virtual environment."
    }
} else {
    Write-Host "Existing .venv found; it will be reused without deletion."
}

& $VenvPython -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) {
    throw "Dependency installation failed."
}

& $VenvPython manage.py check
if ($LASTEXITCODE -ne 0) {
    throw "Django system check failed."
}

& $VenvPython manage.py migrate --noinput
if ($LASTEXITCODE -ne 0) {
    throw "Database migration failed; existing data has not been reset."
}

& $VenvPython manage.py init_role_groups
if ($LASTEXITCODE -ne 0) {
    throw "Standard role group initialization failed."
}

Write-Host ""
Write-Host "Environment ready. See README.md for the platform launcher and developer commands."
