#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only. Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Sony A7 IV (firmware 6.02): switch spatial noise reduction and the high-ISO limiter LIM28 (nrslim28off_v1) OFF in coprocessor RAM.
# LIM28 (S_LIM28_ONOFF 0x1a3918b) is offline-emulated on 6.02 - NOT YET RUN ON PHYSICAL A7 IV HARDWARE.
# Put back with nr_off_all_putback or a 10-second cold boot (battery out).
# Since kit 2.6 the temporal switch is not set any more: the camera saves it. If an earlier kit or the phone app set it: clear_temporal_nr_setting.
VERSION="2.6"
printf '\033]0;%s\007' "A7 IV noise reduction + LIM28 off (full NR off) - kit $VERSION"
echo "==== A7 IV noise reduction + LIM28 off (full NR off), kit $VERSION ===="
echo "A7 IV open gate test kit $VERSION (build 6c646ec3c117a5174a824716284af453) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern"
echo "GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk."
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" --nr-off-only --nr-off --lim28-off "$@"
