$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$python = $null
if ($env:VIRTUAL_ENV) {
    $activePython = Join-Path $env:VIRTUAL_ENV "Scripts\python.exe"
    if (Test-Path $activePython) {
        $python = $activePython
    }
}

if (-not $python) {
    foreach ($environment in @(".venv", "venv")) {
        $environmentPython = Join-Path $PSScriptRoot "$environment\Scripts\python.exe"
        if (Test-Path $environmentPython) {
            $python = $environmentPython
            break
        }
    }
}

if (-not $python) {
    $repositoryPython = Join-Path (Split-Path -Parent $PSScriptRoot) ".venv\Scripts\python.exe"
    if (Test-Path $repositoryPython) {
        $python = $repositoryPython
    }
}

if (-not $python) {
    $pythonCommand = Get-Command python -ErrorAction SilentlyContinue
    if (-not $pythonCommand) {
        throw "Python was not found. Create the backend virtual environment or install Python."
    }
    $python = $pythonCommand.Source
}

$configuredDatabaseUrl = $null
$envPath = Join-Path $PSScriptRoot ".env"
if (Test-Path $envPath) {
    foreach ($line in Get-Content $envPath) {
        if ($line -match '^\s*DATABASE_URL\s*=\s*(.*?)\s*$') {
            $configuredDatabaseUrl = $matches[1].Trim().Trim('"').Trim("'")
            break
        }
    }
}

$useConfiguredDatabase = $false
if ($configuredDatabaseUrl -and $configuredDatabaseUrl.StartsWith("sqlite:")) {
    $env:DATABASE_URL = $configuredDatabaseUrl
    $useConfiguredDatabase = $true
} elseif ($configuredDatabaseUrl) {
    try {
        $databaseUri = [System.Uri]$configuredDatabaseUrl
        if ($databaseUri.Host -in @("localhost", "127.0.0.1", "::1")) {
            $env:DATABASE_URL = $configuredDatabaseUrl
            $useConfiguredDatabase = $true
        }
    } catch {
        throw "DATABASE_URL in backend/.env is not a valid database URL."
    }
}

if ($useConfiguredDatabase) {
    Write-Host "Using the local database configured in backend/.env."
} else {
    $databasePath = Join-Path $PSScriptRoot "db.sqlite3"
    $databaseUrlPath = $databasePath.Replace([char]92, [char]47)
    $env:DATABASE_URL = "sqlite:///$databaseUrlPath"
    Write-Host "Using local SQLite database: $databasePath"
    if ($configuredDatabaseUrl) {
        Write-Warning "Ignoring non-local DATABASE_URL for local development."
    }
}

$env:DEBUG = "True"
$env:ALLOWED_HOSTS = "localhost,127.0.0.1"

& $python manage.py check
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

& $python manage.py migrate --noinput
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

& $python manage.py runserver 127.0.0.1:8000
exit $LASTEXITCODE
