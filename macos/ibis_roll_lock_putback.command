#!/bin/bash
# Sony A7 IV (firmware 6.02): put back ibisroll_a7iv_v1 (4-Axis Anamorphic IBIS Roll Lock).
# OFFLINE-EMULATED ONLY - NOT YET RUN ON PHYSICAL HARDWARE.
VERSION="2.3"
printf '\033]0;%s\007' "A7 IV put back IBIS Roll Lock - kit $VERSION"
echo "==== A7 IV put back IBIS Roll Lock (ibisroll_a7iv_v1), kit $VERSION ===="
echo "A7 IV open gate test kit $VERSION (build 6c646ec3c117a5174a824716284af453) - Copyright (C) 2026 Arcane Lantern, https://github.com/ArcaneLantern"
echo "GPL-3.0-only with additional terms (see NOTICE). No warranty: patching a camera is at your own risk."
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" --ibis-roll-lock-putback "$@"
