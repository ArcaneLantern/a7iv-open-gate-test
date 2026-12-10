@echo off
set "VERSION=2.1"
title A7 IV Bright Monitoring Focus Magnifier - kit %VERSION%
rem Sony A7 IV (firmware 6.02): unlock Focus Magnifier during Bright Monitoring (brightmag_a7iv_v1).
rem OFFLINE-EMULATED ONLY - NOT YET RUN ON PHYSICAL HARDWARE.
rem Writes TEMPORARY bytes into appFw.so in camera RAM (0x37bb3e0).
rem Put back with bright_mag_putback.cmd or a 10-second cold boot (battery out).
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\open_gate_apply.py" --brightmag-only %*
echo.
pause
