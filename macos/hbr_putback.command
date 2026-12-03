#!/bin/bash
# Sony A7 IV (firmware 6.02): put higher bitrates (hbr_a7iv_v1) back to stock.
VERSION="2.1"
printf '\033]0;%s\007' "A7 IV put back higher bitrates - kit $VERSION"
echo "==== A7 IV put back higher bitrates (hbr_a7iv_v1), kit $VERSION ===="
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" --hbr-putback "$@"
