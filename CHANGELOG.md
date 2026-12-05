# Changelog

## 1.0.0 (2026-12-05)

First public release.

- Scenes for the front screen and case LEDs: **christmas**, **matrix**, **aurora**, **swirl**, alongside
  Elecrow's stock panel (**info**).
- **OVERCLOCK**, a vertical shooter for the front screen, with case-LED effects and sound through the
  Pi's speaker or a Bluetooth speaker. Start on a gamepad launches it from any scene.
- Xbox-style and PlayStation-style gamepad layouts, plus button remapping in the game's options.
- `screen-style` command for switching scenes; the choice survives reboots.
- The front-screen link runs at 50 MHz (33.3 MHz stock on a Pi 5) for a steady 30 frames a second;
  configurable in `/etc/default/pitower-screen`.
- `install.sh` and `uninstall.sh`; Elecrow's own files are never changed.
- OVERCLOCK on a PC (`pc/`): a window with sound and a preview of the case LEDs. Tested on Windows 11.
