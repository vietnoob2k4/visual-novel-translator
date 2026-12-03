@echo off
cd /d "%~dp0"
py -3 main.py
if errorlevel 1 (
  echo.
  echo Neu chua co Python, cai Python 3.10+ tu https://www.python.org/downloads/
  echo Bat tuy chon Tcl/Tk va Python launcher khi cai dat.
  pause
)
