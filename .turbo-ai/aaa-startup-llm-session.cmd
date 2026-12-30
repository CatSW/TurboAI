@echo off
REM Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
REM Licensed under the MIT License. See LICENSE file in the project root for full license information.
REM Version 1.7

setlocal
chcp 65001 >nul
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"

REM Controllo stato e channel (exit 3 = assenti o non validi); se mancano invoca switch-skill.cmd
python "%~dp0artifacts\startup-llm-session.py" --check-state >nul 2>&1
if "%ERRORLEVEL%"=="3" (
    if exist "%~dp0switch-skill.cmd" (
        echo [WARNING] tai-state.json o channel assente/non valido - Selezionare una Skill.
        timeout /t 3
        call "%~dp0switch-skill.cmd"
        if errorlevel 1 (
            echo [ERROR] Selezione della skill annullata o non completata. Impossibile proseguire.
            timeout /t 5 >nul
            endlocal
            exit /b 1
        )
    ) else (
        echo [WARNING] Stato o channel non validi e switch-skill.cmd non trovato.
    )
)

REM Rotazione preventiva iniziale (T6.3)
call "%~dp0move-to-history.cmd"
if errorlevel 1 (
    echo [WARNING] Rotazione history completata con avvisi o errori.
)


REM Canale G: salta avvio automatico di watcher/tail-watch e banner ToLlm.txt (opt-in: --with-watchers oppure TAI_FORCE_WATCHERS=1)
set "SKIP_WATCHERS="
python -c "import json,subprocess,sys; r=subprocess.run([sys.executable, sys.argv[1], 'show'], capture_output=True, text=True, encoding='utf-8'); ch=str(json.loads(r.stdout).get('channel') or '').strip().upper() if r.returncode==0 else ''; sys.exit(10 if ch=='G' else 0)" "%~dp0artifacts\tai-state.py" >nul 2>&1
if "%ERRORLEVEL%"=="10" set "SKIP_WATCHERS=1"
if /I "%TAI_FORCE_WATCHERS%"=="1" set "SKIP_WATCHERS="
for %%A in (%*) do if /I "%%~A"=="--with-watchers" set "SKIP_WATCHERS="
if defined SKIP_WATCHERS echo [INFO] Canale G attivo: watcher e tail-watch automatici saltati [opt-in: --with-watchers oppure TAI_FORCE_WATCHERS=1].
if defined SKIP_WATCHERS goto :SkipWatchers

REM Verifica e avvia from-llm-watcher se non è già in esecuzione
powershell -NoProfile -Command "if (Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object {$_.CommandLine -like '*from-llm-watcher.py*'}) { exit 0 } else { exit 1 }" >nul 2>&1
if errorlevel 1 (
    if exist "%~dp0from-llm-watcher.cmd" (
        call "%~dp0from-llm-watcher.cmd"
    )
)

REM Verifica e avvia tail-watch se non è già in esecuzione
powershell -NoProfile -Command "if (Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object {$_.CommandLine -like '*tail-watch.py*'}) { exit 0 } else { exit 1 }" >nul 2>&1
if errorlevel 1 (
    if exist "%~dp0tail-watch.cmd" (
        call "%~dp0tail-watch.cmd"
        set "TailWatchActiveted=true"
    )
)

:SkipWatchers
cd /d "%~dp0artifacts" 2>nul || cd /d "%~dp0artifacts"
python startup-llm-session.py
set "ExitCode=%ERRORLEVEL%"
echo.

REM Estraggo la versione da Readme.md (campo versione-turbo-ai:)
set "TURBO_VER=unknown"
for /f "tokens=2 delims=:" %%A in ('findstr /I /C:"versione-turbo-ai:" "%~dp0Readme.md" 2^>nul') do (
    for /f "tokens=*" %%B in ("%%A") do set "TURBO_VER=%%~B"
)

REM Scrittura immediata di ToLlm.txt all'avvio
if defined SKIP_WATCHERS goto :SkipToLlm
if not defined TailWatchActiveted goto :SkipToLlm
    >> "%USERPROFILE%\Downloads\ToLlm.txt" echo .
    >> "%USERPROFILE%\Downloads\ToLlm.txt" echo -----------------------------------------------------------------------
    >> "%USERPROFILE%\Downloads\ToLlm.txt" echo Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
    >> "%USERPROFILE%\Downloads\ToLlm.txt" echo TurboAI %TURBO_VER%
    >> "%USERPROFILE%\Downloads\ToLlm.txt" echo READY :)
:SkipToLlm

timeout /t 10

endlocal
exit /b %ExitCode%
