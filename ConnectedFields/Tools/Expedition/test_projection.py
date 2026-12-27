from pathlib import Path
from unittest import TestCase
from conversion_projection import inspect, compare_pose


class Projection(TestCase):
    view=dict(eye=(0,0,0),target=(0,0,50),up=(0,1,0),near=16,aspect=16/9,vertical_fov=50)

    def wall(self,name,z,reverse=False):
        pts=[(-180,-180,z),(0,180,z),(180,-180,z)]
        return dict(part=name,xyz=pts[::-1] if reverse else pts)

    def test_near_clipping_and_backfaces(self):
        clear=[self.wall('behind',-30),self.wall('clipped',15.999),self.wall('distant',51)]
        self.assertEqual(inspect(self.view,clear)['hit_rays'],0)
        hit=inspect(self.view,clear+[self.wall('far',33),self.wall('close',19.15,True)])
        self.assertEqual(hit['nearest_parts'],{'close':81})
        self.assertEqual(hit['center'],dict(part='close',depth=19.15))

    def test_partial_blocker(self):
        small=dict(part='fringe',xyz=[(-1,-1,20),(3,-1,20),(-1,3,20)])
        report=inspect(self.view,[small])
        self.assertIsNotNone(report['center'])
        self.assertLess(report['hit_rays'],report['rays'])

    def test_repeat_walk_cannot_replace_fixed_view(self):
        record=dict(feet=(3,2,4),image='a.png',lens=self.view)
        original=dict(**record,**inspect(self.view,[self.wall('old',20)]))
        replay=dict(**record,**inspect(self.view,[self.wall('old',60)]))
        walk=dict(original,feet=(6,4,8),image='b.png',
                  lens=dict(self.view,eye=(3,0,4),target=(3,0,54)))
        pair=compare_pose(original,replay,walk)
        self.assertFalse(pair['same_pose'])
        self.assertEqual((pair['horizontal_offset'],pair['eye_offset']),(5,5))
        self.assertEqual(pair['hit_rays'],[81,0,81])
        self.assertEqual(pair['revisit_center']['part'],'old')
        for wrong in [walk,dict(replay,rays=25),dict(replay,lens=dict(self.view,near=21))]:
            with self.assertRaises(ValueError):
                compare_pose(original,wrong,walk)

    def test_center_ray_blocks_otherwise_clear_record(self):
        from conversion_camera import cases, review
        from conversion_readiness import load
        stage=load(Path(__file__).with_name("fixtures") / "survey.json")[0]
        view=dict(case=next(cases(stage)),lens=self.view,review='clear',
                  corners=[(-1,-1,0),(1,-1,0),(1,1,0),(-1,1,0)],focus=(0,0,10),
                  faces=[self.wall('post',20)])
        result=review(stage,dict(stage=stage['stage'],views=[view]),'.')
        self.assertEqual(result['blocked'][0]['parts'],['post'])
        self.assertEqual(result['projections'][0]['hit_rays'],81)

    def test_bad_measurement(self):
        for key,value in [('eye',(0,0,50)),('near',50),('vertical_fov',180),
                          ('aspect',float('nan')),('up',(0,0,1))]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                inspect({**self.view,key:value},[self.wall('A',20)])
        with self.assertRaises(ValueError):inspect(self.view,[])
