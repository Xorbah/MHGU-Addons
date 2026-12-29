"""Exercise the two guarded movement recoveries against recorded samples."""
from pathlib import Path
import os
import shlex
import shutil
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
from thicket_relock_build import bridge


class ThicketRecovery(unittest.TestCase):
    def test_replay_guards(self):
        cc = os.environ.get("CC")
        if cc:
            compiler = [cc] if Path(cc).is_file() else shlex.split(cc, posix=os.name != "nt")
        elif shutil.which("zig"):
            compiler = ["zig", "cc"]
        else:
            compiler = [next((c for c in ("cc", "clang", "gcc") if shutil.which(c)), "")]
        if not compiler[0]:
            self.skipTest("A C11 compiler or Zig is required")
        with tempfile.TemporaryDirectory() as tmp:
            # Use the same bridge transform as the paired module build.
            (Path(tmp) / "relock_bridge.h").write_text(
                bridge((HERE / "replica.h").read_text(encoding="utf8")), encoding="utf8")
            for policy in ("flight", "relock"):
                with self.subTest(policy=policy):
                    source = HERE / f"test_thicket_{policy}.c"
                    exe = Path(tmp) / (policy + (".exe" if os.name == "nt" else ""))
                    subprocess.run([*compiler, "-std=c11", "-O0", "-UNDEBUG", "-I", str(HERE),
                                    "-I", tmp, str(source), "-o", str(exe), "-lm"], check=True, cwd=tmp)
                    subprocess.run([str(exe)], check=True, cwd=tmp)


if __name__ == "__main__":
    unittest.main()
