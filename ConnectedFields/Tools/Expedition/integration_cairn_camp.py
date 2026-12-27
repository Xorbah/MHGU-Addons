"""Read-only positive and negative checks for the reviewed camp change."""
import unittest

from cairn_camp import ART, SOURCE, DEST, MOD, entries, mod, np, patch, triangles
from verify_cairn_camp import clearance, overlap


def stage(folder):
    blob,=[b for n,t,b in entries(folder/ART) if t==MOD and n.endswith('m01a01n')]
    return blob


class CampTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source=stage(SOURCE)
        cls.result=stage(DEST)

    def test_reproduce_and_reject_double_patch(self):
        produced,details=patch(self.source)
        self.assertEqual(produced,self.result)
        self.assertEqual(details['unique_positions'],6)
        with self.assertRaises(AssertionError):
            patch(self.result)

    def test_missing_welded_copy(self):
        model=mod.parse(self.source)
        m=model['mesh_list'][73]
        offset=model['offsets']['vb']+m['streamOff']
        bad=bytearray(self.source)
        vertices=np.ndarray((m['numVertices'],3),'<f4',buffer=bad,offset=offset,strides=(32,4))
        vertices[122*3,1]+=2.
        with self.assertRaises(AssertionError):
            patch(bytes(bad))

    def test_backing_cannot_pierce_lip(self):
        new=mod.parse(self.result)
        upper=triangles(new,73).astype(float)
        lower=triangles(new,92).astype(float)
        self.assertEqual(clearance(upper,lower)['minimum_vertical_gap'],9.)
        # Moving the upper surface without lowering its skirt exposes the back.
        with self.assertRaises(AssertionError):
            clearance(upper,triangles(mod.parse(self.source),92).astype(float))

    def test_overlap_detects_crossed_edges_without_inside_vertices(self):
        first=np.array([[-3,0,-1],[3,0,-1],[0,0,3]],float)
        second=np.array([[-3,0,1],[3,0,1],[0,0,-3]],float)
        self.assertEqual(len(overlap(first,second)),6)
        self.assertEqual(len(overlap(first,second[::-1])),6)
        self.assertEqual(len(overlap(first,second+[15,0,0])),0)


if __name__=='__main__':
    unittest.main()
