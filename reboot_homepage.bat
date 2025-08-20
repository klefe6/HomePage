@echo off
REM — go to this folder
cd /d "%~dp0"

REM — activate venv
call .venv13\Scripts\activate.bat

REM — launch main.py
python main.py
