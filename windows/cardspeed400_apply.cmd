@echo off
set "VERSION=2.1"
title A7 IV cardspeed400 - kit %VERSION%
rem Sony A7 IV (firmware 6.02): tiered <= 400 Mbps V30/V60 card-speed cap (cardspeed400_a7iv_v1).
rem OFFLINE-EMULATED ONLY - NOT YET RUN ON PHYSICAL HARDWARE.
rem Writes TEMPORARY bytes into libmpr.so in camera RAM (2 code sites + 8 data table bytes).
rem Put back with cardspeed400_putback.cmd or a 10-second cold boot (battery out).
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\open_gate_apply.py" --cardspeed400-only %*
echo.
pause
