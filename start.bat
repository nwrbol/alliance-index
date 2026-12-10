@echo off
chcp 65001 >nul
cd /d "%~dp0"
rem Двойной клик: запускает сайт (python run.py). Аргументы передаются дальше, например: start.bat --mode live
python run.py %*
if errorlevel 1 pause
