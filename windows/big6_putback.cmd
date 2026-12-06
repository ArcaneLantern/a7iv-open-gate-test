@echo off
set "VERSION=2.2"
title A7 IV put back Big 6 - kit %VERSION%
rem Sony A7 IV (firmware 6.02): put back the Big 6 step (big6_v1): HOME leaves the movie custom-key lists.
rem Set the key back to another function first.
rem Writes TEMPORARY bytes into the camera's main-processor memory (one step). A cold boot (battery out for 10 seconds) returns it to stock.
cd /d "%~dp0"
echo ==== A7 IV put back Big 6, kit %VERSION%: open_gate_apply.py abb52b828fb0, big6_v1 7d08857346d2 ====
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\open_gate_apply.py" --big6-putback %*
echo.
echo (A7 IV put back Big 6, kit %VERSION%, finished)
pause
