@echo off
cd /d "%~dp0"
where py >nul 2>&1
if errorlevel 1 (python -m gpu_sentinel doctor) else (py -3 -m gpu_sentinel doctor)
pause
