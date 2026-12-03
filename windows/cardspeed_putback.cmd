@echo off
set "VERSION=2.1"
title A7 IV put back card-speed check - kit %VERSION%
rem Sony A7 IV (firmware 6.02): put the card-speed step (cardspeed_a7iv_v1) back to stock (level 20).
rem Writes TEMPORARY bytes into libmpr.so in RAM. A cold boot (battery out for 10 seconds) also restores stock.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\open_gate_apply.py" --cardspeed-putback %*
echo.
pause
