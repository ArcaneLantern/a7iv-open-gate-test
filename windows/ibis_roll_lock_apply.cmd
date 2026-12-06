@echo off
set "VERSION=2.2"
title A7 IV 4-Axis Anamorphic IBIS Roll Lock - kit %VERSION%
rem Sony A7 IV (firmware 6.02): 4-Axis Anamorphic IBIS Roll Lock (ibisroll_a7iv_v1).
rem OFFLINE-EMULATED ONLY - NOT YET RUN ON PHYSICAL HARDWARE.
rem Writes TEMPORARY bytes into coprocessor RAM via DMA (5 words in cpapp-b.bin).
rem Put back with ibis_roll_lock_putback.cmd or a 10-second cold boot (battery out).
cd /d "%~dp0"
echo ==== A7 IV 4-Axis IBIS Roll Lock, kit %VERSION%: ibisroll_a7iv_v1 09ad869b7951 ====
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\open_gate_apply.py" --ibis-roll-lock-only %*
echo.
echo (A7 IV 4-Axis IBIS Roll Lock, kit %VERSION%, finished)
pause
