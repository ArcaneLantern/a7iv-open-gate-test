#!/bin/bash
# Sony A7 IV (firmware 6.02): put back battpct_a7iv_v1 (third-party battery percentage & caution bypass).
# OFFLINE-EMULATED ONLY - NOT YET RUN ON PHYSICAL HARDWARE.
VERSION="2.1"
printf '\033]0;%s\007' "A7 IV put back battery percentage - kit $VERSION"
echo "==== A7 IV put back battery percentage (battpct_a7iv_v1), kit $VERSION ===="
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" --battpct-putback "$@"
