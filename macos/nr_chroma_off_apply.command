#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only. Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Sony A7 IV (firmware 6.02): switch the spatial CHROMA noise reduction OFF (nrcoff_v1): chroma enable table 0x12b4160 rows 0-9 -> 0, register 0x7060 = 0.
# The spatial switch (nr_off_apply) leaves chroma on; this is the missing part. Emulated on the camera's own inputs; NOT YET RUN ON AN A7 IV.
# The camera SAVES this table in its settings store: a cold boot does NOT undo it. Back to stock: nr_restore_stock (then the saving sequence it prints).
VERSION="2.4"
printf '\033]0;%s\007' "A7 IV chroma noise reduction off - kit $VERSION"
echo "==== A7 IV chroma noise reduction off, kit $VERSION ===="
echo "A7 IV open gate test kit $VERSION (build 6c646ec3c117a5174a824716284af453) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern"
echo "GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk."
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" --nr-off-only --nrc-off "$@"
