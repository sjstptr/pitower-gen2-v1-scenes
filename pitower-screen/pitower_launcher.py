#!/usr/bin/env python3
"""PiTower Launcher: pick what the PiTower's front screen shows, from a window on the Pi's own desktop or on
another computer.

On the Pi it switches the screen directly, the way screen-style does. Anywhere else it runs screen-style on
the Pi over SSH, so that computer needs an SSH key the Pi accepts (`ssh HOST screen-style` should work
without asking for a password); click the PI line at the top right to give it the Pi's host name. Run from
a copy of this project on a PC, each game's card also gets a THIS PC button, which plays the game here in a
window (pc/play_*.pyw).

Mouse: click a card to put it on the case. Keys: arrows choose, Enter shows it on the case, P plays it on
this PC, N and B step to the next and previous scene, L opens the launcher on the case screen (for picking
with a gamepad), F5 refreshes, Esc quits.

    python3 pitower_launcher.py [--host HOST]
"""
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame  # noqa: E402

import catalog  # noqa: E402
from overclock import font  # noqa: E402

LOCAL = shutil.which("screen-style") is not None and os.path.isdir("/var/lib/pitower-screen")
PC_DIR = os.path.join(os.path.dirname(HERE), "pc")
HAS_PC = not LOCAL and os.path.isdir(PC_DIR)
SAVE = (os.path.join(PC_DIR, "save", "launcher.json") if os.path.isdir(PC_DIR)
        else os.path.join(os.path.expanduser("~"), ".config", "pitower-launcher.json"))
DEFAULT_HOST = "pi@raspberrypi.local"     # Pi OS's usual user and name; click the PI line to change
HOST_OK = re.compile(r"[A-Za-z0-9_.@:%\[\]-]{1,120}")
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)       # Windows: no console flashing up for ssh
POLL = 3.0

TW, TH = 168, 224                      # a card's picture: the case screen at 0.7x
GAP = 20
COLS = max(5, len(catalog.GAMES), len(catalog.SCENES))      # one row holds every game, one every scene
LW, LH = 64 + COLS * TW + (COLS - 1) * GAP, 744           # the layout's own size; the window scales it
X0 = (LW - (COLS * TW + (COLS - 1) * GAP)) // 2
GAMES_Y, SCENES_Y = 114, 432
TEXT, DIM, FAINT, RED, GOLD = (232, 236, 246), (128, 136, 160), (58, 64, 84), (255, 96, 96), (255, 214, 120)


def load_host(argv):
    if "--host" in argv[:-1]:
        return argv[argv.index("--host") + 1]
    try:
        with open(SAVE) as f:
            host = json.load(f).get("host", "")
        return host if HOST_OK.fullmatch(host) and not host.startswith("-") else DEFAULT_HOST
    except (OSError, ValueError, AttributeError):
        return DEFAULT_HOST


def save_host(host):
    try:
        os.makedirs(os.path.dirname(SAVE), exist_ok=True)
        with open(SAVE, "w") as f:
            json.dump({"host": host}, f)
    except OSError:
        pass


class Link:
    """screen-style, here or on the Pi over SSH, run on a thread of its own so the window never waits."""

    def __init__(self, host):
        self.host = host
        self.jobs, self.results = queue.Queue(), queue.Queue()
        self.busy = 0
        threading.Thread(target=self._run, daemon=True, name="screen-style").start()

    def ask(self, *args):
        self.busy += 1
        self.jobs.put((self.host, list(args)))

    def _command(self, host, args):
        if LOCAL:
            return ["screen-style"] + args
        return ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", "-o", "ServerAliveInterval=5",
                "-o", "ServerAliveCountMax=2", host, " ".join(["screen-style"] + args)]

    def _run(self):
        while True:
            host, args = self.jobs.get()
            try:
                p = subprocess.run(self._command(host, args), stdin=subprocess.DEVNULL, capture_output=True,
                                   text=True, timeout=15, creationflags=NO_WINDOW)
                ok, out = p.returncode == 0, p.stdout.strip()
                err = (p.stderr.strip().splitlines() or ["exit status %d" % p.returncode])[-1]
            except (OSError, subprocess.SubprocessError) as e:
                ok, out, err = False, "", str(e) or e.__class__.__name__
            self.results.put((host, args, ok, out, err))


def explain(host, err):
    """An SSH failure, in words."""
    e = err.lower()
    if "permission denied" in e:
        return "%s WANTS A PASSWORD: THIS NEEDS AN SSH KEY (SEE THE README)" % host
    if "could not resolve" in e or "name or service not known" in e or "no such host" in e:
        return "CAN'T FIND A COMPUTER CALLED %s ON THE NETWORK" % host
    if "timed out" in e or "timeout" in e:
        return "%s ISN'T ANSWERING" % host
    if "not found" in e and "screen-style" in e:
        return "%s DOESN'T HAVE THE SCENES INSTALLED" % host
    if "no such file" in e and "ssh" in e:
        return "THERE'S NO SSH ON THIS COMPUTER"
    return "%s: %s" % (host, err[:70])


def wrap(text, width):
    lines, line = [], ""
    for word in text.split():
        if line and len(line) + 1 + len(word) > width:
            lines.append(line)
            line = word
        else:
            line = word if not line else line + " " + word
    return lines + [line] if line else lines


def play_on_pc(script):
    exe = sys.executable
    if os.name == "nt":
        w = os.path.join(os.path.dirname(exe), "pythonw.exe")
        exe = w if os.path.exists(w) else exe
    flags = getattr(subprocess, "DETACHED_PROCESS", 0) if os.name == "nt" else 0
    subprocess.Popen([exe, os.path.join(PC_DIR, script)], cwd=PC_DIR, close_fds=True, creationflags=flags,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


class Card:
    def __init__(self, name):
        self.name = name
        self.title, self.kind, self.blurb, self.col, self.script = catalog.entry(name)
        self.pic = None
        path = catalog.thumb_path(name)
        if path:
            try:
                self.pic = pygame.transform.smoothscale(pygame.image.load(path).convert(), (TW, TH))
            except Exception:
                self.pic = None
        if self.pic is None:
            self.pic = pygame.Surface((TW, TH))
            self.pic.fill(tuple(c // 5 for c in self.col))
            font.draw(self.pic, self.title[:14], TW // 2, TH // 2 - 6, self.col, scale=2, align="center")
        self.rect = pygame.Rect(0, 0, TW, TH)
        self.case_btn = self.pc_btn = None
        self.pc = HAS_PC and self.kind == "game" and bool(self.script) \
            and os.path.exists(os.path.join(PC_DIR, self.script or ""))


class App:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("PiTower Launcher")
        icon = os.path.join(HERE, "launcher-icon.png")
        if os.path.exists(icon):
            try:
                pygame.display.set_icon(pygame.image.load(icon))
            except Exception:
                pass
        info = pygame.display.Info()
        k = 1.0                                     # shrink to fit a small desktop, never below 40%
        if info.current_w > 400 and info.current_h > 300:
            k = max(0.4, min(1.0, (info.current_w - 40) / LW, (info.current_h - 110) / LH))
        self.win = pygame.display.set_mode((int(LW * k), int(LH * k)), pygame.RESIZABLE)
        self.canvas = pygame.Surface((LW, LH))
        self.bg = self._background()
        self.host = "THIS PI" if LOCAL else load_host(sys.argv)
        self.link = Link(self.host)
        self.cards = [Card(n) for n in catalog.ordered(catalog.GAMES + catalog.SCENES)]
        self.installed = None           # what the case offers, once it has said
        self.current = None             # what the case is showing
        self.reachable = None
        self.pending = None             # (name, since) while a switch is on its way
        self.message, self.message_at, self.message_col = "", 0.0, DIM
        self.focus, self.keys_used = 0, False
        self.editing = None             # the host being typed, while it is
        self.hover = None
        self.next_poll = 0.0
        self.buttons = {}
        self.cursor = None
        self._layout()
        self.refresh()

    # ------------------------------------------------------------ talking to the case
    def refresh(self):
        self.link.ask("list")
        self.link.ask("status")
        self.next_poll = time.monotonic() + POLL

    def show(self, name):
        if self.installed is not None and name not in self.installed and name != catalog.LAUNCHER:
            self.say("THE CASE DOESN'T HAVE %s" % catalog.entry(name)[0], RED)
            return
        self.pending = (name, time.monotonic())
        self.link.ask(name)

    def step(self, which):
        self.pending = ("?", time.monotonic())
        self.link.ask(which)

    def say(self, text, col=DIM):
        self.message, self.message_at, self.message_col = text, time.monotonic(), col

    def _results(self):
        while True:
            try:
                host, args, ok, out, err = self.link.results.get_nowait()
            except queue.Empty:
                return
            self.link.busy -= 1
            if host != self.link.host:
                continue                      # an answer from before the host was changed
            if not ok:
                if args and args[0] not in ("list", "status") and "unknown style" in err:
                    self.say("THE CASE DOESN'T HAVE THAT ONE", RED)
                else:
                    self.reachable = False
                    self.say(explain(self.host, err) if not LOCAL else "SCREEN-STYLE: " + err[:80], RED)
                self.pending = None
                continue
            self.reachable = True
            if args == ["list"]:
                self.installed = out.split()
                self._layout()
                continue
            words = out.split()
            self.current = words[-1] if words else None
            if args != ["status"]:                      # the answer to a switch: it's done
                self.pending = None
                if self.current:
                    self.say("THE CASE IS SHOWING %s" % catalog.entry(self.current)[0])

    # ------------------------------------------------------------ layout and drawing
    def _background(self):
        bg = pygame.Surface((LW, LH))
        for y in range(LH):
            k = y / LH
            bg.fill((int(10 - 6 * k), int(12 - 7 * k), int(26 - 16 * k)), (0, y, LW, 1))
        for y in range(8, LH, 18):
            for x in range(8, LW, 18):
                bg.set_at((x, y), (24, 28, 44))
        return bg

    def visible(self):
        if self.installed is None:
            return self.cards
        return [c for c in self.cards if c.name in self.installed]

    def _layout(self):
        games = [c for c in self.visible() if c.kind == "game"]
        scenes = [c for c in self.visible() if c.kind != "game"]
        for row, y in ((games, GAMES_Y), (scenes, SCENES_Y)):
            for k, c in enumerate(row[:COLS]):
                c.rect = pygame.Rect(X0 + k * (TW + GAP), y, TW, TH)
                c.case_btn = c.pc_btn = None
                if c.pc:
                    by = y + TH + 30
                    c.case_btn = pygame.Rect(c.rect.x, by, (TW - 8) // 2, 22)
                    c.pc_btn = pygame.Rect(c.rect.x + (TW + 8) // 2, by, (TW - 8) // 2, 22)
        self.buttons = {}
        x = LW - X0
        for key, label in (("launcher", "CASE MENU"), ("next", "NEXT"), ("prev", "PREV")):
            w = font.width(label, 2, "tiny") + 32
            x -= w
            self.buttons[key] = (pygame.Rect(x, LH - 44, w, 28), label)
            x -= 10
        if "launcher" in self.buttons and self.installed is not None and catalog.LAUNCHER not in self.installed:
            del self.buttons["launcher"]
        self.host_rect = pygame.Rect(LW - X0 - 420, 58, 420, 20)
        self.focus = min(self.focus, max(0, len(self.visible()) - 1))

    def text(self, s, x, y, col=TEXT, scale=2, align="left", tiny=False):
        return font.draw(self.canvas, s, x, y, col, scale=scale, align=align, font="tiny" if tiny else "big")

    def _button(self, rect, label, col, hot, glyph=None):
        c = self.canvas
        pygame.draw.rect(c, tuple(v // (3 if hot else 6) for v in col), rect, border_radius=5)
        pygame.draw.rect(c, col if hot else tuple(v // 2 for v in col), rect, 1, border_radius=5)
        w = font.width(label, 2, "tiny") + (12 if glyph else 0)
        x = rect.centerx - w // 2
        if glyph == "play":
            cy = rect.centery
            pygame.draw.polygon(c, col, [(x, cy - 4), (x + 6, cy), (x, cy + 4)])
            x += 12
        font.draw(c, label, x, rect.y + 6, TEXT if hot else col, scale=2, font="tiny")

    def _card(self, card, t, mouse):
        c = self.canvas
        r = card.rect
        on_case = card.name == self.current
        hot = r.collidepoint(mouse) if mouse else False
        focused = self.keys_used and self.visible().index(card) == self.focus
        if on_case:
            glow = pygame.Surface((TW + 40, TH + 40))
            glow.fill((0, 0, 0))
            for k in range(10, 0, -1):
                a = (11 - k) / 11 * (0.6 + 0.4 * abs(((t * 0.8) % 2) - 1))
                pygame.draw.rect(glow, tuple(int(v * a * 0.35) for v in card.col),
                                 (20 - 2 * k, 20 - 2 * k, TW + 4 * k, TH + 4 * k), border_radius=6 + k)
            c.blit(glow, (r.x - 20, r.y - 20), special_flags=pygame.BLEND_ADD)
        c.blit(card.pic, r)
        if self.pending and self.pending[0] == card.name:
            shade = pygame.Surface((TW, TH))
            shade.fill((110, 110, 120))
            c.blit(shade, r, special_flags=pygame.BLEND_MULT)
            dots = "." * (1 + int(t * 3) % 3)
            self.text("SWITCHING" + dots, r.centerx - font.width("SWITCHING", 2, "tiny") // 2, r.centery - 6, TEXT, 2,
                      tiny=True)
        edge = card.col if (on_case or hot or focused) else tuple(v // 3 for v in card.col)
        pygame.draw.rect(c, edge, r.inflate(6, 6), 3 if on_case else 2 if (hot or focused) else 1, border_radius=5)
        if focused:
            pygame.draw.rect(c, TEXT, r.inflate(14, 14), 1, border_radius=8)
        if on_case:
            label = "ON THE CASE"
            w = font.width(label, 2, "tiny") + 14
            pill = pygame.Rect(r.x + 8, r.y + 8, w, 18)
            pygame.draw.rect(c, tuple(v // 5 for v in card.col), pill, border_radius=5)
            pygame.draw.rect(c, card.col, pill, 1, border_radius=5)
            font.draw(c, label, pill.x + 7, pill.y + 5, card.col, scale=2, font="tiny")
        self.text(card.title, r.centerx, r.bottom + 10, TEXT if (on_case or hot) else (196, 202, 220), 2,
                  align="center")
        if card.case_btn:
            self._button(card.case_btn, "CASE", card.col, card.case_btn.collidepoint(mouse) if mouse else False,
                         "play")
            self._button(card.pc_btn, "THIS PC", card.col, card.pc_btn.collidepoint(mouse) if mouse else False,
                         "play")

    def draw(self, t, mouse):
        c = self.canvas
        c.blit(self.bg, (0, 0))
        self.text("PITOWER LAUNCHER", X0, 24, TEXT, 3)
        self.text("PICK WHAT THE CASE SCREEN SHOWS", X0 + 2, 56, DIM, 2, tiny=True)
        # top right: what the case is showing, and which Pi
        right = LW - X0
        self.text("ON THE CASE", right, 18, DIM, 2, align="right", tiny=True)
        if self.reachable is False:
            title, col = "NOT CONNECTED", RED
        elif self.current is None:
            title, col = "ASKING" + "." * (1 + int(t * 3) % 3), DIM
        elif self.current == catalog.LAUNCHER:
            title, col = "THE LAUNCHER", GOLD
        else:
            title, col = catalog.entry(self.current)[0], catalog.entry(self.current)[3]
        w = self.text(title, right, 32, col, 2, align="right")
        pygame.draw.circle(c, (90, 230, 140) if self.reachable else RED if self.reachable is False else FAINT,
                           (right - w - 12, 39), 4)
        if self.editing is not None:                  # the host in the big font: the tiny one has no @
            caret = "_" if int(t * 2) % 2 == 0 else " "
            pygame.draw.rect(c, (18, 22, 36), self.host_rect.inflate(10, 8), border_radius=4)
            pygame.draw.rect(c, GOLD, self.host_rect.inflate(10, 8), 1, border_radius=4)
            self.text(self.editing + caret, right, 61, GOLD, 2, align="right")
        elif LOCAL:
            self.text("RUNNING ON THE PI ITSELF", right, 63, DIM, 2, align="right", tiny=True)
        else:
            hot = bool(mouse and self.host_rect.collidepoint(mouse))
            w = self.text("CHANGE", right, 63, TEXT if hot else DIM, 2, align="right", tiny=True)
            self.text(self.host, right - w - 16, 61, TEXT if hot else DIM, 2, align="right")
        # the two rows
        cards = self.visible()
        for label, kind, y in (("GAMES", "game", GAMES_Y), ("SCENES", "scene", SCENES_Y)):
            if not any(cd.kind == kind for cd in cards):
                continue
            w = self.text(label, X0, y - 26, (196, 202, 220), 2)
            pygame.draw.line(c, FAINT, (X0 + w + 14, y - 19), (LW - X0, y - 19))
        for card in cards:
            self._card(card, t, mouse)
        # bottom: messages (or what the card under the mouse is), and the step buttons
        if self.editing is not None:
            lines, col = ["TYPE THE PI'S SSH HOST NAME, THEN PRESS ENTER (ESC CANCELS)"], GOLD
        elif self.message and time.monotonic() - self.message_at < 12:
            lines, col = wrap(self.message, 70), self.message_col
        else:
            lines, col = wrap(self.hover.blurb, 70) if self.hover else [], DIM
        for k, line in enumerate(lines[:2]):
            self.text(line, X0, LH - 44 + k * 14, col, 2, tiny=True)
        for key, (rect, label) in self.buttons.items():
            self._button(rect, label, (150, 170, 220), bool(mouse and rect.collidepoint(mouse)))

    # ------------------------------------------------------------ input
    def click(self, pos):
        if self.editing is not None:
            return
        if not LOCAL and self.host_rect.collidepoint(pos):
            self.editing = self.host
            return
        for key, (rect, _) in self.buttons.items():
            if rect.collidepoint(pos):
                return self.show(catalog.LAUNCHER) if key == "launcher" else self.step(key)
        for card in self.visible():
            if card.pc_btn and card.pc_btn.collidepoint(pos):
                return self.play_here(card)
            if card.rect.collidepoint(pos) or (card.case_btn and card.case_btn.collidepoint(pos)):
                self.focus = self.visible().index(card)
                return self.show(card.name)

    def play_here(self, card):
        try:
            play_on_pc(card.script)
            self.say("STARTING %s ON THIS PC" % card.title, card.col)
        except OSError as e:
            self.say("COULDN'T START %s: %s" % (card.title, e), RED)

    def key(self, ev):
        if self.editing is not None:
            if ev.key == pygame.K_RETURN:
                host = self.editing.strip()
                if HOST_OK.fullmatch(host) and not host.startswith("-"):
                    self.host = self.link.host = host
                    save_host(host)
                    self.installed = self.current = self.reachable = None
                    self.say("ASKING %s..." % host)
                    self.refresh()
                else:
                    self.say("THAT DOESN'T LOOK LIKE A HOST NAME", RED)
                self.editing = None
            elif ev.key == pygame.K_ESCAPE:
                self.editing = None
            elif ev.key == pygame.K_BACKSPACE:
                self.editing = self.editing[:-1]
            elif ev.unicode and HOST_OK.fullmatch(ev.unicode) and len(self.editing) < 60:
                self.editing += ev.unicode
            return True
        cards = self.visible()
        if ev.key == pygame.K_ESCAPE:
            return False
        if ev.key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_DOWN) and cards:
            if self.keys_used:
                cur = cards[self.focus]
                if ev.key in (pygame.K_LEFT, pygame.K_RIGHT):
                    self.focus = (self.focus + (1 if ev.key == pygame.K_RIGHT else -1)) % len(cards)
                else:
                    other = [k for k, cd in enumerate(cards) if cd.kind != cur.kind]
                    if other:
                        self.focus = min(other, key=lambda k: abs(cards[k].rect.x - cur.rect.x))
            self.keys_used = True
        elif ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE) and cards:
            self.keys_used = True
            self.show(cards[self.focus].name)
        elif ev.key == pygame.K_p and cards and cards[self.focus].pc:
            self.play_here(cards[self.focus])
        elif ev.key == pygame.K_n:
            self.step("next")
        elif ev.key == pygame.K_b:
            self.step("prev")
        elif ev.key == pygame.K_l:
            self.show(catalog.LAUNCHER)
        elif ev.key == pygame.K_F5:
            self.refresh()
        return True

    # ------------------------------------------------------------ main loop
    def run(self):
        clock = pygame.time.Clock()
        start = time.monotonic()
        running = True
        while running:
            ww, wh = self.win.get_size()
            k = min(ww / LW, wh / LH)
            ox, oy = (ww - int(LW * k)) // 2, (wh - int(LH * k)) // 2
            mx, my = pygame.mouse.get_pos()
            mouse = ((mx - ox) / k, (my - oy) / k) if pygame.mouse.get_focused() else None
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    running = False
                elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                    self.keys_used = False
                    self.click(((ev.pos[0] - ox) / k, (ev.pos[1] - oy) / k))
                elif ev.type == pygame.KEYDOWN:
                    running = self.key(ev)
            self._results()
            now = time.monotonic()
            if now >= self.next_poll and self.link.busy == 0:
                self.link.ask("status")
                self.next_poll = now + POLL
            if self.pending and now - self.pending[1] > 20:
                self.pending = None
            self.hover = next((cd for cd in self.visible() if mouse and cd.rect.collidepoint(mouse)), None)
            cursor = pygame.SYSTEM_CURSOR_HAND if mouse and self._clickable(mouse) else pygame.SYSTEM_CURSOR_ARROW
            if cursor != self.cursor:
                self.cursor = cursor
                try:
                    pygame.mouse.set_cursor(cursor)
                except pygame.error:
                    pass
            self.draw(now - start, mouse)
            self.win.fill((0, 0, 0))
            if (ww, wh) == (LW, LH):
                self.win.blit(self.canvas, (0, 0))
            else:
                self.win.blit(pygame.transform.smoothscale(self.canvas, (int(LW * k), int(LH * k))), (ox, oy))
            pygame.display.flip()
            clock.tick(30)
        pygame.quit()

    def _clickable(self, p):
        if not LOCAL and self.editing is None and self.host_rect.collidepoint(p):
            return True
        if any(r.collidepoint(p) for r, _ in self.buttons.values()):
            return True
        return any(cd.rect.collidepoint(p) or (cd.pc_btn and cd.pc_btn.collidepoint(p))
                   or (cd.case_btn and cd.case_btn.collidepoint(p)) for cd in self.visible())


def main():
    App().run()


if __name__ == "__main__":
    main()
