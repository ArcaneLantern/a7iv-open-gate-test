#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only. Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Sony A7 IV (firmware 6.02): switch movie temporal 3DNR (nrvoff_v1) and spatial CamNrs luma (nrsoff_v1) OFF.
# Standalone or on top of an already-applied open-gate state (pass --nrv-off, --nrs-off, --lim28-off or --nrc-off to pick individual stages).
# The camera SAVES the temporal and chroma switches in its settings store: a cold boot does NOT undo them. Back to stock: nr_restore_stock (then the saving sequence it prints).
VERSION="2.4"
printf '\033]0;%s\007' "A7 IV noise reduction off (temporal + spatial) - kit $VERSION"
echo "==== A7 IV noise reduction off (temporal + spatial), kit $VERSION ===="
echo "A7 IV open gate test kit $VERSION (build 6c646ec3c117a5174a824716284af453) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern"
echo "GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk."
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" --nr-off-only "$@"
