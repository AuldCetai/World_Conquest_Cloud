"""Audit the shipped Australian surface without fetching source data."""
import struct
import unittest
import zlib

import numpy as np
from southern_geography import ROOT, islands, degrees


def fields():
    raw = (ROOT / 'data/regions/southern/australia.bin').read_bytes()
    sig,w,h = struct.unpack_from('<4sII',raw)
    if (sig,w,h) != (b'AUR1',2048,1664):
        raise ValueError('Unknown Australia atlas')
    data = np.frombuffer(zlib.decompress(raw[12:]),np.uint8)
    return data[:w*h*4].reshape(h,w,4),data[w*h*4:].reshape(h//2,w//2,4)


def at(field,lon,south):
    return field[int((south-9.5)/35*len(field)),int((lon-111.5)/43*field.shape[1])]/255.


class Australia(unittest.TestCase):
    def test_geography(self):
        # The shader gates by coordinate only in the open water between
        # islands. Catch both bisected islands and accidental Timor/PNG spill.
        seen = set()
        for land in islands():
            if land.bounds[3]<8000 or land.bounds[0]>5000 or land.bounds[2]<-3400:
                continue
            x,y = degrees(np.asarray(land.exterior.coords)).T
            limit = np.where((x<129)|(x>145),12,10.74)
            limit = np.where((x>140)&(x<144),10,limit)
            active = (x>111.5)&(x<154.5)&(y<-limit)&(y>-44.5)
            self.assertEqual(active.any(),active.all(),land.bounds)
            if active.any():
                self.assertGreater(-y.min(),10)
                if land.area > 150000:
                    seen.add('Tasmania' if y.max() < -40 else 'mainland')
                    self.assertLess(y.max(),-10.6)
            elif land.area > 1000000:
                self.assertGreater(y.max(),-10.6)
        self.assertEqual(seen,{'mainland','Tasmania'})

    def test_relief(self):
        relief,climate = fields()
        self.assertGreater(at(relief,148.30,36.45)[0],.78)
        self.assertGreater(at(relief,146.40,42)[2],.30)
        self.assertLess(at(relief,130,31)[2],.15)
        self.assertGreater(at(relief,137.3,28.45)[3],.90)
        self.assertLess(at(climate,145.45,16.7)[0],.26)
        self.assertGreater(at(climate,125,24)[0],.76)
        self.assertLess(at(climate,125,24)[1],.18)
        simpson = at(climate,137,25)
        sandy = at(climate,124,20.5)
        self.assertGreater(min(simpson[1],sandy[1]),.5)
        self.assertGreater(abs(simpson[2]-sandy[2]),.18)
        self.assertGreater(np.count_nonzero(climate[:,:,3]>120),1000)


if __name__ == '__main__':
    unittest.main()
