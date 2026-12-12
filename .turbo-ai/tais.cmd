@echo off
REM Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
REM Licensed under the MIT License. See LICENSE file in the project root for full license information.
REM Version 1.0

setlocal
chcp 65001 >nul
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"

if "%~1"=="" (
    echo.
    echo Uso: lanciare da PowerShell nella cartella .turbo-ai
    echo.
    echo   .\tais ^<comando^> [argomenti]
    echo.
    echo Esempi:
    echo   .\tais show
    echo   .\tais validate
    echo   .\tais set --role plan-executor --role-recover= --tid 2.13
    echo   .\tais advance
    echo   .\tais enter-role plan-updater
    echo   .\tais restore
    echo   .\tais tag
    echo   .\tais check-commit --tid 2.12
    echo.
    endlocal
    exit /b 1
)

python "%~dp0artifacts\tai-state.py" %*
set "ExitCode=%ERRORLEVEL%"
endlocal
exit /b %ExitCode%
