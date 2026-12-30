@echo off
setlocal
chcp 65001 > nul
cd /d "%~dp0.."
if not exist ".venv\Scripts\python.exe" exit /b 1
:menu
choice /c 123456 /n /m "1 启动公网  2 查看公网地址  3 停止公网  4 打开本机预览  5 停止本机预览  6 退出"
if errorlevel 6 exit /b 0
if errorlevel 5 goto stoplocal
if errorlevel 4 goto local
if errorlevel 3 goto stop
if errorlevel 2 goto status
start "SmartEdu XR 在线检查" "%CD%\.venv\Scripts\python.exe" "%CD%\tools\online_review.py" start
goto menu
:status
".venv\Scripts\python.exe" tools\online_review.py status
goto menu
:stop
".venv\Scripts\python.exe" tools\online_review.py stop
goto menu
:local
".venv\Scripts\python.exe" tools/online_review.py open-local
goto menu
:stoplocal
".venv\Scripts\python.exe" tools/online_review.py stop --local-only
goto menu
