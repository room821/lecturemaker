"""find_browser: 실제로 켜지는 브라우저만 고른다.

어떤 실행 환경에는 PATH 에 chromium 이 있지만 본체가 없는 껍데기라 켜자마자 죽는다.
그 껍데기를 집으면 게이트가 「브라우저가 장을 그리지 못했어요」로 멈춘다.
켜 보지 않고 이름만 보고 고르지 않는다. 다른 후보(playwright 가 받아 둔 chromium 등)로 넘어간다.
"""
import os
import stat
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import shoot_figs  # noqa: E402


def _script(dirpath, name, body):
    p = os.path.join(dirpath, name)
    with open(p, "w") as f:
        f.write("#!/bin/sh\n" + body + "\n")
    os.chmod(p, os.stat(p).st_mode | stat.S_IEXEC)
    return p


class FindBrowser(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.bin = os.path.join(self.tmp.name, "bin")
        os.makedirs(self.bin)
        self.home = os.path.join(self.tmp.name, "home")
        os.makedirs(self.home)

    def tearDown(self):
        self.tmp.cleanup()

    def _env(self, **extra):
        env = {"PATH": self.bin, "HOME": self.home}
        env.update(extra)
        return mock.patch.dict(os.environ, env, clear=True)

    def _no_mac_no_pw(self):
        return mock.patch.multiple(shoot_figs, _MAC_CHROME=os.path.join(self.tmp.name, "none"),
                                   _playwright_paths=lambda: [])

    def test_skips_broken_wrapper_on_path(self):
        _script(self.bin, "chromium", "echo 'exec: /usr/lib/chromium/chromium: not found' >&2; exit 127")
        good = _script(self.bin, "google-chrome", "echo 'Chrome 140'; exit 0")
        with self._env(), self._no_mac_no_pw():
            self.assertEqual(shoot_figs.find_browser(), good)

    def test_falls_back_to_playwright_browser(self):
        _script(self.bin, "chromium", "exit 127")
        pw = _script(self.tmp.name, "pw-chrome", "echo 'Chromium 140'; exit 0")
        with self._env(), mock.patch.multiple(shoot_figs, _MAC_CHROME=os.path.join(self.tmp.name, "none"),
                                              _playwright_paths=lambda: [pw]):
            self.assertEqual(shoot_figs.find_browser(), pw)

    def test_finds_playwright_cache_under_browsers_path(self):
        d = os.path.join(self.tmp.name, "pwb", "chromium-1200", "chrome-linux")
        os.makedirs(d)
        exe = _script(d, "chrome", "exit 0")
        with self._env(PLAYWRIGHT_BROWSERS_PATH=os.path.join(self.tmp.name, "pwb")):
            self.assertIn(exe, shoot_figs._cache_candidates())

    def test_none_when_nothing_runs(self):
        _script(self.bin, "chromium", "exit 127")
        with self._env(), self._no_mac_no_pw():
            self.assertIsNone(shoot_figs.find_browser())


if __name__ == "__main__":
    unittest.main()
