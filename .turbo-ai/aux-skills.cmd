@echo off
REM Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
REM Licensed under the MIT License. See LICENSE file in the project root for full license information.
REM Version 1.0

setlocal
chcp 65001 >nul
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"

set "AUX_DIR=%~dp0aux-skills"
set "DL_DIR=%USERPROFILE%\Downloads"

if not exist "%AUX_DIR%" (
    echo [INFO] Cartella aux-skills non trovata: "%AUX_DIR%"
    pause
    endlocal
    exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "$ErrorActionPreference = 'Stop'; " ^
    "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; " ^
    "$auxDir = $env:AUX_DIR; " ^
    "$dlDir = $env:DL_DIR; " ^
    "$files = @(Get-ChildItem -LiteralPath $auxDir -File -Filter '*.md' | Sort-Object Name); " ^
    "if ($files.Count -eq 0) { " ^
    "    Write-Host '[INFO] Nessun file .md trovato direttamente in .turbo-ai\aux-skills\.' -ForegroundColor Yellow; " ^
    "    exit 1; " ^
    "} " ^
    "Write-Host ''; " ^
    "Write-Host 'Micro-skill disponibili in .turbo-ai\aux-skills\:' -ForegroundColor Cyan; " ^
    "Write-Host '  0) Annulla'; " ^
    "for ($i = 0; $i -lt $files.Count; $i++) { " ^
    "    Write-Host ('  {0}) {1}' -f ($i + 1), $files[$i].Name); " ^
    "} " ^
    "Write-Host ''; " ^
    "$rawChoice = Read-Host 'Seleziona il numero della micro-skill da copiare in Downloads'; " ^
    "if ([string]::IsNullOrWhiteSpace($rawChoice)) { " ^
    "    Write-Host '[INFO] Selezione annullata.' -ForegroundColor Yellow; " ^
    "    exit 1; " ^
    "} " ^
    "$choice = 0; " ^
    "if (-not [int]::TryParse($rawChoice.Trim(), [ref]$choice)) { " ^
    "    Write-Host '[ERROR] Scelta non valida: inserire un numero intero.' -ForegroundColor Red; " ^
    "    exit 1; " ^
    "} " ^
    "if ($choice -eq 0) { " ^
    "    Write-Host '[INFO] Operazione annullata dall''utente.' -ForegroundColor Yellow; " ^
    "    exit 1; " ^
    "} " ^
    "if ($choice -lt 1 -or $choice -gt $files.Count) { " ^
    "    Write-Host ('[ERROR] Scelta fuori intervallo (0..{0}).' -f $files.Count) -ForegroundColor Red; " ^
    "    exit 1; " ^
    "} " ^
    "if (-not (Test-Path -LiteralPath $dlDir)) { " ^
    "    New-Item -ItemType Directory -Path $dlDir -Force | Out-Null; " ^
    "} " ^
    "$selected = $files[$choice - 1]; " ^
    "$destPath = Join-Path -Path $dlDir -ChildPath $selected.Name; " ^
    "Copy-Item -LiteralPath $selected.FullName -Destination $destPath -Force; " ^
    "Write-Host ''; " ^
    "Write-Host ('[OK] Copiato in Downloads: {0}' -f $destPath) -ForegroundColor Green; " ^
    "Write-Host ('[AZIONE] Allega ora in chat il file "{0}" dalla cartella Downloads.' -f $selected.Name) -ForegroundColor Cyan; " ^
    "exit 0"

set "ExitCode=%ERRORLEVEL%"
echo.
if not "%ExitCode%"=="0" (
    timeout /t 4 >nul
)
endlocal
exit /b %ExitCode%
