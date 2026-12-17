@echo off
setlocal DisableDelayedExpansion

rem Resolve a supplied project before switching to the engine directory.
set "LT_PROJECT="
if /i "%~1"=="play" if not "%~2"=="" set "LT_PROJECT=%~f2"
if /i "%~x1"==".ltproj" set "LT_PROJECT=%~f1"
cd /d "%~dp0" || exit /b 1

if not defined LT_GPU_DISPLAY set "LT_GPU_DISPLAY=1"
set "LT_UV=uv.exe"
where.exe /q uv.exe
if errorlevel 1 set "LT_UV=%LOCALAPPDATA%\Programs\Python\Python310\Scripts\uv.exe"

if /i "%~1"=="edit" goto Edit
if /i "%~1"=="play" goto Play
if defined LT_PROJECT goto Play
if not "%~1"=="" goto Usage

choice /c EP /n /m "[E] Open editor  [P] Play default.ltproj "
if errorlevel 3 goto Failed
if errorlevel 2 goto Play
if errorlevel 1 goto Edit
exit /b 0

:Edit
"%LT_UV%" run --python 3.12 --with-requirements requirements_editor.txt python -u run_editor.py
goto Done

:Play
if not defined LT_PROJECT set "LT_PROJECT=%CD%\default.ltproj"
"%LT_UV%" run --python 3.12 --with-requirements requirements_engine.txt python -u run_engine.py --project "%LT_PROJECT%"
goto Done

:Usage
echo Usage: %~nx0 edit ^| play [project.ltproj]
echo You can also drag a .ltproj folder onto this launcher to play it.
exit /b 2

:Done
if not errorlevel 1 exit /b 0

:Failed
set "LT_EXIT=%errorlevel%"
echo.
pause
exit /b %LT_EXIT%
