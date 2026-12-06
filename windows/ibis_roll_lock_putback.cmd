@echo off
set "VERSION=2.2"
title A7 IV put back IBIS Roll Lock - kit %VERSION%
rem Sony A7 IV (firmware 6.02): put back ibisroll_a7iv_v1.
rem OFFLINE-EMULATED ONLY - NOT YET RUN ON PHYSICAL HARDWARE.
cd /d "%~dp0"
echo ==== A7 IV put back IBIS Roll Lock, kit %VERSION%: ibisroll_a7iv_v1 d6e59310e887 ====
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\open_gate_apply.py" --ibis-roll-lock-putback %*
echo.
echo (A7 IV put back IBIS Roll Lock, kit %VERSION%, finished)
pause
