"""The "Is my Sentinel genuine?" guide must match the program.
Run from the repository root:  python -m unittest discover -s tests -v"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from sentinel import signing  # noqa: E402


def read(*path):
    with open(os.path.join(ROOT, *path), encoding="utf-8") as f:
        return f.read()


class Genuine(unittest.TestCase):
    def test_guide_shows_the_built_in_key(self):
        for page in (("docs", "wiki", "Genuine.md"), ("docs", "wiki", "de", "Genuine.md")):
            self.assertIn(signing.RELEASE_KEY_PEM, read(*page))


if __name__ == "__main__":
    unittest.main()
