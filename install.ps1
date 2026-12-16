# DeskPilot installer for Windows.
# Run from the repo folder:  powershell -ExecutionPolicy Bypass -File install.ps1
$ErrorActionPreference = "Stop"

Write-Host "DeskPilot setup" -ForegroundColor Cyan

# 1. Python 3.10+
$py = Get-Command python -ErrorAction SilentlyContinue
if (-not $py) {
    Write-Host "Python is not installed. Install Python 3.10 or newer from https://www.python.org/downloads/" -ForegroundColor Red
    Write-Host "(tick 'Add python.exe to PATH' during setup), then run this script again."
    exit 1
}
$ver = python -c "import sys; print(f'{sys.version_info[0]}.{sys.version_info[1]}')"
if ([version]$ver -lt [version]"3.10") {
    Write-Host "Python $ver found; DeskPilot needs 3.10 or newer." -ForegroundColor Red
    exit 1
}
Write-Host "Python $ver found."

# 2. Install DeskPilot and its libraries (adds a `deskpilot` command)
Write-Host "Installing DeskPilot..."
python -m pip install --upgrade --quiet pip
python -m pip install --quiet -e $PSScriptRoot
if ($LASTEXITCODE -ne 0) { Write-Host "pip install failed." -ForegroundColor Red; exit 1 }

# 3. API key (optional here: DeskPilot also asks on first launch)
$existing = [Environment]::GetEnvironmentVariable("ANTHROPIC_API_KEY", "User") -or (Test-Path "$env:APPDATA\DeskPilot\key.dat")
if ($existing) {
    Write-Host "An Anthropic API key is already saved for your Windows user."
} else {
    Write-Host ""
    Write-Host "Paste your Anthropic API key (from https://platform.claude.com/keys/api-keys)."
    Write-Host "Press Enter to skip; DeskPilot will ask on first launch."
    $secure = Read-Host "API key" -AsSecureString
    $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try { $key = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }   # wipe the unprotected copy from memory
    if ($key) {
        # Stored encrypted with Windows DPAPI (only your account can read it). Sent through stdin, never argv.
        $key | python -c "import sys; from deskpilot import keys; keys.save(sys.stdin.read())"
        $key = $null
        if ($LASTEXITCODE -eq 0) { Write-Host "Key saved, encrypted, for your Windows user." }
    }
}

Write-Host ""
Write-Host "Done. Start DeskPilot with:  deskpilot   (or double-click run.bat)" -ForegroundColor Green
