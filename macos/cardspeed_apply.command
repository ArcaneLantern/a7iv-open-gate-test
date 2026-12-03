#!/bin/bash
# Sony A7 IV (firmware 6.02): card-speed check off for movie recording (cardspeed_a7iv_v1: 2 NOPs in libmpr.so RateCheck::GetMediaTransferRateInh).
# OFFLINE-EMULATED ONLY - NOT YET RUN ON PHYSICAL A7 IV HARDWARE (port of hardware-proven ZV-E1 #32 / FX30 step).
# Writes TEMPORARY bytes into libmpr.so in RAM (not firmware, not settings). Independent of open-gate states.
# Risk: if a card cannot keep up, recording stops and the clip can be lost. Put back with cardspeed_putback.command or a 10-second cold boot.
VERSION="2.1"
printf '\033]0;%s\007' "A7 IV card-speed check off - kit $VERSION"
echo "==== A7 IV card-speed check off (cardspeed_a7iv_v1), kit $VERSION ===="
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" --cardspeed-only "$@"
