"""CRT barrel curvature must not swallow 1-pixel strokes (nearest sampling skipped source columns/rows near the
edges: '1' lost its stem, 'C' a side).

    python -m unittest discover -s tests -v
"""
import os
import sys
import time
import unittest

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pygame  # noqa: E402

from pyterm import post  # noqa: E402


def _post():
    cls = next(c for c in vars(post).values() if isinstance(c, type) and hasattr(c, '_curve'))
    p = cls.__new__(cls)
    p.curve_key = None
    return p


class CurvatureTests(unittest.TestCase):
    def check_lines(self, w, h, amount, vertical):
        p = _post()
        n = w if vertical else h
        lost = []
        for i in range(4, n - 4):
            s = pygame.Surface((w, h), 0, 32)
            s.fill((0, 0, 0))
            if vertical:
                s.fill((255, 255, 255), (i, 0, 1, h))
            else:
                s.fill((255, 255, 255), (0, i, w, 1))
            p._curve(s, amount)
            mid = pygame.surfarray.array3d(s)[:, h // 2] if vertical else pygame.surfarray.array3d(s)[w // 2]
            if mid.max() < 50:
                lost.append(i)
        self.assertEqual(lost, [], 'lines swallowed by the curvature at %s' % lost)

    def test_no_column_is_lost(self):
        self.check_lines(320, 200, 0.06, True)
        self.check_lines(320, 200, 0.3, True)

    def test_no_row_is_lost(self):
        self.check_lines(320, 200, 0.06, False)
        self.check_lines(320, 200, 0.3, False)

    def test_stays_fast(self):
        p = _post()
        s = pygame.Surface((1280, 720), 0, 32)
        p._curve(s, 0.06)
        t = time.perf_counter()
        for _ in range(10):
            p._curve(s, 0.06)
        self.assertLess((time.perf_counter() - t) / 10, 0.025)


if __name__ == '__main__':
    unittest.main()
