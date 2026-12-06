#!/bin/bash
# Sony A7 IV (firmware 6.02): 4-Axis Anamorphic IBIS Roll Lock (ibisroll_a7iv_v1).
# OFFLINE-EMULATED ONLY - NOT YET RUN ON PHYSICAL HARDWARE.
# Writes TEMPORARY bytes into coprocessor RAM via DMA (5 words in cpapp-b.bin).
# Put back with ibis_roll_lock_putback.command or a 10-second cold boot (battery out).
VERSION="2.1"
printf '\033]0;%s\007' "A7 IV 4-Axis Anamorphic IBIS Roll Lock - kit $VERSION"
echo "==== A7 IV 4-Axis IBIS Roll Lock (ibisroll_a7iv_v1), kit $VERSION ===="
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" --ibis-roll-lock-only "$@"
