#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only. Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Sony A7 IV (firmware 6.02): put the chroma enable table (nrcoff_v1) back to stock via its level-17 helper.
# Then do the saving sequence it prints, so the camera stores the stock table again.
# nr_restore_stock puts back every noise reduction switch at once.
VERSION="2.4"
printf '\033]0;%s\007' "A7 IV put back chroma noise reduction - kit $VERSION"
echo "==== A7 IV put back chroma noise reduction, kit $VERSION ===="
echo "A7 IV open gate test kit $VERSION (build 6c646ec3c117a5174a824716284af453) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern"
echo "GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk."
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" --nr-putback --nrc-off "$@"
