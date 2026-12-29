import tempfile
import unittest
from pathlib import Path
from alder_draws import compare, read, Draw


def row(frame,t,h=80,x=1,epoch=1,marker=None):
    native=(x,h,4)
    return Draw(frame,t,epoch,frame,t-.005,200,native,marker or native)


class DrawTiming(unittest.TestCase):
    def test_adjacent_drop_is_one_frame(self):
        host=[row(31,9.965,9000),row(32,10),row(33,10.034)]
        guest=[row(81,10.003,9000),row(82,10.037)]
        result=compare(host,guest)
        self.assertEqual(result['space']['over_1400'],1)
        self.assertEqual(result['sharp_drops'][0]['guest']['delay_ms'],37)
        self.assertEqual(result['sharp_drops'][0]['guest']['gap'],0)
        self.assertEqual(result['map_xz']['maximum'],0)

    def test_time_and_marker_filter(self):
        result=compare([row(1,1)],[row(5,1.001,x=2,marker=(-500000,0,0)),row(6,1.04,x=2001)])
        self.assertIsNone(result['map_xz'])
        self.assertEqual(result['space']['pairs'],1)
        self.assertFalse(result['excursions'])

    def test_different_sessions_and_unpaired_rows(self):
        for g in [[],[row(1,1,epoch=2)],[row(1,5)]]:
            with self.assertRaises(ValueError):
                compare([row(1,1)],g)

    def test_reject_bad_clock_or_duplicate_frame(self):
        with tempfile.TemporaryDirectory() as work:
            p=Path(work)/'log'
            start='[01:00:00.000] [replica] publisher ready\n'
            line='[01:00:00.000] [glide] 1 1.25 1 5 1.21 200 1 1 0 1 0 0 1 0 0 1 0\n'
            p.write_text(start+line)
            self.assertEqual(len(read(p,'publisher')),1)
            for broken in (line+line,line.replace('1.25','nan'),line.replace('1.21','1.28')):
                p.write_text(start+broken)
                with self.assertRaises(ValueError):
                    read(p,'publisher')


if __name__=='__main__':
    unittest.main()
