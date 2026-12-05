#!/bin/bash
# Sony A7 IV (firmware 6.02): put back ibisroll_a7iv_v1 (4-Axis Anamorphic IBIS Roll Lock).
# OFFLINE-EMULATED ONLY - NOT YET RUN ON PHYSICAL HARDWARE.
VERSION="2.1"
printf '\033]0;%s\007' "A7 IV put back IBIS Roll Lock - kit $VERSION"
echo "==== A7 IV put back IBIS Roll Lock (ibisroll_a7iv_v1), kit $VERSION ===="
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" --ibis-roll-lock-putback "$@"
