"""Exercise only the exact paired-module and hash change."""
import unittest
from copy import deepcopy
from hashlib import sha256
import verify_elm_package as elm


class ElmLauncher(unittest.TestCase):
    def test_history(self):
        before=elm.load(elm.CEDAR)
        source=elm.LAUNCH.read_bytes()
        if elm.INSTALLED.exists():
            data=elm.load(elm.INSTALLED)['builds']
            prev=elm.replacement(source,data,reverse=True)
            self.assertTrue(elm.verify_launch(data))
            for key,field in [('day','stage'),('night','module'),('sync','sight'),('sync','folder')]:
                dirty=deepcopy(data)
                dirty[key][field]='0'*64
                with self.assertRaises(ValueError):
                    elm.verify_launch(dirty)
        else:
            prev=source
            data=deepcopy(before['builds'])
            mod=data['sync']['module']
            mod.update(folder=elm.FOLDER,original=mod['dll'],dll=sha256(b'pilot').hexdigest())
        self.assertEqual(sha256(prev).hexdigest(),before['launcher'])
        self.assertTrue(elm.cedar.verify_launch(before['builds']))
        mod=data['sync']['module']
        expected=prev.replace(b'cedar-paired-sync',b'elm-paired-sync')
        expected=expected.replace(mod['original'].upper().encode(),mod['dll'].upper().encode())
        self.assertEqual(elm.replacement(prev,data),expected)
        self.assertEqual(elm.replacement(expected,data,reverse=True),prev)
        with self.assertRaises(ValueError):
            elm.replacement(expected,data)


if __name__=='__main__':
    unittest.main()
