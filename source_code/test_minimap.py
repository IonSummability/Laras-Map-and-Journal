"""Synthetic tests; no live game needed. Run python -m unittest -v."""
import unittest, struct, math
from minimap import *

class MapTests(unittest.TestCase):
    def test_player(self):
        data=bytearray(0x6a)
        struct.pack_into('<h',data,0x1c,3)
        struct.pack_into('<iii',data,0x58,1024,-256,4096)
        struct.pack_into('<H',data,0x66,16384)
        self.assertEqual(Player.parse(data),Player(1024,-256,4096,16384,3))
    def test_room(self):
        data=bytearray(2*ROOM_SIZE); o=ROOM_SIZE
        struct.pack_into('<Q',data,o+0x10,0x100000)
        struct.pack_into('<i',data,o+0x28,1024)
        struct.pack_into('<i',data,o+0x30,2048)
        struct.pack_into('<hh',data,o+0x3c,3,2)
        r=Room.parse(data,1)
        self.assertEqual(r,Room(1,0x100000,1024,2048,2,3)); self.assertTrue(r.valid())
    def test_sectors(self):
        room=Room(0,0x100000,1024,2048,2,3); data=bytearray(6*12)
        for i in range(6):
            struct.pack_into('<BbBb',data,i*12+8,255,0,255,-4)
        struct.pack_into('<b',data,3*12+9,-127)
        cells=list(sectors(room,data))
        self.assertEqual(len(cells),5); self.assertNotIn((2048,2048),[(c.x,c.z) for c in cells]); self.assertIn((2048,3072),[(c.x,c.z) for c in cells]); self.assertEqual(cells[0].ceiling,-1024)
    def test_layer(self):
        p=Player(0,0,0,0,1)
        a=Cell(0,0,0,-1024,255,255,1); b=Cell(0,0,-4096,-5120,255,255,2); c=Cell(1024,0,-4096,-5120,255,255,2)
        self.assertEqual(layer([a,b,c],p),{(0,0):a}); self.assertEqual(layer([a,b,c],p,True),{(0,0):a,(1024,0):c})
    def test_elevation(self):
        p=Player(100,-300,100,0,1)
        a=Cell(0,0,0,-1024,255,255,1)
        b=Cell(1024,0,-768,-2048,255,255,1)
        c=Cell(2048,0,768,-1024,255,255,1)
        self.assertEqual(floor_reference([a,b,c],p),0)
        self.assertEqual([elevation(x,0) for x in [a,b,c]],['level','level','level'])
        self.assertEqual(floor_reference([a],Player(100,-3000,100,0,1)),-3000)
    def test_display_modes(self):
        p=Player(100,0,100,0,1)
        a=Cell(0,0,0,-1024,255,255,1)
        b=Cell(1024,0,-4096,-5120,255,255,2)
        c=Cell(2048,0,0,-1024,255,255,2)
        d=Cell(0,0,1024,-1024,255,255,2)
        cells=[a,b,c,d]
        self.assertEqual(set(display_layer(cells,p,'nearby',0).values()),{a,c})
        self.assertEqual(set(display_layer(cells,p,'all',0).values()),{a,b,c})
        self.assertEqual(set(display_layer(cells,p,'room',0).values()),{a})
    def test_hotkeys(self):
        self.assertEqual(parse_hotkeys({}),DEFAULT_HOTKEYS)
        with self.assertLogs(level='WARNING'):
            h=parse_hotkeys({'toggle':'pause','zoom_in':'pause','zoom_out':None,'toggle_height':'invalid'})
        self.assertEqual(h,{'toggle':'PAUSE','zoom_in':None,'zoom_out':None,'toggle_height':None,'toggle_atlas':'INSERT'})
    def test_heading(self):
        self.assertEqual(heading(0),(0.,-1.)); x,y=heading(16384); self.assertAlmostEqual(x,1.); self.assertAlmostEqual(y,0.)
    def test_invalid_room(self):
        self.assertFalse(Room(0,0,0,0,1,1).valid()); self.assertFalse(Room(0,0x10000,0,0,256,256).valid())

if __name__=='__main__': unittest.main()
