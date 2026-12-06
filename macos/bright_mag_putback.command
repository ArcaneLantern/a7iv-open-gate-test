#!/bin/bash
# Sony A7 IV (firmware 6.02): put back brightmag_a7iv_v1 (Focus Magnifier during Bright Monitoring).
# OFFLINE-EMULATED ONLY - NOT YET RUN ON PHYSICAL HARDWARE.
VERSION="2.1"
printf '\033]0;%s\007' "A7 IV put back brightmag - kit $VERSION"
echo "==== A7 IV put back brightmag (brightmag_a7iv_v1), kit $VERSION ===="
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" --brightmag-putback "$@"
