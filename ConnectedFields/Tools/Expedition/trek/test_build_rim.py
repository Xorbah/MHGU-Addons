"""Asset-free CLI and integration checks for the Trek 13 to Trek 15 builder."""
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import build_rim as rim
import build_stage


def pins(items):
    return {key: sha256(body).hexdigest() for key, body in items.items()}


class RimTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.src, self.dst = self.home / "before", self.home / "after"
        self.tools = self.home / "converter"
        self.tools.mkdir()
        for file in ("arcpack.py", "sbc.py", "mod.py"):
            (self.tools / file).touch()
        self.old = {name: name.encode("ascii") for name in rim.TREK13}
        self.new = {**self.old, rim.FLOOR: b"new floor", rim.SCENE: b"new scene"}
        for name, data in self.old.items():
            path = self.src / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        self.before, self.after = pins(self.old), pins(self.new)
        self.calls = []
        self.fault = None

        def converter(name, creating):
            def run(*args):
                inputs = (self.src / name,)
                if name == rim.SCENE:
                    inputs += (self.src / rim.FLOOR,)
                self.assertEqual(args[:-1], inputs)
                self.calls.append((name, creating))
                path = args[-1]
                if creating:
                    self.assertFalse(self.dst.exists())
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(self.new[name])
                else:
                    self.assertEqual(path.read_bytes(), self.new[name])
                result = dict(source=self.before[name], archive=self.after[name], geometry=rim.GEOMETRY)
                if name == rim.SCENE and self.fault:
                    self.fault(path, result)
                return result
            return run

        def producer(name):
            return SimpleNamespace(build=converter(name, True), verify=converter(name, False))

        for layer in (patch.multiple(rim, TREK13=self.before, TREK15=self.after),
                      patch.dict(sys.modules, rim_collision=producer(rim.FLOOR),
                                 rim_scenery=producer(rim.SCENE))):
            layer.start()
            self.addCleanup(layer.stop)

    def cli(self, *options):
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            rim.main(["--source", str(self.src), "--output", str(self.dst),
                      "--tools", str(self.tools), *options])
        return json.loads(stdout.getvalue())

    def snapshot(self):
        return {p.relative_to(self.home): (p.stat().st_size, p.stat().st_mtime_ns, p.read_bytes())
                for p in self.home.rglob("*") if p.is_file()}

    def test_wedge_preserves_both_inputs_and_the_three_quests(self):
        rim.build(self.src, self.dst)
        final = self.home / "final"
        finished = {**self.new, rim.SCENE: b"surface detail"}

        def run(scene, floor, target):
            self.assertEqual(scene, self.dst / rim.SCENE)
            self.assertEqual(floor, self.dst / rim.FLOOR)
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(finished[rim.SCENE])
            return dict(source=self.after[rim.SCENE], collision=self.after[rim.FLOOR],
                        archive=pins(finished)[rim.SCENE])

        module = SimpleNamespace(build=run, verify=run)
        with patch.dict(sys.modules, wedge_scenery=module), patch.object(rim, "TREK16", pins(finished)):
            report = rim.build(self.dst, final, wedge=True)
            self.assertEqual(report, rim.verify(self.dst, final, wedge=True))
            self.assertEqual(report["changed"], [rim.SCENE])
            self.assertEqual({k: (final/k).read_bytes() for k in finished}, finished)
            self.assertEqual({k: (self.dst/k).read_bytes() for k in self.new}, self.new)
            with self.assertRaises(FileExistsError):
                rim.build(self.dst, final, wedge=True)
            (final/rim.FLOOR).write_bytes(b"bad")
            with self.assertRaises(ValueError):
                rim.verify(self.dst, final, wedge=True)

    def test_bank_sources_and_output_pair_remain_coupled(self):
        def output(name, *paths):
            self.assertEqual(paths[0], self.src / name)
            if name == rim.SCENE:
                self.assertEqual(paths[1], self.src / rim.FLOOR)
            target = paths[-1]
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(self.new[name])
            return dict(source=self.before[name], archive=self.after[name],
                        geometry=rim.BANK_GEOMETRY)

        def module(name):
            def run(*args):
                return output(name, *args)
            return SimpleNamespace(build=run, verify=run)

        with patch.dict(sys.modules, bank_collision=module(rim.FLOOR), bank_scenery=module(rim.SCENE)), \
             patch.multiple(rim, TREK16=self.before, TREK17=self.after):
            with self.assertRaises(ValueError):
                rim.build(self.src, self.dst, wedge=True, bank=True)
            report = rim.build(self.src, self.dst, bank=True)
            self.assertEqual(report, rim.verify(self.src, self.dst, bank=True))
            self.assertEqual(report["changed"], [rim.FLOOR, rim.SCENE])
            self.assertEqual({k:(self.src/k).read_bytes() for k in self.old}, self.old)
            (self.dst/rim.SCENE).write_bytes(b"wrong stage")
            with self.assertRaises(ValueError):
                rim.verify(self.src, self.dst, bank=True)

    def test_cli_build_and_read_only_verify(self):
        baseline = build_stage.TREK13.copy()
        report = self.cli()
        self.assertEqual(report["source"], self.before)
        self.assertEqual(report["stage"], self.after)
        self.assertEqual(report["preserved"], sorted(rim.QUESTS))
        self.assertEqual(report["changed"], [rim.FLOOR, rim.SCENE])
        for name in rim.QUESTS:
            self.assertFalse((self.src / name).samefile(self.dst / name))
        snapshot = self.snapshot()
        self.assertEqual(self.cli("--verify-only"), report)
        self.assertEqual(self.snapshot(), snapshot)
        self.assertEqual(self.calls, [(name, flag) for flag in (True, False)
                                      for name in (rim.FLOOR, rim.SCENE)])
        self.assertEqual(build_stage.TREK13, baseline)

    def test_reject_modified_source_before_conversion(self):
        for name, original in self.old.items():
            with self.subTest(name=name):
                path = self.src / name
                path.write_bytes(b"wrong")
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    self.cli()
                path.write_bytes(original)
        self.assertFalse(self.calls)
        self.assertFalse(self.dst.exists())

    def test_verify_rejects_tampering_without_repair(self):
        self.cli()
        self.calls.clear()
        for name, data in self.new.items():
            with self.subTest(name=name):
                path = self.dst / name
                path.unlink()
                with self.assertRaisesRegex(ValueError, "Missing"):
                    self.cli("--verify-only")
                self.assertFalse(path.exists())
                path.write_bytes(b"wrong")
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    self.cli("--verify-only")
                self.assertEqual(path.read_bytes(), b"wrong")
                path.write_bytes(data)
        (self.dst / "unexpected").mkdir()
        with self.assertRaisesRegex(ValueError, "Unexpected stage entry"):
            self.cli("--verify-only")
        self.assertFalse(self.calls)

    def test_partial_or_unrelated_output_never_published(self):
        faults = {
            "wrong geometry": lambda p, r: r.update(geometry="wrong"),
            "wrong source": lambda p, r: r.update(source="wrong"),
            "wrong digest": lambda p, r: r.update(archive="wrong"),
            "wrong bytes": lambda p, r: p.write_bytes(b"truncated"),
            "extra file": lambda p, r: (p.parent / "extra").touch(),
            "nonfinite report": lambda p, r: r.update(detail=float("nan")),
        }
        for label, fault in faults.items():
            with self.subTest(fault=label):
                self.fault = fault
                with self.assertRaises(ValueError):
                    self.cli()
                self.assertEqual(set(self.home.iterdir()), {self.src, self.tools})
                self.assertEqual(rim.check(self.src, self.before), self.before)

    def test_existing_nested_or_missing_paths(self):
        with self.assertRaises(FileExistsError):
            rim.build(self.src, self.src)
        with self.assertRaisesRegex(ValueError, "disjoint"):
            rim.build(self.src, self.src / "nested")
        with self.assertRaisesRegex(ValueError, "disjoint"):
            rim.verify(self.src, self.home)
        with self.assertRaises(FileNotFoundError):
            self.cli("--verify-only")
        self.dst.mkdir()
        with self.assertRaises(FileExistsError):
            self.cli()
        self.assertFalse(self.calls)

    def test_wrong_tools_before_conversion(self):
        (self.tools / "sbc.py").unlink()
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            self.cli()
        self.assertFalse(self.dst.exists())
        self.assertFalse(self.calls)

    def test_redirected_source_entry(self):
        path = self.src / rim.FLOOR
        other = self.home / "other"
        path.rename(other)
        try:
            path.symlink_to(other)
        except (NotImplementedError, OSError):
            self.skipTest("Creating symbolic links is unavailable")
        with self.assertRaisesRegex(ValueError, "Linked stage entry"):
            self.cli()
        self.assertFalse(self.calls)

    def test_refuse_output_created_during_conversion(self):
        def race(path, result):
            self.dst.mkdir()
            (self.dst / "keep").write_bytes(b"keep")
        self.fault = race
        with self.assertRaises(FileExistsError):
            self.cli()
        self.assertEqual((self.dst / "keep").read_bytes(), b"keep")
        self.assertEqual(set(self.home.iterdir()), {self.src, self.tools, self.dst})


if __name__ == "__main__":
    unittest.main()
