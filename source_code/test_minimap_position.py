import unittest
from minimap import minimap_offset, parse_minimap_position

class PositionTests(unittest.TestCase):
    def test_default(self):
        self.assertEqual(minimap_offset(1920,1080,500),(1402,18))
    def test_corners(self):
        for pos,expected in [((0,0),(18,18)),((100,100),(1402,562)),((0,100),(18,562)),((50,50),(710,290))]:
            self.assertEqual(minimap_offset(1920,1080,500,pos),expected)
    def test_bounds(self):
        for w,h in [(520,520),(1280,720),(3840,2160),(1920,1080)]:
            for x in range(0,101,5):
                for y in range(0,101,5):
                    a,b=minimap_offset(w,h,500,(x,y)); self.assertTrue(0<=a<=w-500 and 0<=b<=h-500)
    def test_settings(self):
        self.assertEqual(parse_minimap_position(None),(100,0))
        self.assertEqual(parse_minimap_position({'x':-20,'y':150}),(0,100))
        self.assertEqual(parse_minimap_position({'x':'bad','y':float('inf')}),(100,0))
        self.assertEqual(parse_minimap_position({'x':42,'y':81}),(42,81))
