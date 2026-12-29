"""Launcher history checks using the distributed manifests and in-memory edits."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import patch

import verify_hazel_package as hazel
import verify_birch_package as birch
import verify_alder_package as alder
import verify_larch_package as larch
import verify_thicket_package as thicket
import verify_meadow_package as meadow


class HazelLauncher(TestCase):
    def setUp(self):
        self.old = hazel.load(hazel.BIRCH)
        self.previous = birch.LAUNCH.read_bytes()
        successor = birch.BASE/'Elm/Installed.json'
        if successor.exists():
            from verify_elm_package import replacement
            self.previous = replacement(self.previous,birch.load(successor)['builds'],reverse=True)
        successor = birch.BASE/'Cedar/Installed.json'
        if successor.exists():
            from verify_cedar_package import replacement
            self.previous = replacement(self.previous,birch.load(successor)['builds'],reverse=True)
        if hazel.INSTALLED.exists():
            active = birch.load(hazel.INSTALLED)['builds']
            self.previous = hazel.replacement(self.previous,active,reverse=True)
        self.assertEqual(sha256(self.previous).hexdigest(),self.old['launcher'])
        self.builds = deepcopy(self.old['builds'])
        old = self.builds['sync']['module']
        self.builds['sync']['module'] = dict(
            folder=hazel.FOLDER,source=hazel.SOURCES,
            headers={k:sha256(k.encode()).hexdigest() for k in hazel.HEADERS},
            original=old['dll'],dll=sha256(b'paired test output').hexdigest(),
            stream=old['stream'],extension=old['extension'])
        self.active = hazel.replacement(self.previous,self.builds)

    def check(self,source,installed,builds):
        # Simulate both launcher states even if the checkout has already
        # switched. Never write a launcher, prior snapshot or manifest.
        launch = SimpleNamespace(parent=birch.LAUNCH.parent,read_bytes=lambda:source)
        load = birch.load
        exists = Path.exists
        record = dict(previous=self.old['launcher'],builds=self.builds,
                      launcher=sha256(self.active).hexdigest())
        def read(path):
            return record if path==hazel.INSTALLED else load(path)
        def present(path):
            if path==hazel.BASE/'Cedar/Installed.json':
                return False
            return installed if path==hazel.INSTALLED else exists(path)
        def digest(path):
            self.assertIn(path.name,hazel.HEADERS)
            return sha256(path.name.encode()).hexdigest()
        with patch.object(Path,'exists',present), patch.object(hazel,'load',read), patch.object(birch,'load',read), \
             patch.object(alder,'load',read), patch.object(larch,'load',read), patch.object(thicket,'load',read), patch.object(hazel,'file_hash',digest):
            self.assertEqual(hazel.verify_launch(builds,launch=launch),installed)
            self.assertTrue(birch.verify_launch(self.old['builds'],launch=launch))
            self.assertTrue(larch.verify_launch(load(alder.LARCH)['builds'],launch=launch))

    def test_exact_two_edits_and_history(self):
        prev = self.old['builds']['sync']['module']
        new = self.builds['sync']['module']
        expected = self.previous.replace(b'birch-paired-sync',hazel.FOLDER.encode())
        expected = expected.replace(prev['dll'].upper().encode(),new['dll'].upper().encode())
        self.assertEqual(self.active,expected)
        self.assertEqual(hazel.replacement(self.active,self.builds,reverse=True),self.previous)
        self.check(self.previous,False,self.builds)
        self.check(self.active,True,self.builds)

    def test_reject_unrelated_changes_and_partial_install(self):
        for payload,installed in ((self.active,False),(self.previous,True),(self.active+b' ',True)):
            with self.subTest(installed=installed,length=len(payload)):
                with self.assertRaises(ValueError):
                    self.check(payload,installed,self.builds)
        for key,section,field in (('night','module','dll'),('day','ground','sha256'),
                                  ('sync','module','extension'),('sync','module','stream'),
                                  ('sync','module','original'),('sync','module','headers'),
                                  ('sync','boom','routes_sha256')):
            data = deepcopy(self.builds)
            data[key][section][field] = '0'*64
            with self.subTest(key=key,section=section,field=field):
                with self.assertRaises(ValueError):
                    self.check(self.previous,False,data)


if __name__=='__main__':
    main()
