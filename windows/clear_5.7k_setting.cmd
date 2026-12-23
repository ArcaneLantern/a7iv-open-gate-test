@echo off
rem SPDX-License-Identifier: GPL-3.0-only. Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
set "VERSION=2.5"
title A7 IV clear the saved 5.7K setting - kit %VERSION%
rem Sony A7 IV (firmware 6.02): clear the scaler unit-count setting that the 5.7K, 6.9K and beyond-5.7K steps of kits before 2.5 left behind (units0_v1).
rem It writes 0 only if the byte reads 3; at 0 it says 'nothing to do'. Emulated; not yet run on a camera.
rem The camera SAVES this setting: afterwards switch it off with the POWER SWITCH (not by taking the battery out) and wait 10 seconds.
rem The cause was found by jeromykovatana (fx30-open-gate-test issue 31; see NOTICE).
cd /d "%~dp0"
echo ==== A7 IV clear the saved 5.7K setting, kit %VERSION% ====
echo A7 IV open gate test kit %VERSION% (build 6c646ec3c117a5174a824716284af453) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern
echo GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk.
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\open_gate_apply.py" --clear-57k-setting %*
echo.
echo (A7 IV clear the saved 5.7K setting, kit %VERSION%, finished)
pause
