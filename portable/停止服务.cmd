@echo off
setlocal
chcp 65001 >nul
title Amadeus - Course GraphRAG
pushd "%~dp0app" || goto nofiles
if not exist "runtime\python\python.exe" goto nofiles
if not exist "launcher.py" goto nofiles
if /i "%~1"=="--no-browser" (
  "runtime\python\python.exe" -E -s -B -X utf8 -u "launcher.py" --stop --no-browser
) else (
  "runtime\python\python.exe" -E -s -B -X utf8 -u "launcher.py" --stop
)
set "result=%ERRORLEVEL%"
popd
if not "%result%"=="0" pause
exit /b %result%
:nofiles
echo 请先完整解压整个 Amadeus 文件夹，再双击启动。
pause
exit /b 1
