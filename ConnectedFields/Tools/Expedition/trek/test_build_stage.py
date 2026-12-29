"""Asset-free controls for build_stage.py, using tiny synthetic byte streams."""
from hashlib import sha256
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import build_stage as stage


def pins(content):
    return {name: sha256(data).hexdigest() for name, data in content.items()}


class StageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.src, self.out = self.root / "original", self.root / "new"
        self.before = {name: name.encode("ascii") for name in stage.CEDAR}
        self.after = {**self.before, stage.SCENE: b"scene", stage.FLOOR: b"floor"}
        for name, data in self.before.items():
            path = self.src / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        self.calls = []
        self.break_art = False

        def producer(rel, create):
            def run(*args):
                expected = (self.src / rel,)
                if rel == stage.SCENE:
                    expected += (self.src / stage.FLOOR,)
                self.assertEqual(args[:-1], expected)
                self.calls.append((rel, create))
                output = args[-1]
                if create:
                    output.parent.mkdir(parents=True, exist_ok=True)
                    output.write_bytes(self.after[rel])
                    if rel == stage.SCENE and self.break_art:
                        output.write_bytes(b"truncated")
                else:
                    self.assertEqual(output.read_bytes(), self.after[rel])
                return {"archive": pins(self.after)[rel]}
            return run

        def module(rel):
            return SimpleNamespace(build=producer(rel, True), verify=producer(rel, False))

        controls = (patch.multiple(stage, CEDAR=pins(self.before), TREK13=pins(self.after)),
                    patch.dict(sys.modules, trek_collision=module(stage.FLOOR),
                               trek_scenery=module(stage.SCENE)))
        for control in controls:
            control.start()
            self.addCleanup(control.stop)

    def test_build_and_verify(self):
        result = stage.build(self.src, self.out)
        self.assertEqual(result["stage"], pins(self.after))
        self.assertEqual(result["source"], pins(self.before))
        self.assertEqual(len(result["preserved"]), 3)
        self.assertEqual(result, stage.verify(self.src, self.out))
        self.assertEqual(self.calls, [(rel, create) for create in (True, False)
                                      for rel in (stage.FLOOR, stage.SCENE)])
        self.assertEqual(set(self.root.iterdir()), {self.src, self.out})

    def test_source_mutation_stops_before_conversion(self):
        for name in self.before:
            with self.subTest(name=name):
                (self.src / name).write_bytes(b"changed")
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    stage.build(self.src, self.out)
                (self.src / name).write_bytes(self.before[name])
        self.assertEqual(self.calls, [])
        self.assertFalse(self.out.exists())

    def test_extra_empty_folder_and_wrong_path(self):
        extra = self.src / "extra"
        extra.mkdir()
        with self.assertRaisesRegex(ValueError, "Unexpected stage entry"):
            stage.build(self.src, self.out)
        extra.rmdir()
        (self.src / stage.SCENE).rename(self.src / "a01.arc")
        with self.assertRaisesRegex(ValueError, "Unexpected stage entry"):
            stage.build(self.src, self.out)
        self.assertEqual(self.calls, [])

    def test_linked_file(self):
        path = self.src / stage.FLOOR
        target = self.root / "outside"
        path.rename(target)
        try:
            path.symlink_to(target)
        except (NotImplementedError, OSError):
            self.skipTest("Creating symbolic links is unavailable")
        with self.assertRaisesRegex(ValueError, "Linked stage entry"):
            stage.build(self.src, self.out)
        self.assertEqual(self.calls, [])

    def test_no_in_place_nested_or_existing_output(self):
        self.out.mkdir()
        for output in (self.src, self.out):
            with self.assertRaises(FileExistsError):
                stage.build(self.src, output)
        with self.assertRaisesRegex(ValueError, "disjoint"):
            stage.build(self.src, self.src / "inside")
        with self.assertRaisesRegex(ValueError, "disjoint"):
            stage.verify(self.src, self.root)
        self.assertEqual(self.calls, [])
        self.assertEqual(list(self.out.iterdir()), [])

    def test_partial_output_never_published(self):
        self.break_art = True
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            stage.build(self.src, self.out)
        self.assertEqual(list(self.root.iterdir()), [self.src])
        self.assertEqual(stage.check(self.src, stage.CEDAR), pins(self.before))

    def test_read_only_rejects_missing_or_changed_files(self):
        stage.build(self.src, self.out)
        self.calls.clear()
        for name, data in self.after.items():
            path = self.out / name
            with self.subTest(name=name):
                path.unlink()
                with self.assertRaisesRegex(ValueError, "Missing stage files"):
                    stage.verify(self.src, self.out)
                self.assertFalse(path.exists())
                path.write_bytes(b"bad")
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    stage.verify(self.src, self.out)
                self.assertEqual(path.read_bytes(), b"bad")
                path.write_bytes(data)
        self.assertEqual(self.calls, [])


if __name__ == "__main__":
    unittest.main()
