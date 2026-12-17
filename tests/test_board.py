"""Offline checks for local discovery, permissions, messages and shutdown."""
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "thecrew" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import board


class BoardTests(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.home = Path(root.name).resolve()
        self.project = self.home / "sample project"
        self.project.mkdir()
        self.path = self.home / "board.md"

    def test_read_only_commands(self):
        claude = board.command("Fable", self.path)
        for flag in ["--restricted", "--safe-mode", "--strict-mcp-config"]:
            self.assertIn(flag, claude)
        for flag in ["--tools", "--allowedTools"]:
            self.assertEqual(claude[claude.index(flag) + 1], "Read,Glob,Grep")
        self.assertEqual(claude[claude.index("--permission-mode") + 1], "dontAsk")
        agy = board.command("Neon", self.path)
        self.assertIn("--sandbox", agy)
        settings = json.loads(agy[agy.index("--settings") + 1])
        self.assertTrue({"command(*)", "write_file(*)", "mcp(*)", "read_url(*)",
                         "execute_url(*)"}.issubset(settings["permissions"]["deny"]))

    def test_same_opening_and_independent_lookup(self):
        initial = []
        for name, peer in board.PEERS.items():
            with patch.object(board, "exchange", return_value=("", "No read", False)) as send:
                proc = SimpleNamespace(stdin=io.StringIO())
                board.turn(proc, name, self.path, "#1", {"Lead"}, True)
                self.assertEqual(send.call_count, 2)
                for call in send.call_args_list:
                    self.assertIn(str(self.home / "paths.txt"), call.args[-1])
                    self.assertNotIn("ask the Lead for it", call.args[-1])
                first = send.call_args_list[0].args[-1]
                initial.append(first.replace(name, "SELF").replace(peer, "PEER"))
        self.assertEqual(*initial)

    @unittest.skipUnless(shutil.which("git"), "Git is optional")
    def test_file_list_respects_git_ignores_and_handles_new_files(self):
        subprocess.run(["git", "init", "-q"], cwd=self.project, check=True)
        previous = Path.cwd()
        self.addCleanup(os.chdir, previous)
        os.chdir(self.project)
        Path(".gitignore").write_text("private/\n")
        Path("private").mkdir()
        Path("private/data.txt").touch()
        Path("file with spaces.py").write_text("contents stay out of the index")
        Path("link").symlink_to("file with spaces.py")
        Path(".env").touch()
        Path("private.key").touch()
        board.refresh_paths(self.path)
        index = self.home / "paths.txt"
        self.assertEqual(index.read_text().splitlines(), [".gitignore", "file with spaces.py"])
        Path("new.py").touch()
        board.refresh_paths(self.path)
        self.assertIn("new.py", index.read_text().splitlines())

    def test_live_board_with_two_local_stand_ins(self):
        # The child process can only find our two stand-ins on PATH.
        tools = self.home / "tools"
        tools.mkdir()
        for name in ("claude", "agy"):
            script = tools / name
            script.write_text('#!/bin/sh\nexec "$PYTHON" -B "$STUB" "$0"\n')
            script.chmod(0o700)
        stub = self.home / "stub.py"
        stub.write_text(STUB)
        env = dict(PATH=str(tools), HOME=str(self.home), PYTHON=sys.executable, STUB=str(stub))
        cmd = [sys.executable, "-B", str(SCRIPTS / "board.py")]
        (self.project / "unlisted.py").touch()
        log = self.home / "events"
        with log.open("w") as output:
            job = subprocess.Popen(cmd + ["start", "Sample"], cwd=self.project, env=env,
                                   stdin=subprocess.PIPE, stdout=output, text=True)
            try:
                job.stdin.write("Investigate independently.\n")
                job.stdin.close()
                self.wait_for(lambda: "Both" in log.read_text())
                path = Path(log.read_text().splitlines()[0])
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
                self.assertEqual(path.parent.stat().st_mode & 0o777, 0o700)
                self.assertIn("unlisted.py", path.with_name("paths.txt").read_text())
                self.wait_for(lambda: log.read_text().count("BOARD ") >= 4)
                posts = board.POST.findall(path.read_text())
                self.assertIn(("Fable", "Neon"), [p[1:] for p in posts])
                self.assertIn(("Neon", "Fable"), [p[1:] for p in posts])
                (self.project / "added.py").touch()
                subprocess.run(cmd + ["post", path, "--reply-to", "2"], input="Recheck.",
                               cwd=self.project, env=env, text=True, check=True, capture_output=True)
                self.assertIn("added.py", path.with_name("paths.txt").read_text())
                self.wait_for(lambda: log.read_text().count("BOARD ") >= 5)
                subprocess.run(cmd + ["stop", path], cwd=self.project, env=env,
                               check=True, capture_output=True)
                self.assertEqual(job.wait(timeout=12), 0)
                self.assertEqual(list(path.parent.iterdir()), [path])
                self.assertTrue(path.read_text().strip().endswith(board.CLOSED))
            finally:
                if job.poll() is None:
                    job.terminate()
                    job.wait(timeout=20)

    def wait_for(self, condition):
        deadline = time.monotonic() + 12
        while not condition():
            if time.monotonic() >= deadline:
                self.fail("Timed out waiting for a board event")
            time.sleep(0.05)


STUB = """
from pathlib import Path
import json, sys
for line in sys.stdin:
    message = json.loads(line)["message"]["content"]
    path = message.split("read the shared board at ", 1)[1].splitlines()[0]
    if Path(sys.argv[1]).name == "claude":
        read = {"type": "user", "tool_use_result": {"file": {"filePath": path}}}
        result = {"type": "result", "result": "Reviewed."}
    else:
        read = {"event": "step_update", "step_update": {"state": "DONE", "tool_name": "read_file",
                "tool_info": {"parameters": {"Path": path}}}}
        result = {"event": "result", "result": {"response": "Reviewed."}}
    print(json.dumps(read), flush=True)
    print(json.dumps(result), flush=True)
"""
