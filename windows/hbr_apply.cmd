@echo off
set "VERSION=2.1"
title A7 IV higher bitrates 200/300 Mbps - kit %VERSION%
rem Sony A7 IV (firmware 6.02): apply higher bitrates (200/300 Mbps for 40 4K Long-GOP profiles, hbr_a7iv_v1; offline-emulated only, NOT yet run on physical A7 IV hardware).
rem Works standalone or with 3840x2560 open gate; refuses cleanly if 5.7K/6.9K/beyond-5.7K is applied. Use a fast SD card (V60/V90) or CFexpress Type A.
rem WRITES TEMPORARY bytes into camera memory only (not firmware, not settings). Put back with hbr_putback.cmd or a 10-second cold boot.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\open_gate_apply.py" --hbr-only %*
echo.
pause
