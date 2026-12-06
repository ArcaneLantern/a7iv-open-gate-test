@echo off
rem SPDX-License-Identifier: GPL-3.0-only. Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
set "VERSION=2.3"
title A7 IV put back noise reduction (temporal + spatial) - kit %VERSION%
rem Sony A7 IV (firmware 6.02): put back temporal 3DNR (nrvoff_v1) and spatial CamNrs (nrsoff_v1) to stock 0x00 bytes via level-17 helpers.
rem Restores the temporal and spatial NR developer override bytes without needing a cold boot.
rem A 10-second cold boot (battery out) also restores stock.
cd /d "%~dp0"
echo ==== A7 IV put back noise reduction (temporal + spatial), kit %VERSION% ====
echo A7 IV open gate test kit %VERSION% (build 6c646ec3c117a5174a824716284af453) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern
echo GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk.
if not exist ".venv\Scripts\python.exe" (
  echo Python environment missing: run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -I -B "tools\camera_tests\CT6_memory_read_check\open_gate_apply.py" --nr-putback %*
echo.
echo (A7 IV put back noise reduction (temporal + spatial), kit %VERSION%, finished)
pause
