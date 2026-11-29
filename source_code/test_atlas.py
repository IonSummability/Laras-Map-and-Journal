import unittest
import minimap as m

class AtlasTests(unittest.TestCase):
    def test_fit_distant_rooms(self):
        p=m.Player(0,0,0,0,1)
        cells=[m.Cell(-90*m.TILE, 75*m.TILE,0,-1024,255,255,2),m.Cell(80*m.TILE,-90*m.TILE,0,-1024,255,255,3)]
        x,z,s=m.atlas_view(cells,p,800,600)
        for a,b in [(p.x,p.z)]+[(c.x+dx,c.z+dz) for c in cells for dx in (0,m.TILE) for dz in (0,m.TILE)]:
            self.assertLessEqual(abs(a-x)*s,400)
            self.assertLessEqual(abs(b-z)*s,300)
    def test_empty(self):
        p=m.Player(123,0,-456,0,1)
        x,z,s=m.atlas_view([],p,500,500)
        self.assertEqual((x,z),(123,-456));self.assertGreater(s,0)
    def test_hotkey_migration(self):
        self.assertEqual(m.parse_hotkeys({'toggle':'SCROLL_LOCK'})['toggle_atlas'],'INSERT')
        self.assertIsNone(m.parse_hotkeys({'toggle_atlas':None})['toggle_atlas'])
    def test_independent_height(self):
        o=m.Overlay.__new__(m.Overlay);o.atlas=True;o.mode='nearby';o.atlas_mode='all';o.toggle_height()
        self.assertEqual(o.atlas_mode,'room');self.assertEqual(o.mode,'nearby')
