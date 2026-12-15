@echo off
rem Start DeskPilot without a console window staying in the way.
cd /d "%~dp0"
start "" pythonw -m deskpilot %*
