# Installs WhisperX Transcriber for the current user: gets Python and Qt into
# .venv with uv, and adds a Start menu shortcut. Safe to run again to update.
param([string]$ShortcutFolder = [Environment]::GetFolderPath('Programs'))
$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Host 'uv is needed first. Install it with:  winget install astral-sh.uv'
    Write-Host 'Then open a new terminal and run this script again.'
    exit 1
}

uv sync --no-dev --project $here
if ($LASTEXITCODE -ne 0) {
    Write-Host 'uv could not finish. If WhisperX Transcriber is running, quit it from the tray and try again.'
    exit 1
}

$exe = Join-Path $here '.venv\Scripts\whisperx-transcriber.exe'
$shortcut = Join-Path $ShortcutFolder 'WhisperX Transcriber.lnk'
$link = (New-Object -ComObject WScript.Shell).CreateShortcut($shortcut)
$link.TargetPath = $exe
$link.WorkingDirectory = $here
$link.IconLocation = Join-Path $here 'src\whisperx_transcriber\ui\icon.ico'
$link.Description = 'Transcribes watched folders and dropped files with WhisperX'
$link.Save()

Write-Host "Installed. Start 'WhisperX Transcriber' from the Start menu."
