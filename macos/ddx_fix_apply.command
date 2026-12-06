#!/bin/bash
# Sony A7 IV (firmware 6.02): open-gate dead/hot-pixel fix (ddxbase_a7iv_v1, Issue #18).
# OFFLINE-EMULATED ONLY - NOT YET RUN ON PHYSICAL A7 IV HARDWARE (same mechanism hardware-proven on ZV-E1 2.02).
# Writes TEMPORARY bytes into coprocessor RAM (2 atomic steps: cave at 0xb10f40, then single commit word at 0x7d9ea4).
# Put back with ddx_fix_putback.command or a 10-second cold boot (battery out).
VERSION="2.3"
printf '\033]0;%s\007' "A7 IV open-gate dead/hot-pixel fix - kit $VERSION"
echo "==== A7 IV open-gate dead/hot-pixel fix (ddxbase_a7iv_v1), kit $VERSION ===="
echo "A7 IV open gate test kit $VERSION (build 6c646ec3c117a5174a824716284af453) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern"
echo "GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk."
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" --ddx-fix-only "$@"
