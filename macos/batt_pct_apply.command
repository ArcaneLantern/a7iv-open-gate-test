#!/bin/bash
# Sony A7 IV (firmware 6.02): third-party battery percentage + skip #0x462 caution popup (battpct_a7iv_v1).
# OFFLINE-EMULATED ONLY - NOT YET RUN ON PHYSICAL HARDWARE.
# Writes TEMPORARY bytes into appFw.so in camera RAM (16 sites).
# Put back with batt_pct_putback.command or a 10-second cold boot (battery out).
VERSION="2.1"
printf '\033]0;%s\007' "A7 IV third-party battery percentage - kit $VERSION"
echo "==== A7 IV third-party battery percentage (battpct_a7iv_v1), kit $VERSION ===="
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" --battpct-only "$@"
