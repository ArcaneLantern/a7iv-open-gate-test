@echo off
rem SPDX-License-Identifier: GPL-3.0-only. Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
set "VERSION=2.3"
title A7 IV noise reduction off (temporal + spatial) - kit %VERSION%
rem Sony A7 IV (firmware 6.02): switch movie temporal 3DNR (nrvoff_v1) and spatial CamNrs (nrsoff_v1) OFF in coprocessor RAM.
rem Standalone or on top of an already-applied open-gate state (pass --nrv-off, --nrs-off or --lim28-off to pick individual stages).
rem Put back with nr_off_putback.cmd or a 10-second cold boot (battery out).
cd /d "%~dp0"
echo ==== A7 IV noise reduction off (temporal + spatial), kit %VERSION% ====
echo A7 IV open gate test kit %VERSION% (build 6c646ec3c117a5174a824716284af453) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern
echo GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk.
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\open_gate_apply.py" --nr-off-only %*
echo.
echo (A7 IV noise reduction off (temporal + spatial), kit %VERSION%, finished)
pause
