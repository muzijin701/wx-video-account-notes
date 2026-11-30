from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from runtime import platform
from runtime.platform import detect_platform, find_uv

SKILL_ROOT = Path(platform.__file__).resolve().parents[1]


class UvTests(unittest.TestCase):
    def test_system_version_selection_and_private_fallback(self):
        info = detect_platform("Linux", "x86_64")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            private = root / "uv/uv"
            private.parent.mkdir()
            private.touch()
            for version, status, expected in (("uv 0.13.3", 0, "/system/uv"), ("uv 0.11.25", 0, "/system/uv"),
                                               ("uv 0.1.0", 0, str(private)), ("uv 0.13.3", 1, str(private)),
                                               ("uv 0.13.3-beta", 0, str(private)), ("garbage", 0, str(private))):
                def run(args, **kwargs):
                    return SimpleNamespace(stdout=version if args[0] == "/system/uv" else "uv 0.11.25", returncode=status if args[0] == "/system/uv" else 0)
                with patch("runtime.platform.shutil.which", return_value="/system/uv"), patch("runtime.platform.subprocess.run", side_effect=run):
                    self.assertEqual(find_uv(root, info), Path(expected))

    @unittest.skipUnless(os.name == "posix", "POSIX launcher")
    def test_shell_prefers_system_and_reuses_private_for_missing_old_or_broken_system(self):
        scripts = SKILL_ROOT / "scripts"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            (root / "scripts").mkdir()
            (root / "bin").mkdir()
            shutil.copyfile(scripts / "common.sh", root / "scripts/common.sh")
            runner = root / "scripts/check.sh"
            runner.write_text('. "$(dirname "$0")/common.sh"\nensure_uv\nprintf "%s\\n" "$uv_command"\n')
            platform = "macos-x64" if os.uname().sysname == "Darwin" else "linux-x64"
            private = root / ".runtime" / platform / "uv/uv"
            private.parent.mkdir(parents=True)
            private.write_text('#!/bin/sh\necho "uv 0.11.25"\n')
            private.chmod(0o755)
            system = root / "bin/uv"
            for version, status in (("0.13.3", 0), ("0.1.0", 0), ("0.13.3", 1), (None, 0)):
                if version:
                    system.write_text(f'#!/bin/sh\necho "uv {version}"\nexit {status}\n')
                    system.chmod(0o755)
                else:
                    system.unlink()
                result = subprocess.run(["/bin/sh", str(runner)], env={**os.environ, "PATH": f"{root / 'bin'}:/usr/bin:/bin"}, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.strip(), str(system if version == "0.13.3" and status == 0 else private))

    @unittest.skipUnless(os.name == "nt", "Windows launcher")
    def test_powershell_prefers_system_and_falls_back_without_overwriting_it(self):
        common = SKILL_ROOT / "scripts/common.ps1"
        powershell = shutil.which("pwsh") or shutil.which("powershell")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            system = root / "uv.cmd"
            private = root / "private/uv/uv.exe"
            private.parent.mkdir(parents=True)
            private.touch()
            for version, expected in (("0.13.3", system), ("0.1.0", private)):
                system.write_text(f'@echo off\necho uv {version}\n')
                script = (f". '{common}'; function Get-RuntimeRoot {{ '{root / 'private'}' }}; "
                          "function Get-CommandVersionText([string]$FilePath) { if ($FilePath.EndsWith('uv.exe')) { 'uv 0.11.25' } else { & $FilePath --version } }; "
                          "Ensure-Uv")
                result = subprocess.run([powershell, "-NoProfile", "-Command", script], env={**os.environ, "PATH": str(root) + os.pathsep + os.environ["SystemRoot"] + "\\System32"}, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(Path(result.stdout.strip()).resolve(), expected.resolve())
                self.assertIn(version, system.read_text())

    def test_python_provisioning_uses_the_selected_uv_storage(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            scripts = root / "scripts"
            scripts.mkdir()
            fake_uv = root / "fake_uv.py"
            fake_uv.write_text(
                "import os, sys\nfrom pathlib import Path\n"
                "args = sys.argv[1:]\nstorage = Path(os.environ['UV_PYTHON_INSTALL_DIR'])\n"
                "assert 'cpython@3.13' in args\n"
                "assert storage == Path(os.environ['EXPECTED_PYTHON_STORAGE'])\n"
                "installed = storage / 'installed'\n"
                "if args[:2] == ['python', 'install']:\n"
                "    assert '--no-bin' in args\n"
                "    assert os.name != 'nt' or '--no-registry' in args\n"
                "    storage.mkdir(parents=True, exist_ok=True)\n    installed.touch()\n"
                "else:\n"
                "    assert args[:2] == ['python', 'find'] and '--no-python-downloads' in args\n"
                "    assert ('--managed-python' in args) == (os.environ['PRIVATE_UV'] == '1')\n"
                "    if not installed.exists() and os.environ['PYTHON_PREINSTALLED'] == '0':\n"
                "        sys.exit(1)\n"
                "    print(storage / 'cpython-3.13.14' / 'python')\n",
                encoding="utf-8",
            )
            if os.name == "nt":
                shutil.copyfile(SKILL_ROOT / "scripts/common.ps1", scripts / "common.ps1")
                runner = scripts / "prepare.ps1"
                runner.write_text("param([string]$Uv)\n. (Join-Path $PSScriptRoot 'common.ps1')\n"
                                  "Initialize-PythonEnvironment $Uv\nWrite-Output $env:UV_PYTHON\n")
                command = [shutil.which("pwsh") or shutil.which("powershell"), "-NoProfile", "-File", str(runner)]
                launcher = f'@echo off\n"{sys.executable}" "{fake_uv}" %*\n'
                uv_name = "uv.cmd"
            else:
                shutil.copyfile(SKILL_ROOT / "scripts/common.sh", scripts / "common.sh")
                runner = scripts / "prepare.sh"
                runner.write_text('. "$(dirname "$0")/common.sh"\nuv_command=$1\n'
                                  'initialize_python_environment\nprintf "%s\\n" "$UV_PYTHON"\n')
                command = ["/bin/sh", str(runner)]
                launcher = f"#!/bin/sh\nexec {shlex.quote(sys.executable)} {shlex.quote(str(fake_uv))} \"$@\"\n"
                uv_name = "uv"

            runtime = root / ".runtime" / detect_platform().id
            for is_private, uv_dir in ((False, root / "bin"), (True, runtime / "uv")):
                uv_dir.mkdir(parents=True)
                uv = uv_dir / uv_name
                uv.write_text(launcher)
                uv.chmod(0o700)
                shared = root / "shared"
                expected = runtime / "python" if is_private else shared
                for preinstalled in (True, False):
                    with self.subTest(private=is_private, preinstalled=preinstalled):
                        env = {**os.environ, "UV_PYTHON_INSTALL_DIR": str(shared),
                               "EXPECTED_PYTHON_STORAGE": str(expected), "PRIVATE_UV": str(int(is_private)),
                               "PYTHON_PREINSTALLED": str(int(preinstalled))}
                        result = subprocess.run([*command, str(uv)], env=env, capture_output=True, text=True)
                        self.assertEqual(result.returncode, 0, result.stderr)
                        self.assertEqual(Path(result.stdout.strip()), expected / "cpython-3.13.14/python")
                        self.assertEqual((expected / "installed").exists(), not preinstalled)


if __name__ == "__main__":
    unittest.main()
