"""The alien theme: shipcomputer background and hypersleep splash - registered, loads, survives odd sizes,
parameters and terminal events.

    python -m unittest discover -s tests -v
"""
import os
import sys
import time
import unittest

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pygame  # noqa: E402

from pyterm import backgrounds, signals, splash, themes  # noqa: E402


class ShipComputerTests(unittest.TestCase):
    def test_registered_and_theme_loads(self):
        self.assertIn('shipcomputer', backgrounds.BACKGROUNDS)
        self.assertIn('hypersleep', splash.SPLASHES)
        th = themes.load_theme('alien')
        self.assertEqual(th['name'], 'alien')
        self.assertEqual(list(th['background']), ['shipcomputer'])
        self.assertEqual(th['splash'], 'hypersleep')

    def test_draws_at_odd_sizes(self):
        for w, h in ((1280, 800), (640, 400), (317, 201), (200, 120), (48, 32), (1920, 1080)):
            b = backgrounds.BACKGROUNDS['shipcomputer'](w, h, {'shipcomputer': {}})
            surf = pygame.Surface((w, h))
            for _ in range(5):
                b.update(1 / 30, 0.5)
                b.draw(surf, True)
            self.assertEqual(surf.get_size(), (w, h))

    def test_params(self):
        b = backgrounds.BACKGROUNDS['shipcomputer'](640, 400, {'shipcomputer': {
            'planet': False, 'terrain': False, 'tracker': False, 'blips': 0, 'alert': 0}})
        surf = pygame.Surface((640, 400))
        for _ in range(200):
            b.update(0.2, 1.0)
            b.draw(surf, True)
        self.assertEqual(b.blips, [], 'blips: 0 - nothing ever shows up')
        signals.cmd = (1, 0.1, time.time())
        b.update(1 / 30, 0)
        self.assertEqual(b.alert, 0.0, 'alert: 0 - no emergency')

    def test_reacts_to_the_terminal(self):
        b = backgrounds.BACKGROUNDS['shipcomputer'](640, 400, {'shipcomputer': {}})
        surf = pygame.Surface((640, 400))
        b.update(1 / 30, 0)
        signals.letter_seq += 1
        signals.letters.append((signals.letter_seq, 'a', 100, 100, True))
        b.update(1 / 30, 0)
        self.assertGreater(max(b.lamps), 0.5, 'a typed letter blinks an input lamp')
        signals.cmd = (1, 0.1, time.time())
        b.update(1 / 30, 0)
        self.assertGreater(b.alert, 0.9, 'a failed command sounds the emergency')
        self.assertGreaterEqual(len(b.blips), 3, 'and something rushes the tracker')
        b.draw(surf, True)
        signals.cmd = (0, 0.1, time.time())
        b.update(1 / 30, 0)
        self.assertGreater(b.ok, 0, 'a command that works shows OK')

    def test_splash_runs_to_the_end(self):
        class FakeFont:
            cw, ch = 8, 16

        class FakeApp:
            font = FakeFont()
            vw, vh = 640, 400
            sound = None

        sp = splash.Hypersleep(FakeApp())
        surf = pygame.Surface((640, 400))
        glyph = pygame.Surface((8, 16))
        while not sp.done:
            sp.update(1 / 20)
            sp.draw(surf, lambda c, a, b, rgb: glyph)
        self.assertTrue(sp.done)



class MissingThemeTests(unittest.TestCase):
    def test_unknown_theme_is_flagged(self):
        th = themes.load_theme('no-such-theme-xyz')
        self.assertEqual(th.get('_missing'), 'no-such-theme-xyz')
        self.assertIsNone(themes.load_theme('alien').get('_missing'))

    def test_app_says_so_in_the_window(self):
        from pyterm import app as appmod
        from pyterm.config import build_config
        appmod.App._demo_used = True
        cfg, args = build_config(['--demo', '-t', 'no-such-theme-xyz', '--size', '640x400', '--gpu', 'false', '--no-sound'])
        cfg['intro'] = False
        app = appmod.App(cfg, args)
        self.assertTrue(any('no-such-theme-xyz' in n[0] for n in app.notes), app.notes)


if __name__ == '__main__':
    unittest.main()
