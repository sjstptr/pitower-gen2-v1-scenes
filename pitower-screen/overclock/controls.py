"""Keyboard and gamepad, merged into one snapshot per tick.

Default pad layout (Xbox-style names; most USB pads follow it):
  stick / d-pad  move          A  fire           B  bomb
  Y or X         overclock     LB / RB / RT  focus (slow, tight fire)
  Start          pause         Back / Select  back
PlayStation pads are recognised by name and get the same jobs on the matching buttons
(cross fire, circle bomb, triangle/square overclock, L1 R1 L2 R2 focus, Start pause, Select back).
Other pads that number their buttons differently can be set up in OPTIONS > CONTROLLER.
"""
import sys

import pygame

ACTIONS = ("fire", "bomb", "oc", "focus", "start", "back")
DEFAULT_PAD = {"fire": [0], "bomb": [1], "oc": [3, 2], "focus": [4, 5], "start": [7, 9], "back": [6, 8]}

# PlayStation pads under Linux's own drivers (hid-sony, hid-playstation): buttons in kernel code order.
# The DS3 reports its d-pad as four buttons after the rest; DS4 and DualSense use a hat.
LINUX_SONY = {"fire": [0], "bomb": [1], "oc": [2, 3], "focus": [4, 5, 6, 7], "start": [9], "back": [8]}
LINUX_SONY_DPAD = {13: "up", 14: "down", 15: "left", 16: "right"}
# Pads run by SDL's own HIDAPI drivers ("PS4 Controller" and friends): SDL's standard button order.
SDL_ORDER = {"fire": [0], "bomb": [1], "oc": [2, 3], "focus": [9, 10], "start": [6], "back": [4]}
SDL_ORDER_DPAD = {11: "up", 12: "down", 13: "left", 14: "right"}


def layout_for(name, buttons, hats, platform=sys.platform):
    """(button map, d-pad buttons) that suit a pad, judged by its name."""
    n = (name or "").lower()
    if n.split(" ")[0] in ("ps3", "ps4", "ps5") and "controller" in n:
        return SDL_ORDER, (SDL_ORDER_DPAD if not hats and buttons >= 15 else {})
    if platform.startswith("linux") and ("playstation" in n or "wireless controller" in n or "dualsense" in n):
        return LINUX_SONY, (LINUX_SONY_DPAD if not hats and buttons >= 17 else {})
    return DEFAULT_PAD, {}

K = pygame
KEYMAP = {
    "left": (K.K_LEFT, K.K_a), "right": (K.K_RIGHT, K.K_d), "up": (K.K_UP, K.K_w), "down": (K.K_DOWN, K.K_s),
    "fire": (K.K_z, K.K_j, K.K_SPACE), "bomb": (K.K_x, K.K_k), "oc": (K.K_c, K.K_l),
    "focus": (K.K_LSHIFT, K.K_RSHIFT), "start": (K.K_RETURN, K.K_p), "back": (K.K_ESCAPE, K.K_BACKSPACE),
}


class Snapshot:
    __slots__ = ("mx", "my", "fire", "focus", "bomb", "oc", "start", "back", "confirm",
                 "up", "down", "left", "right", "held", "any")

    def __init__(self):
        self.mx = self.my = 0.0
        self.fire = self.focus = False
        self.bomb = self.oc = self.start = self.back = self.confirm = False
        self.up = self.down = self.left = self.right = False
        self.held = set()
        self.any = False


class Controls:
    REPEAT_DELAY, REPEAT_EVERY = 16, 5

    def __init__(self, pad_map=None, keyboard=True):
        pygame.joystick.init()
        self.keyboard = keyboard
        self.custom = {k: list(v) for k, v in pad_map.items()} if pad_map else None
        self.pad_map = self.custom or {k: list(v) for k, v in DEFAULT_PAD.items()}
        self.joys = {}
        self.layouts = {}             # instance id -> (button map, d-pad buttons)
        self.prev = set()
        self.hold_ticks = {}
        self.raw_buttons = []         # button presses this tick, for controller set-up
        self.override = None          # a bot can drive the game through this
        for i in range(pygame.joystick.get_count()):
            self._open(i)

    def _open(self, index):
        try:
            j = pygame.joystick.Joystick(index)
            j.init()
            if "motion sensors" in (j.get_name() or "").lower():
                return                # a PlayStation pad's tilt sensors: tilting would steer the ship
            iid = j.get_instance_id()
            self.joys[iid] = j
            self.layouts[iid] = layout_for(j.get_name(), j.get_numbuttons(), j.get_numhats())
        except pygame.error:
            pass

    def base_map(self):
        """The layout picked for the first pad, before any set-up: what a remap starts from."""
        for iid in self.joys:
            return self.layouts.get(iid, (DEFAULT_PAD, {}))[0]
        return DEFAULT_PAD

    @property
    def pad_name(self):
        for j in self.joys.values():
            return j.get_name()
        return None

    def handle(self, ev):
        if ev.type == pygame.JOYDEVICEADDED:
            self._open(ev.device_index)
        elif ev.type == pygame.JOYDEVICEREMOVED:
            self.joys.pop(ev.instance_id, None)
            self.layouts.pop(ev.instance_id, None)
        elif ev.type == pygame.JOYBUTTONDOWN:
            self.raw_buttons.append(ev.button)

    def _held(self):
        held = set()
        mx = my = 0.0
        if self.keyboard:
            try:
                keys = pygame.key.get_pressed()
                for act, codes in KEYMAP.items():
                    if any(keys[c] for c in codes):
                        held.add(act)
            except pygame.error:
                pass
        for iid, j in self.joys.items():
            try:
                nb = j.get_numbuttons()
                layout, dpad = self.layouts.get(iid, (DEFAULT_PAD, {}))
                for act, buttons in (self.custom or layout).items():
                    if any(b < nb and j.get_button(b) for b in buttons):
                        held.add(act)
                for b, d in dpad.items():
                    if b < nb and j.get_button(b):
                        held.add(d)
                if j.get_numhats():
                    hx, hy = j.get_hat(0)
                    if hx < 0: held.add("left")
                    if hx > 0: held.add("right")
                    if hy > 0: held.add("up")
                    if hy < 0: held.add("down")
                if j.get_numaxes() >= 2:
                    ax, ay = j.get_axis(0), j.get_axis(1)
                    if abs(ax) > 0.22 or abs(ay) > 0.22:
                        mx, my = ax, ay
                    if ax < -0.5: held.add("left")
                    if ax > 0.5: held.add("right")
                    if ay < -0.5: held.add("up")
                    if ay > 0.5: held.add("down")
                if j.get_numaxes() >= 6 and j.get_axis(5) > 0.3:     # right trigger on XInput and Linux xpad
                    held.add("focus")
            except pygame.error:
                pass
        dx = ("right" in held) - ("left" in held)
        dy = ("down" in held) - ("up" in held)
        if dx or dy:
            mx, my = float(dx), float(dy)
            if dx and dy:
                mx, my = mx * 0.7071, my * 0.7071
        return held, max(-1.0, min(1.0, mx)), max(-1.0, min(1.0, my))

    def poll(self):
        s = Snapshot()
        if self.override is not None:
            held, s.mx, s.my = self.override()
        else:
            held, s.mx, s.my = self._held()
        new = held - self.prev
        s.held = held
        s.any = bool(new)
        s.fire = "fire" in held
        s.focus = "focus" in held
        s.bomb = "bomb" in new
        s.oc = "oc" in new
        s.start = "start" in new
        s.back = "back" in new
        s.confirm = bool(new & {"fire", "start"})
        for d in ("up", "down", "left", "right"):
            if d in held:
                n = self.hold_ticks.get(d, 0) + 1
                self.hold_ticks[d] = n
                rep = n == 1 or (n > self.REPEAT_DELAY and (n - self.REPEAT_DELAY) % self.REPEAT_EVERY == 0)
                setattr(s, d, rep)
            else:
                self.hold_ticks[d] = 0
        self.prev = held
        return s

    def take_raw(self):
        b, self.raw_buttons = self.raw_buttons, []
        return b
