"""shipcomputer: the console of a deep-space tug in a 1979 sci-fi horror film - green phosphor vector graphics.

My own design in that spirit (no names, logos or creatures from any film):

  * a wireframe planetoid turning slowly, the ship's dashed orbit around it
  * vector terrain scrolling toward you below it, as on an approach screen
  * a motion tracker in the corner: a ping ring sweeps out every 1.5 s and lights up the blips it passes;
    something is out there - more of it when the terminal gets busy
  * a status band (ship time, crew in hypersleep, O2, hull, reactor), telemetry scrolling up the left edge,
    a row of input lamps that blink with your typing, a slow refresh bar rolling down the glass

Reacts to the terminal: a failed command sounds EMERGENCY (rotating red beacons, red strobe, the picture shakes,
blips rush the tracker), a command that works shows OK, the bell pings the tracker, output energy spins up the
reactor and the terrain.

bg_params: {shipcomputer: {planet: true, terrain: true, tracker: true, blips: 1.0, alert: 1.0, speed: 1.0}}
  blips: how often something shows up on the tracker (0 = never), alert: emergency strength (0 = off)
"""
from __future__ import annotations

import math
import random
import time

import numpy as np
import pygame

from . import signals
from .backgrounds import Background

ADD = pygame.BLEND_RGB_ADD
G = (70, 255, 130)          # phosphor green
GM = (34, 150, 74)
GD = (14, 70, 34)
GDD = (6, 30, 16)
RED = (255, 44, 30)
AMBER = (255, 176, 48)


def _tiny(surf, x, y, text, k, col):
    """3x5 pixel capitals (the weather font), k = pixel size; returns the width"""
    from .weather import _F
    x0 = x
    for ch in str(text).upper():
        g = _F.get(ch, _F[' '])
        for i, v in enumerate(g):
            if v == '#':
                surf.fill(col, (x0 + (i % 3) * k, y + (i // 3) * k, k, k))
        x0 += 4 * k
    return x0 - x


def _tiny_w(text, k):
    return len(str(text)) * 4 * k


class ShipComputer(Background):
    name = 'shipcomputer'
    opaque = True

    def resize(self, w, h):
        super().resize(w, h)
        self.k = k = max(1, min(w, h) // 240)
        self.speed = float(self.p('speed', 1.0))
        self.rate = max(0.0, float(self.p('blips', 1.0)))
        self.alert_strength = max(0.0, min(1.0, float(self.p('alert', 1.0))))
        rng = random.Random(7)
        self.stars = [[rng.uniform(0, w), rng.uniform(0, h * 0.62), rng.choice((1, 1, 1, 2)), rng.uniform(0.2, 1.0)]
                      for _ in range(max(20, w * h // 5000))]
        # terrain height field, periodic in both directions
        n = np.random.default_rng(3)
        tw, td = 96, 64
        hgt = np.zeros((td, tw), np.float32)
        for octave, amp in ((4, 1.0), (8, 0.5), (16, 0.25), (32, 0.12)):
            g = n.random((octave, octave)).astype(np.float32)
            ys = np.linspace(0, octave, td, endpoint=False)
            xs = np.linspace(0, octave, tw, endpoint=False)
            y0, x0 = ys.astype(int), xs.astype(int)
            fy, fx = (ys - y0)[:, None], (xs - x0)[None, :]
            fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
            y1, x1 = (y0 + 1) % octave, (x0 + 1) % octave
            a = g[y0][:, x0] * (1 - fx) + g[y0][:, x1] * fx
            b = g[y1][:, x0] * (1 - fx) + g[y1][:, x1] * fx
            hgt += (a * (1 - fy) + b * fy) * amp
        hgt = (hgt - hgt.min()) / max(1e-6, hgt.max() - hgt.min())
        self.hgt = hgt ** 1.6
        self.scroll = 0.0
        # layout
        self.band = 9 * k                                    # status band height
        self.horizon = int(h * 0.62)
        self.pr = max(8, int(min(w, h) * 0.15))
        self.pc = (int(w * 0.74), int(h * 0.3))
        ts = max(30, int(min(w, h) * 0.22))
        self.tr = ts                                         # tracker radius
        self.to = (w - ts - 6 * k, h - 6 * k)                # tracker origin (bottom middle of its fan)
        self.static = self._make_static()
        self.housing = self._make_housing()
        # state
        self.blips = []                                      # [angle, dist 0..1, speed, lit]
        self.ping = 0.0
        self.next_blip = 6.0
        self.alert = 0.0
        self.ok = 0.0
        self.lamps = [0.0] * 8
        self.reactor = 0.6
        self.tele = [self._tele_line(rng) for _ in range(max(4, (h - self.band) // (7 * k) + 2))]
        self.tele_off = 0.0
        self.seq = signals.letter_seq
        self.last_cmd = signals.cmd
        self.last_bell = signals.bell

    @staticmethod
    def _tele_line(rng):
        kind = rng.choice(('NAV', 'VEC', 'THR', 'GRV', 'RAD', 'TMP', 'COM', 'SEN'))
        return '%s %s%05.2f' % (kind, rng.choice('+-'), rng.uniform(0, 99))

    def _make_static(self):
        w, h, k = self.w, self.h, self.k
        s = pygame.Surface((w, h))
        s.fill((2, 9, 5))
        noise = (np.random.default_rng(11).random((w, h)) * 7).astype(np.uint8)
        arr = pygame.surfarray.pixels3d(s)
        arr[..., 1] += noise
        arr[..., 0] += noise // 3
        arr[..., 2] += noise // 2
        del arr
        # corner brackets of the console glass
        L = 10 * k
        for (x, y, dx, dy) in ((2, 2, 1, 1), (w - 3, 2, -1, 1), (2, h - 3, 1, -1), (w - 3, h - 3, -1, -1)):
            pygame.draw.line(s, GM, (x, y), (x + dx * L, y), k)
            pygame.draw.line(s, GM, (x, y), (x, y + dy * L), k)
        # status band rules
        pygame.draw.line(s, GD, (12 * k, self.band), (w - 12 * k, self.band), 1)
        return s

    def _make_housing(self):
        """the motion tracker's screen: fan with range arcs and spokes (drawn over the terrain)"""
        k = self.k
        ox, oy = self.to
        R = self.tr
        rect = pygame.Rect(ox - R - 4 * k, oy - R - 4 * k, 2 * R + 8 * k, R + 6 * k)
        s = pygame.Surface(rect.size)
        s.fill((3, 14, 8))
        pygame.draw.rect(s, GD, s.get_rect(), 1)
        lx, ly = ox - rect.x, oy - rect.y
        for i in range(1, 5):
            r = R * i // 4
            pygame.draw.arc(s, GD if i < 4 else GM, (lx - r, ly - r, 2 * r, 2 * r), math.radians(20), math.radians(160), 1)
        for a in (20, 55, 90, 125, 160):
            ar = math.radians(a)
            pygame.draw.line(s, GDD if a != 90 else GD, (lx, ly), (lx + math.cos(ar) * R, ly - math.sin(ar) * R), 1)
        _tiny(s, 2 * k, 2 * k, 'MOTION', k, GM)
        return s, rect.topleft

    # ------------------------------------------------------------------ update
    def update(self, dt, energy):
        super().update(dt, energy)
        sp = self.speed
        e = max(0.0, min(2.0, energy))
        self.scroll += dt * sp * (0.6 + e * 1.5)
        self.reactor += (0.55 + e * 0.2 + (0.25 if self.alert > 0.1 else 0) - self.reactor) * min(1.0, dt * 1.5)
        self.ok = max(0.0, self.ok - dt)
        self.alert = max(0.0, self.alert - dt / 5.0)
        for i in range(len(self.lamps)):
            self.lamps[i] = max(0.0, self.lamps[i] - dt * 3)
        # telemetry scrolls up
        self.tele_off += dt * sp * (6 + e * 30) * self.k
        lh = 7 * self.k
        while self.tele_off >= lh:
            self.tele_off -= lh
            self.tele.pop(0)
            self.tele.append(self._tele_line(random))
        # terminal events
        new, self.seq = signals.take_letters(self.seq)
        for _, c, x, y, typed in new[-8:]:
            if typed:
                self.lamps[random.randrange(len(self.lamps))] = 1.0
        if signals.cmd is not self.last_cmd and signals.cmd:
            self.last_cmd = signals.cmd
            if signals.cmd[0] and self.alert_strength > 0:
                self.alert = 1.0
                signals.shake = max(signals.shake, 0.25 * self.alert_strength)
                for _ in range(random.randint(3, 6)):
                    self._blip(fast=True)
                self.ping = 0.0
            elif not signals.cmd[0]:
                self.ok = 1.6
        if signals.bell and signals.bell is not self.last_bell:
            self.last_bell = signals.bell
            self.ping = 0.0
        # tracker
        period = 0.8 if self.alert > 0.2 else 1.5
        self.ping += dt / period
        if self.ping >= 1.0:
            self.ping -= 1.0
        self.next_blip -= dt * self.rate * (1 + e * 3)
        if self.next_blip <= 0 and self.rate > 0:
            self.next_blip = random.uniform(8, 22)
            self._blip()
        ring = self.ping
        for b in self.blips:
            b[1] -= b[2] * dt * sp
            b[0] += math.sin(self.t * 1.7 + b[2] * 40) * dt * 0.15
            if abs(b[1] - ring) < 0.06:
                b[3] = 1.0
            b[3] = max(0.0, b[3] - dt * 1.2)
        self.blips = [b for b in self.blips if b[1] > 0.04][-24:]

    def _blip(self, fast=False):
        a = random.uniform(math.radians(30), math.radians(150))
        self.blips.append([a, random.uniform(0.85, 1.0), random.uniform(0.12, 0.22) if fast else random.uniform(0.02, 0.06), 0.0])

    # ------------------------------------------------------------------ draw
    def draw(self, surf, first):
        w, h, k, t = self.w, self.h, self.k, self.t
        surf.blit(self.static, (0, 0))
        for x, y, sz, v in self.stars:                        # stars drift slowly past
            xx = (x - t * 4 * v * self.speed) % w
            c = int(40 + 90 * v)
            surf.fill((c // 3, c, c // 2), (int(xx), int(y), sz, sz))
        if self.p('terrain', True):
            self._terrain(surf)
        if self.p('planet', True):
            self._planet(surf)
        self._telemetry(surf)
        if self.p('tracker', True):
            surf.blit(*self.housing)
            self._tracker(surf)
        self._band(surf)
        # slow refresh bar rolling down the glass
        y = int((t * 0.12 % 1.0) * (h + 40)) - 20
        bar = pygame.Surface((w, 6 * k))
        bar.fill((0, 10, 5))
        surf.blit(bar, (0, y), special_flags=ADD)
        if self.alert > 0.01:
            self._emergency(surf)

    def _terrain(self, surf):
        """vector mountains on a perspective grid: rows march toward you, peaks can rise above the horizon"""
        w, h = self.w, self.h
        hz = self.horizon
        f = h - hz                                            # focal length = ground band height
        if f < 8:
            return
        td, tw = self.hgt.shape
        off = self.scroll
        frac = off % 1.0
        cols = 56
        xs = np.linspace(-9.0, 9.0, cols)
        xi = ((xs + 9.0) / 18.0 * (tw - 1)).astype(int)
        valley = np.clip((np.abs(xs) - 0.8) / 2.5, 0.0, 1.0)  # a flat valley ahead, mountains to the sides
        rows = 16
        prev = None
        for r in range(rows, 0, -1):                          # far to near
            z = r - frac + 0.6
            zi = int(off) + rows - r
            hv = self.hgt[zi % td][xi] * (0.15 + 0.85 * valley)
            ys = hz + f * (1.0 - hv * 5.0) / z
            sx = w / 2 + xs * f * 0.9 / z
            pts = list(zip(sx.tolist(), ys.tolist()))
            fade = max(0.15, min(1.0, 2.2 / z))
            col = (int(GM[0] * fade), int(GM[1] * fade), int(GM[2] * fade))
            pygame.draw.lines(surf, col, False, pts, 1)
            if prev is not None:
                dim = (col[0] * 2 // 3, col[1] * 2 // 3, col[2] * 2 // 3)
                for i in range(0, cols, 2):
                    pygame.draw.line(surf, dim, pts[i], prev[i], 1)
            prev = pts
        pygame.draw.line(surf, GD, (0, hz), (w, hz), 1)

    def _planet(self, surf):
        cx, cy = self.pc
        R = self.pr
        t = self.t * 0.25 * self.speed
        tilt = 0.45
        ct, st = math.cos(tilt), math.sin(tilt)

        def proj(lat, lon):
            x = math.cos(lat) * math.cos(lon + t)
            y = math.sin(lat)
            z = math.cos(lat) * math.sin(lon + t)
            y, z = y * ct - z * st, y * st + z * ct
            return cx + x * R, cy - y * R, z

        for i in range(1, 8):                                 # latitude rings
            lat = -math.pi / 2 + i * math.pi / 8
            pts = [proj(lat, j * math.tau / 32) for j in range(33)]
            for a, b in zip(pts, pts[1:]):
                pygame.draw.line(surf, GM if a[2] > 0 else GDD, a[:2], b[:2], 1)
        for j in range(12):                                   # meridians
            lon = j * math.tau / 12
            pts = [proj(-math.pi / 2 + i * math.pi / 16, lon) for i in range(17)]
            for a, b in zip(pts, pts[1:]):
                pygame.draw.line(surf, GM if a[2] > 0 else GDD, a[:2], b[:2], 1)
        pygame.draw.circle(surf, GM, (int(cx), int(cy)), R, 1)
        # dashed orbit with the ship on it
        orx, ory = R * 1.7, R * 0.45
        for i in range(0, 48, 2):
            a0, a1 = i * math.tau / 48, (i + 1) * math.tau / 48
            behind = math.sin(a0) < 0
            p0 = (cx + math.cos(a0) * orx, cy + math.sin(a0) * ory)
            p1 = (cx + math.cos(a1) * orx, cy + math.sin(a1) * ory)
            if behind and math.hypot(p0[0] - cx, p0[1] - cy) < R:
                continue
            pygame.draw.line(surf, GD, p0, p1, 1)
        a = self.t * 0.4 * self.speed
        sx, sy = cx + math.cos(a) * orx, cy + math.sin(a) * ory
        if not (math.sin(a) < 0 and math.hypot(sx - cx, sy - cy) < R):
            k = self.k
            pygame.draw.polygon(surf, G, [(sx, sy - 2 * k), (sx + 2 * k, sy + 2 * k), (sx - 2 * k, sy + 2 * k)], 1)
            if int(self.t * 2) % 2:
                _tiny(surf, int(sx + 4 * k), int(sy - 2 * k), 'TUG', k, GM)
        k = self.k
        _tiny(surf, int(cx - R), int(cy + R + 4 * k), 'PLANETOID  RANGE %05d KM' % (40000 + int(math.sin(self.t * 0.05) * 9000)), k, GD)

    def _telemetry(self, surf):
        k = self.k
        lh = 7 * k
        y = self.band + 4 * k - int(self.tele_off)
        for line in self.tele:
            if y > self.band + 2 * k:
                _tiny(surf, 6 * k, y, line, k, GDD if y > self.horizon else GD)
            y += lh

    def _tracker(self, surf):
        k = self.k
        ox, oy = self.to
        R = self.tr
        alert = self.alert > 0.2
        rc = RED if alert else G
        r = int(self.ping * R)
        if r > 2:
            fade = 1 - self.ping
            col = tuple(int(c * (0.3 + 0.7 * fade)) for c in rc)
            pygame.draw.arc(surf, col, (ox - r, oy - r, 2 * r, 2 * r), math.radians(20), math.radians(160), max(1, k))
        near = None
        for a, d, _, lit in self.blips:
            x, y = ox + math.cos(a) * d * R, oy - math.sin(a) * d * R
            if lit > 0.02:
                v = lit
                pygame.draw.circle(surf, tuple(int(c * v) for c in rc), (int(x), int(y)), max(2, int(2.5 * k)))
                if lit > 0.6:
                    pygame.draw.circle(surf, tuple(int(c * v * 0.4) for c in rc), (int(x), int(y)), max(4, 5 * k), 1)
            near = d if near is None else min(near, d)
        dist = '%02d M' % max(1, int(near * 30)) if near is not None else '-- M'
        _tiny(surf, ox + R - _tiny_w(dist, k) - 2 * k, oy - R - 2 * k, dist, k, rc if near is not None else GD)
        pygame.draw.circle(surf, rc, (ox, oy), max(1, k))

    def _band(self, surf):
        w, k, t = self.w, self.k, self.t
        y = 3 * k
        lt = time.localtime()
        left = 'SHIP TIME %04d.%02d.%02d %02d:%02d:%02d' % (lt.tm_year, lt.tm_mon, lt.tm_mday, lt.tm_hour, lt.tm_min, lt.tm_sec)
        _tiny(surf, 16 * k, y, left, k, GM)
        if self.alert > 0.2:
            status, col = 'EMERGENCY', RED if int(t * 4) % 2 else AMBER
        elif self.ok > 0:
            status, col = 'COMMAND OK', G
        else:
            status, col = 'CREW 7  HYPERSLEEP', GM
        _tiny(surf, (w - _tiny_w(status, k)) // 2, y, status, k, col)
        o2 = 98.0 + math.sin(t * 0.21) * 0.9
        right = 'O2 %4.1f%%  HULL 100%%  REACTOR %3d%%' % (o2, int(self.reactor * 100))
        rw = _tiny_w(right, k)
        _tiny(surf, w - 16 * k - rw, y, right, k, GM)
        # input lamps under the status
        lx = (w - len(self.lamps) * 5 * k) // 2
        for i, v in enumerate(self.lamps):
            c = tuple(int(GDD[j] + (G[j] - GDD[j]) * v) for j in range(3))
            surf.fill(c, (lx + i * 5 * k, self.band + 2 * k, 3 * k, max(1, k)))

    def _emergency(self, surf):
        w, h, t = self.w, self.h, self.t
        a = self.alert * self.alert_strength
        # red grade, pulsing
        pulse = 0.5 + 0.5 * math.sin(t * 9)
        g = int(255 - 150 * a * (0.6 + 0.4 * pulse))
        surf.fill((255, g, g), special_flags=pygame.BLEND_RGB_MULT)
        # two rotating beacon cones
        beams = pygame.Surface((w, h))
        beams.fill((0, 0, 0))
        L = math.hypot(w, h)
        for bx, ph in ((int(w * 0.08), 0.0), (int(w * 0.92), math.pi)):
            ang = t * 5 + ph
            for spread, col in ((0.14, (30, 4, 1)), (0.06, (70, 10, 4))):
                c = tuple(int(v * a) for v in col)
                pygame.draw.polygon(beams, c, [(bx, 0), (bx + math.cos(ang - spread) * L, math.sin(ang - spread) * L * 0.6 + 0),
                                               (bx + math.cos(ang + spread) * L, math.sin(ang + spread) * L * 0.6)])
        surf.blit(beams, (0, 0), special_flags=ADD)
        if int(t * 4) % 2 == 0:                               # strobe
            v = int(40 * a)
            surf.fill((v, v // 8, v // 10), special_flags=ADD)


SCENES = {'shipcomputer': ShipComputer}
