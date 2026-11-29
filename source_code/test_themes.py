import unittest
from minimap import theme_for, THEMES, LEVELS, level_info, map_transform, heading, clip_polygon, clip_segment
import math
class Themes(unittest.TestCase):
    def test_tr1(self):
        self.assertEqual(theme_for((0,1,123,89)), 'cavern')
        self.assertEqual(theme_for((0,6,123,89)), 'parchment')
    def test_override(self):
        for theme in THEMES: self.assertEqual(theme_for((0,1),theme),theme)
    def test_unknown(self):
        self.assertEqual(theme_for(None),'parchment')
        self.assertEqual(theme_for((99,99)),'parchment')

    def test_complete_level_catalog(self):
        self.assertEqual([len(LEVELS[g]) for g in range(3)],[20,24,27])
        for g,levels in LEVELS.items():
            for i,(name,theme) in enumerate(levels):
                self.assertEqual(level_info((g,i,123,89)),(name,theme))
                self.assertIn(theme,THEMES)
    def test_expansion_ids(self):
        self.assertEqual(theme_for((0,16)), 'sandstone')
        self.assertEqual(theme_for((0,18)), 'atlantean')
        self.assertEqual(theme_for((1,19)), 'snow')
        self.assertEqual(theme_for((1,23)), 'venice')
        self.assertEqual(theme_for((2,21)), 'moor')
        self.assertEqual(theme_for((2,24)), 'water')
        self.assertEqual(theme_for((2,26)), 'atlantean')
    def test_rotation_keeps_lara_up(self):
        for yaw in range(0,65536,257):
            self.assertEqual(map_transform(yaw,'fixed')(3,4),(3,4))
            x,y=map_transform(yaw,'player')(*heading(yaw))
            self.assertAlmostEqual(x,0); self.assertAlmostEqual(y,-1)
    def test_compass_rotates_with_geometry(self):
        x,y=map_transform(16384,'player')(0,-1)
        self.assertAlmostEqual(x,-1); self.assertAlmostEqual(y,0)
        x,y=map_transform(16384,'player')(1,0)
        self.assertAlmostEqual(x,0); self.assertAlmostEqual(y,-1)
    def test_clipping(self):
        planes=[(-1,0,0),(1,0,10),(0,-1,0),(0,1,10)]
        polygon=clip_polygon([(-5,5),(5,-5),(15,5),(5,15)],planes)
        self.assertTrue(len(polygon)>=4)
        self.assertTrue(all(0<=x<=10 and 0<=y<=10 for x,y in polygon))
        self.assertEqual(clip_segment((-5,5),(15,5),planes),(0,5,10,5))
        self.assertIsNone(clip_segment((-5,-5),(-1,-1),planes))
