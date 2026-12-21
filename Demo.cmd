@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
python -B tests\test_split.py --interactive
if errorlevel 1 pause
