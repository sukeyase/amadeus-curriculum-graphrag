@echo off
setlocal
chcp 65001 >nul
pushd "%~dp0" || exit /b 1
if not exist ".venv\Scripts\python.exe" (
  python -X utf8 -m venv .venv || goto fail
)
set "PY=.venv\Scripts\python.exe"
"%PY%" -X utf8 -c "import sys; assert sys.version_info >= (3,11)" || goto fail
if exist ".venv\installed.txt" (
  fc /b requirements.txt .venv\installed.txt >nul && goto model
)
"%PY%" -X utf8 -m pip install -r requirements.txt || goto fail
copy /y requirements.txt ".venv\installed.txt" >nul
:model
"%PY%" -X utf8 download_model.py || goto fail
echo 请用浏览器访问 http://127.0.0.1:8501/ ，按 Ctrl+C 退出。
"%PY%" -X utf8 server.py || goto fail
popd
exit /b 0
:fail
echo 请确认已安装 64 位 Python 3.11 或更高版本，并检查上方的报错信息。
popd
pause
exit /b 1
