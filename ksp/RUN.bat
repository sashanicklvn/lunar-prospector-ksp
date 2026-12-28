@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
py -u experiment.py
pause
