"""Synthetic layouts independent of game data, including non-sequential room IDs."""
from copy import deepcopy
import math
import unittest

from connections import Networks, check_clearance


class Trails(unittest.TestCase):
    def setUp(self):
        self.gates={0:[2,7],2:[0],7:[0,2]}
        self.net=Networks.read(self.gates)
        self.drops={(7,2):380.}
        self.rows=[dict(areas=list(edge),drops=[380.] if edge in self.drops else [],
                        landing_offsets=[20.,-30.],steepest_degrees=21.,narrowest=560.,
                        raised_floor_hits=0,wall_intersections=[[1.,2.,3.]] if edge in self.drops else [])
                   for edge in self.net.trails]

    def test_higher_numbered_origin(self):
        self.assertEqual(self.net.trails,((0,2),(0,7),(7,2)))
        self.net.require(0,self.drops,self.net.trails[::-1])
        check_clearance(self.rows,self.net,self.drops)

    def test_lower_numbered_origin(self):
        net=Networks.read({0:[2,7],2:[0,7],7:[0]})
        self.assertEqual(net.one_way,((2,7),))
        net.require(0,{(2,7):360.})

    def test_bad_exits(self):
        for gates in [{},{0:[0]},{1:[0]}, {0:[1],1:[0,2]}, {0:[1,1],1:[0]},
                      {0:[1],1:[0],4:[]}, {0:[1],1:[]}, {0:[],1:[0]}]:
            net=Networks.read(gates)
            with self.subTest(gates=gates), self.assertRaises(ValueError):
                net.require(0,{e:320. for e in net.one_way})

    def test_wrong_physical_routes(self):
        edges=self.net.trails
        for bad in [edges[1:],edges+edges[:1],edges[:-1]+((2,7),)]:
            with self.assertRaises(ValueError):self.net.require(0,self.drops,bad)
        for drops in [{}, {(2,7):380.}, {(7,2):math.nan}, {(7,2):0}]:
            with self.assertRaises(ValueError):self.net.require(0,drops)
        with self.assertRaises(ValueError):check_clearance(self.rows[:-1],self.net,self.drops)

    def test_destination_arrivals(self):
        self.net.require(0,self.drops,arrivals=self.net.directions)
        with self.assertRaisesRegex(ValueError,'Missing destination arrivals'):
            self.net.require(0,self.drops,arrivals=set(self.net.directions)-{(7,2)})

    def test_bad_terrain(self):
        for key,value in [('landing_offsets',[None,0]),('landing_offsets',[math.nan,0]),
                          ('landing_offsets',[0,40]),('wall_intersections',[]),
                          ('wall_intersections',[[0,0,math.inf]]),
                          ('drops',[340.]),('steepest_degrees',25.),
                          ('steepest_degrees',math.nan),('narrowest',500.),
                          ('narrowest',math.inf),('raised_floor_hits',1)]:
            rows=deepcopy(self.rows)
            rows[-1][key]=value
            with self.subTest(key=key,value=value), self.assertRaises(ValueError):
                check_clearance(rows,self.net,self.drops)


if __name__=='__main__':
    unittest.main()
