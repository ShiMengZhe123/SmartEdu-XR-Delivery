@echo off
setlocal
cd /d "%~dp0"
set "SOURCE="
for /d %%D in ("%~dp001_*") do (
  for /d %%S in ("%%~fD\*") do (
    if exist "%%~fS\tools\online_review.py" set "SOURCE=%%~fS"
  )
)
if not defined SOURCE goto fail
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" "%SOURCE%\tools\online_review.py" start %*
) else if defined SMARTEDU_PYTHON (
  "%SMARTEDU_PYTHON%" "%SOURCE%\tools\online_review.py" start %*
) else (
  py -3.12 "%SOURCE%\tools\online_review.py" start %*
)
if errorlevel 1 goto fail
exit /b 0
:fail
echo SmartEdu could not start. Check the deployment instructions and console output.
pause
exit /b 1
