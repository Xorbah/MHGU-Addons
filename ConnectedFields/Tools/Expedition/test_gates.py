"""Synthetic SIS records cover mismatched variants, reversed order and shared exits."""
import unittest
from struct import pack
from gates import plan, check_plan


def gate(target,x,variant=0):
    return pack('<I3fBBHff',0,x,0.,0.,variant,target,0,200.,300.)


def spawn(origin,x,variant=0):
    return gate(origin,x,variant)[:20]


class Gates(unittest.TestCase):
    def test_crossed_variants(self):
        rooms={2:[[],[gate(9,0),gate(9,800,1)],[spawn(9,810),spawn(9,5,1)]],
               9:[[],[gate(2,300),gate(2,900,1)],[spawn(2,310,1),spawn(2,890)]]}
        data=plan(rooms)
        self.assertEqual(check_plan(data,rooms)['reciprocal_pairs'],2)
        self.assertEqual(data[0]['reverse'],(9,1))
        self.assertEqual(data[0]['arrivals'][0]['index'],1)
        data[0]['reverse']=(9,0)
        with self.assertRaises(ValueError):check_plan(data,rooms)

    def test_shared_trigger(self):
        rooms={0:[[],[gate(1,1),gate(1,2)],[spawn(1,1)]],1:[[],[gate(0,0)],[spawn(0,2)]]}
        data=plan(rooms)
        self.assertEqual(check_plan(data,rooms)['issues'],{'shared_arrival':2,'review_return':1})
        with self.assertRaises(ValueError):check_plan(data[1:],rooms)
        with self.assertRaises(ValueError):check_plan(data+[data[0]],rooms)

    def test_missing_variant(self):
        rooms={0:[[],[gate(1,1,1)],[]],1:[[],[],[spawn(0,10),spawn(255,5,1)]]}
        data=plan(rooms)
        self.assertEqual(check_plan(data,rooms)['issues'],{'missing_arrival':1,'one_way':1})
        rooms[1][2].append(spawn(0,12,1))
        self.assertEqual(check_plan(plan(rooms),rooms)['issues'],{'one_way':1})
        rooms[1][2].append(spawn(0,11,1))
        self.assertIn('ambiguous_arrival',plan(rooms)[0]['issues'])

    def test_no_arbitrary_tie(self):
        rooms={0:[[],[gate(1,100)],[spawn(1,1),spawn(1,2,1)]],
               1:[[],[gate(0,-1),gate(0,1,1)],[spawn(0,0)]]}
        self.assertEqual(check_plan(plan(rooms),rooms)['reciprocal_pairs'],0)


if __name__=='__main__':unittest.main()
