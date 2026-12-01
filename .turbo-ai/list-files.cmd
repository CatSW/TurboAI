@echo off
REM Copyright (c) 2026 Stefano Vesco (IK0VCK) - CatSW. All rights reserved.
REM Licensed under the MIT License. See LICENSE file in the project root for full license information.
REM Version 3.0

cls

chcp 65001 >nul
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"

py "%~dp0artifacts\list-files.py"
set "ExitCode=%ERRORLEVEL%"
echo.

exit /b %ExitCode%

