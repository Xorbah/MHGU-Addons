"""Portable regressions for the paired floors and failed stage guard."""
from hashlib import sha256
import struct
import unittest

import numpy as np
import sylvan_ground as terrain
from verify_sylvan_grade import measurements


class FloorTests(unittest.TestCase):
    def test_holes_do_not_hide_neighboring_steps(self):
        sample=np.array([[0.,0.,-np.inf],[10.,11.,12.],[10.,8.,6.]])
        self.assertEqual(measurements(sample),dict(samples=9,missing=1,across=11.,along=2.))

    def test_archive_shape_and_offsets(self):
        archive=bytearray(65536+528)
        struct.pack_into('<4sHHI',archive,0,b'ARC\0',17,528,0)
        for i in range(528):
            struct.pack_into('<64s4I',archive,12+80*i,b'demo',1,1,1,65536+i)
        self.assertEqual(len(terrain.records(archive)),528)
        struct.pack_into('<I',archive,12+80*4+76,65545)
        with self.assertRaisesRegex(ValueError,'alignment'):
            terrain.records(archive)

    def test_reject_wrong_or_already_patched_field(self):
        # Reject before importing any game tools or interpreting vertex data.
        self.assertNotEqual(sha256(b'bad').hexdigest(),terrain.BEFORE)
        with self.assertRaisesRegex(ValueError,'unaltered'):
            terrain.patch(b'bad')


if __name__=='__main__':unittest.main()
