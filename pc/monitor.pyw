#!/usr/bin/env python3
"""PiTower Monitor on a PC: the PiTower's vital signs in a small window that sits on the desktop, with a
tray icon and Windows notifications when something's wrong. Right-click it for the menu.

The PC needs to reach the Pi with an SSH key, like PiTower Launcher (it uses the launcher's Pi address, in
pc/save/launcher.json), and the Pi needs pitower-stats from install.sh 1.8 or later.
Needs Python 3 with pygame and numpy, like the games. See pitower-screen/pitower_monitor.py for more.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "pitower-screen"))

from pitower_monitor import main  # noqa: E402

if __name__ == "__main__":
    main()
