@echo off
REM Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
REM Licensed under the MIT License. See LICENSE file in the project root for full license information.
REM Version 1.0
chcp 65001 >nul
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"

REM Root = cartella padre di .turbo-ai, senza backslash finale
REM (un backslash prima delle virgolette di --root "..." romperebbe il quoting).
for %%I in ("%~dp0..") do set "TAI_ROOT=%%~fI"

REM Argomenti extra (%*) inoltrati alla shell, es. --selftest-start.
if exist "%TAI_ROOT%\Tools\TAIGUI\artifacts\publish\TAIGUI.exe" (
    "%TAI_ROOT%\Tools\TAIGUI\artifacts\publish\TAIGUI.exe" --root "%TAI_ROOT%" %*
) else (
    dotnet run --project "%TAI_ROOT%\Tools\TAIGUI\TAIGUI\TAIGUI.csproj" -c Release -- --root "%TAI_ROOT%" %*
)
exit /b %ERRORLEVEL%
