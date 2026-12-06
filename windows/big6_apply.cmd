@echo off
set "VERSION=2.2"
title A7 IV Big 6 Home Screen - kit %VERSION%
rem Sony A7 IV (firmware 6.02): Sony's HOME function on the movie custom keys, so a key opens the Big 6 Home Screen (big6_v1).
rem Then MENU > Setup > Custom Key (movie), a key other than C3 > HOME. NOT RUN ON A CAMERA YET.
rem Writes TEMPORARY bytes into the camera's main-processor memory (one step). A cold boot (battery out for 10 seconds) returns it to stock.
cd /d "%~dp0"
echo ==== A7 IV Big 6 Home Screen, kit %VERSION%: open_gate_apply.py abb52b828fb0, big6_v1 9a9fb4da235b ====
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\open_gate_apply.py" --big6-only %*
echo.
echo (A7 IV Big 6 Home Screen, kit %VERSION%, finished)
pause
