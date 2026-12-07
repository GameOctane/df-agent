#!/bin/sh
# Start the fake monitor, then the game.
set -eu
Xvfb :99 -screen 0 1600x1200x24 -nolisten tcp >/tmp/xvfb.log 2>&1 &
export DISPLAY=:99
sleep 2
cd /opt/df
exec ./dfhack >df-console.log 2>&1
