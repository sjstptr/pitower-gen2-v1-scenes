#!/bin/bash
# Put the PiTower Gen2's front screen and LEDs back to Elecrow's stock setup.
#
#   sudo ./uninstall.sh            keeps OVERCLOCK's scores and settings (in /var/lib/pitower-screen)
#   sudo ./uninstall.sh --purge    removes those and /etc/default/pitower-screen too
#
# Packages that install.sh added (numpy, pygame, fonts...) are left installed; other software may use them.
set -euo pipefail

STATE=/var/lib/pitower-screen
DROPIN_DIR=/etc/systemd/system/lcd_script.service.d
PURGE=false
[[ ${1:-} == --purge ]] && PURGE=true

say()  { printf '\033[1;36m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33mNote:\033[0m %s\n' "$*"; }
die()  { printf '\033[1;31mError:\033[0m %s\n' "$*" >&2; exit 1; }
[[ $EUID -eq 0 ]] || die "run it with sudo:  sudo $0"

before=$(cat "$STATE/rgb_control-before" 2>/dev/null || echo enabled)
since=$(date '+%Y-%m-%d %H:%M:%S')

say "Handing the front screen back to Elecrow's panel"
rm -f "$DROPIN_DIR/pitower-scenes.conf"
if [[ -f $DROPIN_DIR/styles.conf ]] && grep -q /opt/pitower-screen/screen.py "$DROPIN_DIR/styles.conf"; then
  rm -f "$DROPIN_DIR/styles.conf"               # from hand-made installs before the installer existed
fi
rmdir "$DROPIN_DIR" 2>/dev/null || true
systemctl daemon-reload
systemctl restart lcd_script.service            # stops the scenes, which also frees the LEDs
if [[ $before == enabled ]]; then
  systemctl enable --now rgb_control.service
fi

say "Removing the scenes"
rm -rf /opt/pitower-screen
rm -f /usr/local/bin/screen-style /usr/local/bin/pitower-stats /usr/share/applications/pitower-launcher.desktop
rm -rf /run/pitower-screen
rm -f "$STATE/styles" "$STATE/rgb_control-before" "$STATE/overclock-snap" "$STATE/overclock-snap.png" \
  "$STATE/overclock3d-snap" "$STATE/overclock3d-snap.png" "$STATE/cacheprizes-snap" "$STATE/cacheprizes-snap.png" \
  "$STATE/rootaccess-snap" "$STATE/rootaccess-snap.png" "$STATE/last-game" "$STATE/launcher-back" \
  "$STATE/launcher-snap" "$STATE/launcher-snap.png" "$STATE/defragged-snap" "$STATE/defragged-snap.png" \
  "$STATE/frontsidebust-snap" "$STATE/frontsidebust-snap.png"
if $PURGE; then
  rm -rf /var/lib/pitower-screen
  rm -f /etc/default/pitower-screen
fi

# Make sure Elecrow's scripts stayed up. They print symbols that only a UTF-8 language setting can
# show, and crash and restart over and over under any other.
sleep 4
log=$(journalctl -u lcd_script.service -u rgb_control.service --since "$since" --no-pager 2>/dev/null || true)
if grep -q -E "Scheduled restart job|Failed with result" <<<"$log"; then
  warn "Elecrow's screen or LED script keeps crashing."
  if grep -q "codec can't encode" <<<"$log"; then
    lang=$(systemctl show-environment 2>/dev/null | sed -n 's/^LANG=//p')
    echo "    That's Elecrow's code tripping over this Pi's language setting (${lang:-not set}), which isn't UTF-8."
    echo "    Fix: sudo raspi-config, then Localisation Options, Locale: tick en_US.UTF-8 (or your language's"
    echo "    UTF-8 version), make it the default, and reboot."
  else
    echo "    journalctl -u lcd_script -u rgb_control -n 40 shows why."
  fi
  exit 1
fi

if $PURGE; then
  say "Done. Everything is back to stock."
else
  say "Done. Elecrow's panel and LED animations are back. Scores and settings were kept in $STATE"
  echo "    (sudo ./uninstall.sh --purge removes them too)"
fi
