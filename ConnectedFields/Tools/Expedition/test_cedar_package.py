"""Exercise the full live chain and fail closed on unrelated launcher changes."""
import unittest
from copy import deepcopy
from hashlib import sha256
from types import SimpleNamespace
import verify_cedar_package as cedar


class CedarLauncher(unittest.TestCase):
    def setUp(self):
        self.old=cedar.load(cedar.HAZEL)
        self.prior=cedar.LAUNCH.read_bytes()
        self.post=cedar.BASE/'Elm/Installed.json'
        if self.post.exists():
            from verify_elm_package import replacement
            self.prior=replacement(self.prior,cedar.load(self.post)['builds'],reverse=True)
        self.live=cedar.INSTALLED.exists()
        if self.live:
            self.items=cedar.load(cedar.INSTALLED)['builds']
            self.prior=cedar.replacement(self.prior,self.items,reverse=True)
        else:
            # A checkout before activation can exercise selection without
            # any stage archives. No filesystem writes in either mode.
            self.items=deepcopy(self.old['builds'])
            for k,item in self.items.items():
                item.update(folder='cedar-field-'+k,source=item['stage'],stage=cedar.SCENERY[k][0])
            prev=self.items['sync']['module']
            prev.update(folder=cedar.FOLDER,original=prev['dll'],dll=sha256(b'test').hexdigest())
        self.assertEqual(sha256(self.prior).hexdigest(),self.old['launcher'])

    def test_six_edits(self):
        src=self.prior
        mod=self.items['sync']['module']
        expected=src.replace(b'hazel-paired-sync',b'cedar-paired-sync')
        expected=expected.replace(b'thicket-field-$variant',b'cedar-field-$variant')
        expected=expected.replace(mod['original'].upper().encode(),mod['dll'].upper().encode())
        for k,record in self.items.items():
            expected=expected.replace(self.old['builds'][k]['stage'].upper().encode(),
                                      record['stage'].upper().encode())
        new=cedar.replacement(src,self.items)
        self.assertEqual(new,expected)
        self.assertEqual(cedar.replacement(new,self.items,reverse=True),src)
        with self.assertRaises(ValueError):
            cedar.replacement(new,self.items)
        for key,field in [('day','source'),('night','stage'),('sync','folder')]:
            altered=deepcopy(self.items)
            altered[key][field]='f'*64
            with self.assertRaises(ValueError):
                cedar.replacement(src,altered)

    def test_history(self):
        if not self.live:
            self.assertTrue(cedar.hazel.verify_launch(self.old['builds']))
            return
        self.assertTrue(cedar.verify_launch(self.items))
        self.assertTrue(cedar.hazel.verify_launch(self.old['builds']))
        for source in (self.prior,cedar.LAUNCH.read_bytes()+b' '):
            launch=SimpleNamespace(parent=cedar.LAUNCH.parent,read_bytes=lambda:source)
            with self.assertRaises(ValueError):
                cedar.verify_launch(self.items,launch=launch)
        for k,part,field in [('day','module','dll'),('night','sight','4'),('sync','module','headers'),
                             ('night','ground','sha256'),('sync','module','stream'),('sync','boom','routes_sha256')]:
            data=deepcopy(self.items)
            data[k][part][field]='0'*64
            with self.assertRaises(ValueError):
                cedar.verify_launch(data)


if __name__=='__main__':
    unittest.main()
