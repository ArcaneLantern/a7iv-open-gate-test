@echo off
rem SPDX-License-Identifier: GPL-3.0-only. Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
set "VERSION=2.6"
title A7 IV noise reduction + LIM28 off (full NR off) - kit %VERSION%
rem Sony A7 IV (firmware 6.02): switch spatial noise reduction and the high-ISO limiter LIM28 (nrslim28off_v1) OFF in coprocessor RAM.
rem LIM28 (S_LIM28_ONOFF 0x1a3918b) is offline-emulated on 6.02 - NOT YET RUN ON PHYSICAL A7 IV HARDWARE.
rem Put back with nr_off_all_putback or a 10-second cold boot (battery out).
rem Since kit 2.6 the temporal switch is not set any more: the camera saves it. If an earlier kit or the phone app set it: clear_temporal_nr_setting.
cd /d "%~dp0"
echo ==== A7 IV noise reduction + LIM28 off (full NR off), kit %VERSION% ====
echo A7 IV open gate test kit %VERSION% (build 6c646ec3c117a5174a824716284af453) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern
echo GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk.
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\open_gate_apply.py" --nr-off-only --nr-off --lim28-off %*
echo.
echo (A7 IV noise reduction + LIM28 off (full NR off), kit %VERSION%, finished)
pause
