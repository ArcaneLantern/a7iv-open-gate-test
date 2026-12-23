@echo off
rem SPDX-License-Identifier: GPL-3.0-only. Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
set "VERSION=2.6"
title A7 IV put back noise reduction + LIM28 - kit %VERSION%
rem Sony A7 IV (firmware 6.02): put back spatial noise reduction and LIM28 (nrslim28off_v1), then the temporal switch that kits before 2.6 set (nrvoff_v1).
rem The camera SAVES the temporal switch: taking the battery out does not undo it. Afterwards follow the saving steps it prints.
cd /d "%~dp0"
echo ==== A7 IV put back noise reduction + LIM28, kit %VERSION% ====
echo A7 IV open gate test kit %VERSION% (build 6c646ec3c117a5174a824716284af453) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern
echo GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk.
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\open_gate_apply.py" --nr-putback --nr-off --lim28-off %*
echo.
echo (A7 IV put back noise reduction + LIM28, kit %VERSION%, finished)
pause
