"""The tabs must agree with the earnings calculator, the luck view must add up, and status texts must be translated.
Run from the repository root:  python -m unittest discover -s tests -v"""
import ast
import os
import sys
import tempfile
import time
import unittest

HOME = tempfile.mkdtemp(prefix="sentinel-cons-test-")
os.environ["KERYX_HOME"] = HOME
os.environ["KERYX_DB"] = os.path.join(HOME, "test.db")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sentinel import calc  # noqa: E402
import sentinel.core as core  # noqa: E402


class SameNumbers(unittest.TestCase):
    def test_per_block_times_blocks_is_the_calculator_total(self):
        for tier in (45, 75, 95, 540):
            for holder in (5, 50, 100):
                for fee in (0, 1):
                    e = calc.estimate(12, 3000, tier, holder, pool_fee=fee)
                    self.assertAlmostEqual(e["blocks"] * calc.per_block(tier, holder, pool_fee=fee), e["total"], places=6)


class Translations(unittest.TestCase):
    def tearDown(self):
        core.set_lang("en")

    def test_status_texts(self):
        core.set_lang("de")
        self.assertEqual(core.tr_info("No pool API URL entered (sidebar)."), "Keine Pool-API-URL eingetragen (Startmenü).")
        self.assertEqual(core.tr_info("No JSON response from https://x.example/api"), "Keine JSON-Antwort von https://x.example/api")
        self.assertEqual(core.tr_info("ConnectionRefusedError: [Errno 111]"), "ConnectionRefusedError: [Errno 111]")
        self.assertEqual(core.tr_info(""), "")
        core.set_lang("en")
        self.assertEqual(core.tr_info("No pool API URL entered (sidebar)."), "No pool API URL entered (sidebar).")

    def test_every_new_text_has_all_languages(self):
        from i18n import _E
        for row in _E:
            self.assertEqual(len(row), 4, row[0])
            self.assertTrue(all(row), row[0])


class Luck(unittest.TestCase):
    def test_expected_and_received(self):
        try:
            from sentinel.monitor import Recorder
        except ImportError as e:   # monitor needs psutil
            self.skipTest(str(e))
        r = Recorder.__new__(Recorder)
        import threading
        r._lock, r._last_bal, r.error = threading.Lock(), {}, ""
        r._init_db()
        addr = "keryx:" + "a" * 60
        now = time.time()
        with r._conn() as c:   # 2 days of samples at 100 KRX/day
            c.executemany("INSERT INTO expect VALUES (?,?,?)",
                          [(now - 2 * 86400 + i * 300, __import__("sentinel.monitor", fromlist=["addr_key"]).addr_key(addr), 100.0)
                           for i in range(576)])
        exp, secs = r.expected_krx(addr, 7 * 86400)
        self.assertAlmostEqual(secs / 86400, 2, places=2)
        self.assertAlmostEqual(exp, 200, delta=1)
        self.assertIsNone(r.expected_krx("keryx:" + "b" * 60, 7 * 86400))
        r.record_expect(addr, 50.0)
        r.record_expect(addr, 60.0)   # within 5 minutes: ignored
        with r._conn() as c:
            n = c.execute("SELECT COUNT(*) FROM expect WHERE krx_day IN (50, 60)").fetchone()[0]
        self.assertEqual(n, 1)


if __name__ == "__main__":
    unittest.main()


class LazyTabsTest(unittest.TestCase):
    """Tabs render lazily: a name (variable, helper function, import) bound inside one tab must not be
    read in another tab or outside the tabs, or that tab crashes with UnboundLocalError when opened first."""

    SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)

    @staticmethod
    def _binds(node, skip=()):
        out = set()

        def visit(n):
            if n in skip:
                return
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                out.add(n.name)
                return
            if isinstance(n, (ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
                return
            if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)):
                out.add(n.id)
            if isinstance(n, (ast.Import, ast.ImportFrom)):
                out.update((a.asname or a.name).split(".")[0] for a in n.names)
            if isinstance(n, ast.ExceptHandler) and n.name:
                out.add(n.name)
            for c in ast.iter_child_nodes(n):
                visit(c)
        for c in (node.body if isinstance(node, ast.FunctionDef) else ast.iter_child_nodes(node)):
            visit(c)
        return out

    @classmethod
    def _loads(cls, node):
        out = set()

        def local(n):
            loc = set()
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
                a = n.args
                loc |= {x.arg for x in a.args + a.kwonlyargs + a.posonlyargs}
                loc |= {x.arg for x in (a.vararg, a.kwarg) if x}
            if isinstance(n, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
                for g in n.generators:
                    loc |= {x.id for x in ast.walk(g.target) if isinstance(x, ast.Name)}
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                loc |= {x.id for x in ast.walk(n) if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store)}
            return loc

        def visit(n, shadow):
            if isinstance(n, cls.SCOPES):
                shadow = shadow | local(n)
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id not in shadow:
                out.add((n.id, n.lineno))
            for c in ast.iter_child_nodes(n):
                visit(c, shadow)
        visit(node, frozenset())
        return out

    def problems(self, src):
        fn = next(n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.FunctionDef) and n.name == "_dashboard")
        blocks = [n for n in ast.walk(fn) if isinstance(n, ast.If) and isinstance(n.test, ast.Call)
                  and getattr(n.test.func, "id", "") == "_open"]
        self.assertGreater(len(blocks), 5)
        inside = set()
        for b in blocks:
            inside |= set(range(b.lineno, b.end_lineno + 1))
        outside = self._binds(fn, skip=set(blocks)) | {a.arg for a in fn.args.args}
        all_loads = self._loads(fn)
        probs = set()
        for b in blocks:
            own = self._binds(b) - outside
            for o in blocks:
                if o is not b:
                    probs |= {f"{n} (set in tab at line {b.lineno}, read at line {ln})"
                              for n, ln in self._loads(o) if n in own and n not in self._binds(o)}
            probs |= {f"{n} (set in tab at line {b.lineno}, read at line {ln} outside the tabs)"
                      for n, ln in all_loads if n in own and ln not in inside}
        return sorted(probs)

    def test_no_cross_tab_names(self):
        src = open(os.path.join(os.path.dirname(__file__), "..", "app.py"), encoding="utf-8").read()
        self.assertEqual(self.problems(src), [])

    def test_detects_the_old_bugs(self):
        bad = ("def _dashboard():\n"
               "    def _open(t): return True\n"
               + "".join(f"    if _open({i}):\n        pass\n" for i in range(4))
               + "    if _open(8):\n        def _nice(v): return v\n        prov = 1\n"
               "    if _open(9):\n        x = _nice(prov)\n")
        self.assertEqual(len(self.problems(bad)), 2)
