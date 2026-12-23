#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only. Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Sony A7 IV (firmware 6.02): clear the temporal noise reduction switch that 'noise reduction off' of kits before 2.6 (and the phone app) left behind.
# It writes 0 only if the byte reads 1; at 0 it says 'nothing to do' (nrvoff_v1, put back). Emulated; not yet run on a camera.
# The camera SAVES the temporal switch: taking the battery out does not undo it. Afterwards follow the saving steps it prints.
VERSION="2.6"
printf '\033]0;%s\007' "A7 IV clear the saved temporal NR setting - kit $VERSION"
echo "==== A7 IV clear the saved temporal NR setting, kit $VERSION ===="
echo "A7 IV open gate test kit $VERSION (build 6c646ec3c117a5174a824716284af453) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern"
echo "GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk."
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" --clear-temporal-nr-setting "$@"
