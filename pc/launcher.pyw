#!/usr/bin/env python3
"""PiTower Launcher on a PC: every game and scene as a card. Click one to put it on the PiTower's front
screen (over SSH), or THIS PC under a game to play it here in a window.

The PC needs to reach the Pi with an SSH key (`ssh HOST screen-style` should work without a password).
Click the PI line at the top right to give it the Pi's host name; it's kept in pc/save/launcher.json.
Needs Python 3 with pygame and numpy, like the games. See pitower-screen/pitower_launcher.py for the keys.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "pitower-screen"))

from pitower_launcher import main  # noqa: E402

if __name__ == "__main__":
    main()
