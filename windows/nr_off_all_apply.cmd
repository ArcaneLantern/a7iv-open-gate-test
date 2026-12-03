@echo off
set "VERSION=2.1"
title A7 IV noise reduction + LIM28 off (full NR off) - kit %VERSION%
rem Sony A7 IV (firmware 6.02): switch temporal 3DNR (nrvoff_v1), spatial CamNrs + high-ISO limiter LIM28 (nrslim28off_v1) OFF in coprocessor RAM.
rem LIM28 (S_LIM28_ONOFF 0x1a3918b) is offline-emulated on 6.02 — NOT YET RUN ON PHYSICAL A7 IV HARDWARE.
rem Put back with nr_off_all_putback.cmd or a 10-second cold boot (battery out).
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\open_gate_apply.py" --nr-off-only --nr-off --lim28-off %*
echo.
pause
