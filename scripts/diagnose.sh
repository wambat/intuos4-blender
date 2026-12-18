#!/usr/bin/env bash
# Read-only diagnostics; no sudo.
printf '\n--- Session ---\n'; printf '%s\n' "${XDG_SESSION_TYPE:-unknown}"; id
printf '\n--- Devices ---\n'; xsetwacom --list devices; xinput list
printf '\n--- Monitors ---\n'; xrandr --listmonitors
printf '\n--- Pad mappings ---\n'
pad='Wacom Intuos4 6x9 Pad pad'
for n in 1 2 3 8 9 10 11 12 13; do xsetwacom -s get "$pad" Button "$n"; done
for k in AbsWheelUp AbsWheelDown; do xsetwacom -s get "$pad" "$k"; done
printf '\n--- OLED permissions ---\n'; ls -l /sys/bus/hid/devices/*056A:00B9*/wacom_led/
printf '\n--- Blender ---\n'; command -v blender && blender --version
