#!/bin/bash
# Install (or upgrade) the PiTower Gen2 scenes and OVERCLOCK.
#
#   sudo ./install.sh
#
# What it does:
#   - adds any missing Debian packages the scenes need (numpy, Pillow, psutil, pygame, iw, fonts)
#   - copies the scenes to /opt/pitower-screen, the screen-style and pitower-stats commands to
#     /usr/local/bin, and adds PiTower Launcher to the desktop's menu (Accessories)
#   - adds a systemd override so Elecrow's lcd_script.service runs the scenes instead of the
#     stock panel (which stays available as the "info" scene)
#   - turns off Elecrow's rgb_control.service, because the scenes drive the case LEDs themselves
# Elecrow's own files are not changed. sudo ./uninstall.sh puts everything back.
set -euo pipefail

SRC=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
DEST=/opt/pitower-screen
STATE=/var/lib/pitower-screen
STOCK=/opt/pitower-gen2
DROPIN_DIR=/etc/systemd/system/lcd_script.service.d
DROPIN=$DROPIN_DIR/pitower-scenes.conf
LEGACY_DROPIN=$DROPIN_DIR/styles.conf          # from hand-made installs before the installer existed
SETTINGS=/etc/default/pitower-screen
PACKAGES=(python3-numpy python3-pil python3-psutil python3-pygame iw
          fonts-dejavu-core fonts-quicksand fonts-droid-fallback fonts-urw-base35)

say()  { printf '\033[1;36m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33mNote:\033[0m %s\n' "$*"; }
die()  { printf '\033[1;31mError:\033[0m %s\n' "$*" >&2; exit 1; }

[[ $EUID -eq 0 ]] || die "run it with sudo:  sudo $0"
[[ -d $SRC/pitower-screen && -f $SRC/system/screen-style ]] || die "run it from the folder it came in"

# The desktop user owns the scene setting (so screen-style works without sudo), and OVERCLOCK plays its
# sound through that user's desktop sound server.
OWNER=${SUDO_USER:-}
if [[ -z $OWNER || $OWNER == root ]]; then
  OWNER=$(getent passwd 1000 | cut -d: -f1 || true)
fi
[[ -n $OWNER ]] && id "$OWNER" >/dev/null 2>&1 \
  || die "couldn't tell which user the desktop belongs to; run this with sudo from that user's account"

say "Checking for Elecrow's PiTower Gen2 software"
[[ -f $STOCK/lcd_display.py && -f $STOCK/rgb_control.py ]] \
  || die "$STOCK is missing. These scenes run on top of Elecrow's PiTower Gen2 software (their Raspberry Pi OS image)."
systemctl cat lcd_script.service >/dev/null 2>&1 \
  || die "lcd_script.service (Elecrow's front-screen service) isn't installed."
python3 -c 'import importlib.util as u, sys; sys.path.insert(0, "/opt/pitower-gen2"); sys.exit(not u.find_spec("LCD_2inch8"))' \
  || die "Elecrow's screen driver (LCD_2inch8) isn't installed."

missing=()
for p in "${PACKAGES[@]}"; do
  dpkg-query -W -f='${Status}' "$p" 2>/dev/null | grep -q "ok installed" || missing+=("$p")
done
if (( ${#missing[@]} )); then
  say "Installing ${missing[*]}"
  apt-get update -qq || warn "apt-get update failed; trying the install anyway"
  DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "${missing[@]}"
fi

say "Copying the scenes to $DEST"
install -d -m 755 "$DEST"
# the games' folders are cleared first, so upgrades leave nothing stale
rm -rf /opt/pitower-screen/overclock /opt/pitower-screen/overclock3d /opt/pitower-screen/cacheprizes \
  /opt/pitower-screen/rootaccess /opt/pitower-screen/defragged /opt/pitower-screen/frontsidebust \
  /opt/pitower-screen/__pycache__
cp -r "$SRC/pitower-screen/." "$DEST/"
find "$DEST" -name __pycache__ -type d -prune -exec rm -rf {} +
chown -R root:root "$DEST"
find "$DEST" -type d -exec chmod 755 {} +
find "$DEST" -type f -exec chmod 644 {} +
chmod 755 "$DEST/screen.py"
install -m 755 "$SRC/system/screen-style" /usr/local/bin/screen-style
install -m 755 "$SRC/system/pitower-stats" /usr/local/bin/pitower-stats      # for PiTower Monitor
install -m 644 "$SRC/system/pitower-launcher.desktop" /usr/share/applications/pitower-launcher.desktop

install -d -m 755 "$STATE"
chown "$OWNER:$OWNER" "$STATE"
if [[ ! -f $STATE/style ]]; then
  echo info > "$STATE/style"
  chown "$OWNER:$OWNER" "$STATE/style"
fi
[[ -f $SETTINGS ]] || install -m 644 "$SRC/system/pitower-screen.default" "$SETTINGS"

# Remember whether Elecrow's LED service was on, so uninstall.sh can put it back the way it was.
legacy=false
if [[ -f $LEGACY_DROPIN ]] && grep -q /opt/pitower-screen/screen.py "$LEGACY_DROPIN"; then legacy=true; fi
if [[ ! -f $STATE/rgb_control-before ]]; then
  if $legacy; then
    echo enabled                                # an earlier hand-made install had already turned it off
  else
    systemctl is-enabled rgb_control.service 2>/dev/null || true
  fi > "$STATE/rgb_control-before"
fi
$legacy && rm -f "$LEGACY_DROPIN"

say "Switching the front screen over to the scenes"
install -d -m 755 "$DROPIN_DIR"
install -m 644 "$SRC/system/pitower-scenes.conf" "$DROPIN"
systemctl disable --now rgb_control.service >/dev/null 2>&1 || true
systemctl reset-failed rgb_control.service >/dev/null 2>&1 || true
systemctl daemon-reload
rm -f "$STATE/styles"                           # screen.py rewrites it on start: wait for the fresh list
systemctl restart lcd_script.service

for _ in 1 2 3 4 5 6 7 8 9 10; do
  [[ -f $STATE/styles ]] && systemctl is-active --quiet lcd_script.service && break
  sleep 1
done
if ! systemctl is-active --quiet lcd_script.service; then
  journalctl -u lcd_script.service -n 20 --no-pager >&2 || true
  die "the screen service didn't start; the log above should say why. sudo ./uninstall.sh restores the stock setup."
fi

say "Installed. The front screen is showing: $(tr -d '[:space:]' < "$STATE/style")"
echo "    Scenes: $(tr '\n' ' ' < "$STATE/styles" 2>/dev/null)"
echo "    Switch:  screen-style next    (or: screen-style matrix, screen-style list)"
grep -qx launcher "$STATE/styles" 2>/dev/null \
  && echo "    Pick from a menu: Select on a gamepad, or PiTower Launcher in the desktop menu (Accessories)"
grep -qx overclock "$STATE/styles" 2>/dev/null \
  && echo "    Play: Start on a gamepad plugged into the Pi opens the last game played, from any scene"
echo "    Settings: $SETTINGS    Remove: sudo ./uninstall.sh"
