#!/bin/sh
# Start the fake monitor, then the game.
set -eu
Xvfb :99 -screen 0 1600x1200x24 -nolisten tcp >/tmp/xvfb.log 2>&1 &
export DISPLAY=:99
sleep 2
cd /opt/df
# A fort mounted at /fort replaces the built-in test fort.
if [ -d /fort ]; then
  save="$XDG_DATA_HOME/Bay 12 Games/Dwarf Fortress/save/region1"
  rm -rf "$save"
  cp -r /fort "$save"
fi
# Without this the window is smaller than the game's picture, which gets cut off.
(
  until w=$(xdotool search --name "Dwarf Fortress" 2>/dev/null | head -1) && [ -n "$w" ]; do sleep 1; done
  sleep 3
  xdotool windowmove "$w" 0 0 windowsize "$w" 1600 1200
) &
exec ./dfhack >df-console.log 2>&1
