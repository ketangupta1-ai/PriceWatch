@echo off
rem One price check, for Windows Task Scheduler. Output goes to data\check.log.
cd /d "%~dp0"
if not exist data mkdir data
".venv\Scripts\python.exe" -m price_tracker check >> data\check.log 2>&1
