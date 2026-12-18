# Intuos4 for Blender

Blender add-on for the Wacom Intuos4 M (PTK-640) on Linux X11. The eight OLED labels and ExpressKey actions follow the active Blender mode. The center button cycles through four configurable Touch Ring slots using the tablet's hardware LEDs.

Tested with Blender 5.3, Linux Mint 22.3 and Cinnamon X11. Version 0.3.1 targets the Xorg Wacom driver.

| Mode | LED 1 | LED 2 | LED 3 | LED 4 |
|---|---|---|---|---|
| Object and Edit Mesh | Zoom | Orbit | Vertical Orbit | Timeline |
| Sculpt and Texture Paint | Zoom | Brush Size | Orbit | Timeline |

## Setup

1. Run `bash scripts/diagnose.sh` to inspect devices and permissions. You need the Xorg Wacom driver, xsetwacom, xinput, xprop and xmodmap. The current user needs access to the tablet's wacom_led sysfs controls. Run Blender as your normal user.
2. Follow the [OLED helper setup guide](tools/intuos4-oled/README.md) once. Copy [intuos4oled.py](tools/intuos4-oled/intuos4oled.py) to `~/tools/intuos4-oled/intuos4oled.py`. Blender calls it automatically. Run it manually only for testing with Blender and the manager closed.
3. In Blender, open Preferences → Add-ons → Install from Disk and select [wacom_blender_context.py](blender_addon/wacom_blender_context.py). Enable **Wacom Intuos4 Context Keys**.
4. Choose **Edit profile** to customize labels, actions and ring slots. Examples include `key g`, `key +ctrl z -ctrl` and `button 4`. Save Preferences to keep changes.

The [measured mapping](profiles/button-map.json) lists buttons from top to bottom. If present, `~/.config/wacom-manager/blender-calibration.json` can override button numbers. With Blender closed, the optional GTK3 calibration tool (`python3 scripts/calibrate.py`) temporarily remaps the pad for up to 120 seconds and requires a saved Blender profile in the standalone manager.

## Behavior and limitations

- The add-on saves nine button and six wheel actions and restores them and the selected LED on focus loss or disable. OLED images are write-only. Restored labels come from the selected manager profile or built-in defaults. A crash can prevent restoration.
- The add-on leaves monitor mapping alone. The optional standalone GTK manager can change monitor mapping. Close it before using the add-on.
- For Cyrillic layouts, the tested setup had US first and Russian active. If IBus interferes with shortcuts, try `env XMODIFIERS=@im=none blender` for that process.
- Brush Size suppresses extra scroll channels. An intermittent zoom was seen in Texture Paint during testing. The source remains unconfirmed.

## Tests

Run `python3 -m unittest discover -s tests` for offline tests. The hardware test below temporarily changes pad settings. Close other Blender instances and the manager first. Leave the test window focused until the focus check appears. Look for `PASS restored`.

```sh
env XMODIFIERS=@im=none blender --factory-startup --python-exit-code 1 --python tests/blender_smoke.py
```

[MIT License](LICENSE) for the add-on. The bundled OLED helper by San Vu Ngoc is distributed separately under [GPLv3](tools/intuos4-oled/LICENSE-GPL-3.0.txt).
