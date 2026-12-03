#!/bin/bash
# Sony A7 IV (firmware 6.02): put the card-speed step (cardspeed_a7iv_v1) back to stock (level 20).
# Writes TEMPORARY bytes into libmpr.so in RAM. A cold boot (battery out for 10 seconds) also restores stock.
VERSION="2.1"
printf '\033]0;%s\007' "A7 IV put back card-speed check - kit $VERSION"
echo "==== A7 IV put back card-speed check (cardspeed_a7iv_v1), kit $VERSION ===="
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" --cardspeed-putback "$@"
