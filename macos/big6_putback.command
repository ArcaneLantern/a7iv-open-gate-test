#!/bin/bash
# Sony A7 IV (firmware 6.02): put back the Big 6 step (big6_v1): HOME leaves the movie custom-key lists.
# Set the key back to another function first.
# Writes TEMPORARY bytes into the camera's main-processor memory (one step). A cold boot (battery out for 10 seconds) returns it to stock.
VERSION="2.2"
printf '\033]0;%s\007' "A7 IV put back Big 6 - kit $VERSION"
echo "==== A7 IV put back Big 6 (big6_v1), kit $VERSION ===="
cd "$(dirname "$0")" || exit 1
exec "$PWD/run.sh" --big6-putback "$@"
