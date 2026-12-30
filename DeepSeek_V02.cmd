@echo off
cd /d "%~dp0"
python -X utf8 v02.py --live
if not errorlevel 1 python -X utf8 compare.py
pause
