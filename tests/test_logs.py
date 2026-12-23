"""The logs of the running node and miner are found without any setup, also after an update into a new folder.
Run from the repository root:  python -m unittest discover -s tests -v"""
import os
import sys
import tempfile
import time
import unittest
from types import SimpleNamespace
from unittest import mock

os.environ.setdefault("KERYX_HOME", tempfile.mkdtemp(prefix="sentinel-logs-test-"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sentinel import sources  # noqa: E402


def denied():
    raise sources.psutil.AccessDenied()


class Logs(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        for p in (mock.patch.object(sources, "node_log_file", None), mock.patch.object(sources, "miner_log_file", None),
                  mock.patch.dict(os.environ, {"KERYX_NODE_LOG": "", "KERYX_MINER_LOG": ""})):
            p.start()
            self.addCleanup(p.stop)

    def log(self, folder, name="keryx.log", age=0.0):
        path = os.path.join(self.dir, *folder.split("/"), name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, "w").close()
        os.utime(path, (time.time() - age,) * 2)
        return path

    def program(self, name, folder, *args, hidden=False):
        home = os.path.join(self.dir, *folder.split("/"))
        return SimpleNamespace(info={"name": name}, exe=lambda: os.path.join(home, name), cwd=denied if hidden else lambda: home,
                               cmdline=denied if hidden else lambda: [name, *args])

    def refresh(self, *programs):
        with mock.patch.object(sources.psutil, "process_iter", return_value=list(programs)):
            sources.refresh_logs(force=True)
        return sources.node_log_file, sources.miner_log_file

    def test_both_spellings_of_the_log_folder(self):
        log = self.log("logs")
        os.makedirs(os.path.join(self.dir, "node"))
        for args in (["--logdir", os.path.dirname(log)], ["--logdir=" + os.path.dirname(log)], ["--logdir", os.path.join("..", "logs")]):
            sources.node_log_file = None
            found = self.refresh(self.program("keryxd.exe", "node", *args))[0]
            self.assertTrue(found and os.path.samefile(found, log), args)

    def test_node_with_only_a_data_folder(self):
        log = self.log("data/keryx-mainnet/logs")
        self.assertEqual(self.refresh(self.program("keryxd", "node", "--appdir", os.path.join(self.dir, "data")))[0], log)

    def test_windows_short_folder_names(self):
        log = self.log("RUNNER~1/logs")        # "~" stands for the home folder only at the start
        self.assertEqual(self.refresh(self.program("keryxd.exe", "node", "--logdir", os.path.dirname(log)))[0], log)

    def test_node_started_as_administrator(self):
        log = self.log("node")
        self.assertEqual(self.refresh(self.program("keryxd.exe", "node", hidden=True))[0], log)

    def test_miner_in_its_own_folder(self):
        log = self.log("miner", "keryx-miner.log")
        self.assertEqual(self.refresh(self.program("keryx-miner.exe", "miner")), (None, log))

    def test_update_into_a_new_folder_beats_an_old_variable(self):
        old = self.log("v1.6.9")
        with mock.patch.dict(os.environ, {"KERYX_NODE_LOG": old}):
            self.assertEqual(self.refresh()[0], old)
            os.utime(old, (time.time() - 3600,) * 2)
            new = self.log("v1.7.0")
            self.assertEqual(self.refresh(self.program("keryxd.exe", "v1.7.0", "--logdir", os.path.dirname(new)))[0], new)

    def test_two_miners_do_not_take_turns(self):
        a, b = (self.log(d, "keryx-miner.log", age) for d, age in (("a", 20), ("b", 1)))
        one, two = self.program("keryx-miner", "a"), self.program("keryx-miner", "b")
        self.assertEqual(self.refresh(one, two)[1], a)
        self.assertEqual(self.refresh(two, one)[1], a)

    def test_stopped_programs_keep_their_last_log(self):
        log = self.log("node", age=9000)
        sources.node_log_file = log
        self.assertEqual(self.refresh()[0], log)


if __name__ == "__main__":
    unittest.main()
