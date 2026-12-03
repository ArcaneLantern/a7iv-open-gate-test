@echo off
set "VERSION=2.1"
title A7 IV card-speed check off - kit %VERSION%
rem Sony A7 IV (firmware 6.02): card-speed check off for movie recording (cardspeed_a7iv_v1: 2 NOPs in libmpr.so RateCheck::GetMediaTransferRateInh).
rem OFFLINE-EMULATED ONLY - NOT YET RUN ON PHYSICAL A7 IV HARDWARE (port of hardware-proven ZV-E1 #32 / FX30 step).
rem Writes TEMPORARY bytes into libmpr.so in RAM (not firmware, not settings). Independent of open-gate states.
rem Risk: if a card cannot keep up, recording stops and the clip can be lost. Put back with cardspeed_putback.cmd or a 10-second cold boot.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\open_gate_apply.py" --cardspeed-only %*
echo.
pause
