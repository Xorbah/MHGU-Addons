"""Launcher history checks using the distributed manifests and in-memory edits."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import patch

import verify_larch_package as larch
import verify_thicket_package as thicket
import verify_meadow_package as meadow


class LarchLauncher(TestCase):
    def setUp(self):
        self.old = larch.load(larch.THICKET)
        self.previous = larch.LAUNCH.read_bytes()
        successor = larch.BASE/'Elm/Installed.json'
        if successor.exists():
            from verify_elm_package import replacement
            self.previous = replacement(self.previous,larch.load(successor)['builds'],reverse=True)
        successor = larch.BASE/'Cedar/Installed.json'
        if successor.exists():
            from verify_cedar_package import replacement
            self.previous = replacement(self.previous,larch.load(successor)['builds'],reverse=True)
        successor = larch.BASE/'Hazel/Installed.json'
        if successor.exists():
            from verify_hazel_package import replacement
            self.previous = replacement(self.previous,larch.load(successor)['builds'],reverse=True)
        successor = larch.BASE/'Birch/Installed.json'
        if successor.exists():
            from verify_birch_package import replacement
            self.previous = replacement(self.previous,larch.load(successor)['builds'],reverse=True)
        successor = larch.BASE/'Alder/Installed.json'
        if successor.exists():
            from verify_alder_package import replacement
            self.previous = replacement(self.previous,larch.load(successor)['builds'],reverse=True)
        if larch.INSTALLED.exists():
            active = larch.load(larch.INSTALLED)['builds']
            self.previous = larch.replacement(self.previous,active,reverse=True)
        self.assertEqual(sha256(self.previous).hexdigest(),self.old['launcher'])
        self.builds = deepcopy(self.old['builds'])
        old = self.builds['sync']['module']
        self.builds['sync']['module'] = dict(
            folder='larch-paired-sync',source=larch.SOURCES,
            headers={'larch_flight.h':sha256(b'test flight header').hexdigest()},
            original=old['dll'],dll=sha256(b'paired test output').hexdigest(),
            stream=old['stream'],extension=old['extension'])
        self.active = larch.replacement(self.previous,self.builds)

    def check(self,source,installed,builds):
        # Simulate both launcher states even if the checkout has already
        # switched. Never write a launcher, prior snapshot or manifest.
        launch = SimpleNamespace(parent=larch.LAUNCH.parent,read_bytes=lambda:source)
        load = larch.load
        exists = Path.exists
        record = dict(previous=self.old['launcher'],builds=self.builds,
                      launcher=sha256(self.active).hexdigest())
        def read(path):
            return record if path==larch.INSTALLED else load(path)
        def present(path):
            if path==larch.BASE/'Alder/Installed.json':
                return False
            return installed if path==larch.INSTALLED else exists(path)
        def digest(path):
            self.assertEqual(path.name,'larch_flight.h')
            return sha256(b'test flight header').hexdigest()
        with patch.object(Path,'exists',present), patch.object(larch,'load',read), \
             patch.object(thicket,'load',read), patch.object(larch,'file_hash',digest):
            self.assertEqual(larch.verify_launch(builds,launch=launch),installed)
            self.assertTrue(thicket.verify_launch(self.old['builds'],launch=launch))
            self.assertTrue(meadow.verify_launch(load(thicket.MEADOW)['builds'],launch=launch))

    def test_exact_two_edits_and_history(self):
        prev = self.old['builds']['sync']['module']
        new = self.builds['sync']['module']
        expected = self.previous.replace(b'thicket-view-sync',b'larch-paired-sync')
        expected = expected.replace(prev['dll'].upper().encode(),new['dll'].upper().encode())
        self.assertEqual(self.active,expected)
        self.assertEqual(larch.replacement(self.active,self.builds,reverse=True),self.previous)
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
