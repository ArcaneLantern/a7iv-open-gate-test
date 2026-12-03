@echo off
set "VERSION=2.1"
title A7 IV noise reduction off (temporal + spatial) - kit %VERSION%
rem Sony A7 IV (firmware 6.02): switch movie temporal 3DNR (nrvoff_v1) and spatial CamNrs (nrsoff_v1) OFF in coprocessor RAM.
rem Standalone or on top of an already-applied open-gate state (pass --nrv-off, --nrs-off or --lim28-off to pick individual stages).
rem Put back with nr_off_putback.cmd or a 10-second cold boot (battery out).
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\open_gate_apply.py" --nr-off-only %*
echo.
pause
