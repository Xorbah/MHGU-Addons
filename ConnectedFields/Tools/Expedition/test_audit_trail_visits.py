"""Small tests of the recorder's trail crossing criteria. No clients or archives."""
import unittest
from audit_trail_visits import crossings, gates


class TrailVisits(unittest.TestCase):
    trail = dict(areas=[2, 4], halfWidth=7, points=[[0, 0, 0], [1, 0, 0], [40, 0, 0]])

    def walk(self, positions, gap=1.5):
        samples = [(i * .25, [x, 0, 0], 1, 100) for i, x in enumerate(positions)]
        return list(crossings(samples, self.trail, gap))

    def test_marks_use_length_in_three_dimensions(self):
        self.assertEqual(gates([[0,0,0], [0,0,0], [0,6,8], [0,6,18]])[2], [0,6,8])
        with self.assertRaises(ValueError):
            gates([[0,0,0], [0,0,0]])

    def test_round_trip_and_fresh_departure(self):
        visits = self.walk([0, 10, 0, 10, 20, 30, 40, 40, 30, 20, 10, 0])
        self.assertEqual([v['areas'] for v in visits], [[2,4], [4,2]])
        self.assertEqual(visits[0]['times'][0], .5)
        self.assertEqual(visits[1]['times'][0], 1.75)

    def test_no_credit_for_nearby_or_stationary_samples(self):
        self.assertFalse(self.walk([0, 10, 30, 40]))
        self.assertFalse(self.walk([5, 5, 20, 30, 40]))
        self.assertFalse(self.walk([0, 10, 20, 30, 40], gap=.2))

    def test_respawn_room_change_or_wrong_elevation_interrupts_a_walk(self):
        for point in ((2, [20, 0, 0], 1, 0), (2, [20, 0, 0], 3, 100),
                      (2, [20, 30, 0], 1, 100)):
            samples = [(i, [10*i, 0, 0], 1, 100) for i in range(5)]
            samples[2] = point
            self.assertFalse(list(crossings(samples, self.trail, 1.5)))


if __name__ == '__main__':
    unittest.main()
