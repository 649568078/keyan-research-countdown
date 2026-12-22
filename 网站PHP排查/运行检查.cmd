@echo off
chcp 65001 >nul
python -X utf8 "%~dp0check_php.py"
pause
