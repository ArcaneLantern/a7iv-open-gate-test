#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only. Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Sony A7 IV (firmware 6.02): switch movie spatial noise reduction (CamNrs, nrsoff_v1) OFF in coprocessor RAM.
# Standalone or on top of an already-applied open-gate state. Put back with nr_off_putback or a 10-second cold boot (battery out).
# Since kit 2.6 the temporal switch is not set any more: the camera saves it. If an earlier kit or the phone app set it: clear_temporal_nr_setting.
VERSION="2.6"
printf '\033]0;%s\007' "A7 IV noise reduction off (spatial) - kit $VERSION"
echo "==== A7 IV noise reduction off (spatial), kit $VERSION ===="
echo "A7 IV open gate test kit $VERSION (build 6c646ec3c117a5174a824716284af453) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern"
echo "GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk."
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" --nr-off-only "$@"
