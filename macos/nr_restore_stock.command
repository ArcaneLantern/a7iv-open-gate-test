#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only. Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Sony A7 IV (firmware 6.02): put EVERY noise reduction switch back to stock: chroma (nrcoff_v1), spatial luma + LIM28 (nrflags_v1) and temporal (nrvoff_v1).
# A switch already at stock is left alone ('nothing to do'). Safe to run on a stock camera.
# Then do the saving sequence it prints (MOVIE live view, one menu change, a still, battery out 10 s) and run this once more: every step must say 'nothing to do'.
VERSION="2.4"
printf '\033]0;%s\007' "A7 IV restore all noise reduction to stock - kit $VERSION"
echo "==== A7 IV restore all noise reduction to stock, kit $VERSION ===="
echo "A7 IV open gate test kit $VERSION (build 6c646ec3c117a5174a824716284af453) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern"
echo "GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk."
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" --nr-restore "$@"
