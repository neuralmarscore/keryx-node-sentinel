"""Every copyright notice must name the license in LICENSE.
Run from the repository root:  python -m unittest discover -s tests -v"""
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*path):
    with open(os.path.join(ROOT, *path), encoding="utf-8") as f:
        return f.read()


class License(unittest.TestCase):
    def test_every_notice_names_the_license_of_the_project(self):
        self.assertIn("GNU GENERAL PUBLIC LICENSE", read("LICENSE")[:200])
        seen = 0
        for folder in ("", "sentinel", "sentinel/web", "sentinel/web/static", "streamlit", "docs/calculator"):
            for name in os.listdir(os.path.join(ROOT, folder)):
                if name.endswith((".py", ".js", ".css", ".html")):
                    for line in re.findall(r".*Copyright \(c\) 2026 raran88.*", read(folder, name)):
                        seen += 1
                        self.assertIn("GPL-3.0-only", line, f"{folder}/{name}")
        self.assertGreater(seen, 40)


if __name__ == "__main__":
    unittest.main()
