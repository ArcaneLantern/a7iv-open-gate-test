@echo off
set "VERSION=2.2"
title A7 IV put back noise reduction (temporal + spatial) - kit %VERSION%
rem Sony A7 IV (firmware 6.02): put back temporal 3DNR (nrvoff_v1) and spatial CamNrs (nrsoff_v1) to stock 0x00 bytes via level-17 helpers.
rem Restores the temporal and spatial NR developer override bytes without needing a cold boot.
rem A 10-second cold boot (battery out) also restores stock.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\open_gate_apply.py" --nr-putback %*
echo.
pause
