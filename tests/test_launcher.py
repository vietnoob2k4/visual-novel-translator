"""Exercise bootstrap branches without installing anything on the test machine."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


LAUNCHER = Path(__file__).resolve().parents[1] / "run.sh"
STUB = '''#!/usr/bin/python3
import json, os, pathlib, sys
command = pathlib.Path(sys.argv[0]).name
args = sys.argv[1:]
state = pathlib.Path(os.environ["BOOT_STATE"])
with open(os.environ["BOOT_LOG"], "a") as log:
    log.write(json.dumps([command, *args]) + "\\n")
if command == "id":
    print(os.environ.get("BOOT_UID", "1000"))
elif command == "uname":
    print(os.environ.get("BOOT_OS", "Linux"))
elif command == "sudo":
    os.execvp(args[0], args)
elif command in ("apt-get", "dnf", "pacman"):
    if os.environ.get("BOOT_INSTALL_FAIL") == "1":
        sys.exit(1)
    if args[0] != "update":
        state.write_text("ready")
elif command == "python3":
    if args[0] == "-c":
        if "sys.version_info" in args[1]:
            sys.exit(0 if state.exists() or os.environ.get("BOOT_PYTHON", "1") == "1" else 1)
        if "import tkinter" in args[1]:
            ready = state.exists() or os.environ.get("BOOT_TK", "1") == "1"
            sys.exit(0 if ready and os.environ.get("BOOT_BROKEN_TK") != "1" else 1)
    print("APP_STARTED: " + args[0])
'''


@unittest.skipUnless(os.name == "posix" and Path("/usr/bin/python3").exists(), "POSIX shell required")
class LauncherTests(unittest.TestCase):
    def run_launcher(self, manager="apt-get", sudo=True, **overrides):
        with tempfile.TemporaryDirectory(prefix="vn bootstrap ") as directory:
            folder = Path(directory)
            commands = folder / "bin"
            commands.mkdir()
            stub = folder / "stub"
            stub.write_text(STUB)
            stub.chmod(0o755)
            names = ["python3", "id", "uname"]
            if manager:
                names.append(manager)
            if sudo:
                names.append("sudo")
            for name in names:
                (commands / name).symlink_to(stub)
            (commands / "dirname").symlink_to(shutil.which("dirname"))
            env = dict(os.environ, PATH=str(commands), BOOT_STATE=str(folder / "state"), BOOT_LOG=str(folder / "log"))
            env.pop("PYTHON_BIN", None)
            env.update(overrides)
            result = subprocess.run(["/bin/sh", str(LAUNCHER)], cwd=folder, env=env, capture_output=True, text=True, timeout=10)
            calls = [json.loads(line) for line in (folder / "log").read_text().splitlines()] if (folder / "log").exists() else []
            return result, calls

    def test_ready_runtime_does_not_install(self):
        result, calls = self.run_launcher()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(str(LAUNCHER.with_name("main.py")), result.stdout)
        self.assertFalse(any(call[0] in ("apt-get", "sudo") for call in calls))

    def test_missing_tk_installs_only_tk_with_sudo(self):
        result, calls = self.run_launcher(BOOT_TK="0")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(["sudo", "apt-get", "update"], calls)
        self.assertIn(["apt-get", "install", "-y", "--no-install-recommends", "python3-tk"], calls)
        self.assertIn("APP_STARTED", result.stdout)

    def test_old_python_installs_python_and_tk(self):
        result, calls = self.run_launcher(BOOT_PYTHON="0", BOOT_TK="0", BOOT_UID="0")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(["apt-get", "install", "-y", "--no-install-recommends", "python3", "python3-tk"], calls)
        self.assertFalse(any(call[0] == "sudo" for call in calls))

    def test_other_package_managers(self):
        for manager, expected in (("dnf", ["dnf", "install", "-y", "python3-tkinter"]),
                                  ("pacman", ["pacman", "-S", "--needed", "--noconfirm", "tk"])):
            with self.subTest(manager=manager):
                result, calls = self.run_launcher(manager=manager, BOOT_TK="0")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(expected, calls)

    def test_failed_install_does_not_launch(self):
        result, calls = self.run_launcher(BOOT_TK="0", BOOT_INSTALL_FAIL="1")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Không cài được", result.stderr)
        self.assertNotIn("APP_STARTED", result.stdout)
        self.assertNotIn(["apt-get", "install", "-y", "--no-install-recommends", "python3-tk"], calls)

    def test_recheck_catches_incompatible_custom_runtime(self):
        result, _calls = self.run_launcher(BOOT_TK="0", BOOT_BROKEN_TK="1")
        self.assertEqual(result.returncode, 1)
        self.assertIn("vẫn không dùng được", result.stderr)
        self.assertNotIn("APP_STARTED", result.stdout)

    def test_no_sudo_no_manager_and_unsupported_os(self):
        for options, expected in (({"sudo": False}, "không tìm thấy sudo"),
                                  ({"manager": None}, "Chưa hỗ trợ"),
                                  ({"BOOT_OS": "Darwin"}, "Trên macOS")):
            with self.subTest(options=options):
                result, _calls = self.run_launcher(BOOT_TK="0", **options)
                self.assertEqual(result.returncode, 1)
                self.assertIn(expected, result.stderr)
                self.assertNotIn("APP_STARTED", result.stdout)

    def test_missing_custom_python_does_not_install_unrelated_runtime(self):
        result, calls = self.run_launcher(PYTHON_BIN="/missing/custom/python")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Bỏ PYTHON_BIN", result.stderr)
        self.assertFalse(any(call[0] in ("apt-get", "sudo") for call in calls))
