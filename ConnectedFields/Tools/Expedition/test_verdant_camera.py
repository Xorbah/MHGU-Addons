"""Portable camera-edit regressions. Synthetic mesh tables, NumPy, no game files."""
import unittest

import numpy as np

import verdant_camera as camera


def fixture(night=False):
    """Build the packed stream subset consumed by the real patcher.

    Both windings have private normals. The underlay overlay instead shares
    one corner across three triangles, like the production topology.
    """
    first = 72 if night else 63
    blob,ib = bytearray(b'unchanged header'),bytearray()
    slots = [{} for _ in range(first)]
    vb = len(blob)
    for rel in range(53):
        vertices = [[-10.,-9000.,5.],[40.,6000.,10.],[0.,0.,30.]]
        indices = [[0,1,2]]
        if rel==0:
            vertices *= 2524
            indices = np.arange(7572).reshape(-1,3).tolist()
        for _,pair,_,posts in camera._GROUPS:
            overlay = 51 if pair==(18,) else 49
            if rel not in (*pair,overlay):
                continue
            for x,y,z,count in posts:
                if rel==overlay:
                    y += 1.6
                copies = count if rel==overlay else 3 if rel==18 else 6
                pivot = len(vertices)
                for k in range(3 if rel==51 else copies):
                    if k==0 or rel!=51:
                        pivot = len(vertices)
                        vertices.append([x,y,z])
                    j = len(vertices)
                    vertices.extend([[x+700,y,z],[x+20*k,y,z-700]])
                    face = [pivot,j,j+1]
                    indices.append(face[::-1] if rel in (9,11,12) else face)
        stride = 28 if rel>=49 else 32
        rows = np.full((len(vertices),stride),153,'u1')
        rows[:,:12] = np.asarray(vertices,'<f4').view('u1')
        rows[:,12:15] = [0,127,0]
        if rel in (9,11,12):
            rows[3:,13] = 129
        ix = np.full((len(indices),4),65535,'<u2')
        ix[:,:3] = indices
        slots.append(dict(numVertices=len(rows),stride=stride,streamOff=len(blob)-vb,
                          indexStart=len(ib)//2,numIndices=ix.size-1,
                          vertexStart=0,indexValueOffset=0,prim=4))
        blob.extend(rows.tobytes())
        ib.extend(ix.tobytes())
    blob.extend(ib)
    return bytes(blob),dict(mesh_list=slots,version=0xd4,meshes=len(slots),ib=bytes(ib),
                            offsets=dict(vb=vb))


class VerdantCamera(unittest.TestCase):
    def test_both_slot_layouts_preserve_deck_return_wall_and_attributes(self):
        for night in (False,True):
            with self.subTest(night=night):
                source,m = fixture(night)
                output,s = camera._edit(source,m,night)
                self.assertEqual((s['posts'],s['moved_vertices'],s['opposite_pairs']),(28,388,162))
                self.assertEqual(source[-len(m['ib']):],output[-len(m['ib']):])
                self.assertEqual(source[:m['offsets']['vb']],output[:m['offsets']['vb']])
                for rel,q in enumerate(m['mesh_list'][72 if night else 63:]):
                    start = m['offsets']['vb']+q['streamOff']
                    def rows(blob):
                        return np.ndarray((q['numVertices'],q['stride']),'u1',buffer=blob,offset=start)
                    before,after = rows(source),rows(output)
                    if rel not in (2,4,5,9,11,12,18,49,51):
                        np.testing.assert_array_equal(before,after)
                        continue
                    np.testing.assert_array_equal(before[:,:4],after[:,:4])
                    np.testing.assert_array_equal(before[:,8:12],after[:,8:12])
                    np.testing.assert_array_equal(before[:,15:],after[:,15:])
                    if rel in (18,51):
                        np.testing.assert_array_equal(before[:,12:15],after[:,12:15])
                    old,new = [b[:,4:8].copy().view('<f4') for b in (before,after)]
                    self.assertTrue((new<=old).all())
                    self.assertTrue((new<old).any())

    def test_shared_ferns_and_lining_keep_the_same_relief(self):
        source,m = fixture()
        output,s = camera._edit(source,m,False)
        self.assertEqual(s['panels'][str(63+51)]['vertices'],1)
        self.assertEqual(s['panels'][str(63+51)]['faces'],3)
        for a,b in ((4,49),(18,51)):
            base,detail = [camera._read(output,m,63+r)[0][3] for r in (a,b)]
            np.testing.assert_allclose(detail-base,[0.,1.6,0.],rtol=0,atol=.0002)
        with self.assertRaises(ValueError):
            camera._edit(output,m,False)

    def test_reject_missing_copy_bad_normal_and_new_deck_alias(self):
        source,m = fixture()
        for rel in (9,49,51,0,4):
            with self.subTest(slot=rel),self.assertRaises(ValueError):
                bad = bytearray(source)
                v,n,*_ = camera._read(bad,m,63+rel)
                if rel==0:
                    v[0] = camera._GROUPS[0][3][0][:3]
                elif rel==4:
                    n[3,1] = 0
                else:
                    v[3,1] += 1.
                camera._edit(bad,m,False)

    def test_guard_against_patching_after_transition_rebuild(self):
        source,m = fixture()
        with self.assertRaises(ValueError):
            camera._edit(source,dict(m,meshes=m['meshes']+1),False)
        with self.assertRaises(ValueError):
            camera._edit(source,m,True)


if __name__=='__main__':
    unittest.main()
