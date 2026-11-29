import tempfile, unittest, struct
from pathlib import Path
from minimap import MapObject, Player, Cell, ObjectJournal, can_discover, parse_object

class MarkerTests(unittest.TestCase):
    def setUp(self):
        self.p=Player(512,0,512,0,0,0)
        self.cells=[Cell(0,z*1024,0,-1024,255,255,0) for z in range(5)]
        self.o=MapObject(1,93,0,512,0,2560,0,0,'pickup')
    def test_discovery(self):
        self.assertTrue(can_discover(self.o,self.p,self.cells))
        self.assertFalse(can_discover(self.o,Player(512,0,512,0,0,32768),self.cells))
        self.assertFalse(can_discover(self.o,self.p,self.cells[:1]))
        self.assertFalse(can_discover(self.o,Player(512,0,512,0,1,0),self.cells))
    def test_journal(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'markers.json'; j=ObjectJournal(path)
            self.assertEqual(j.update('TR1:1:5',[self.o],self.p,self.cells),[self.o])
            j=ObjectJournal(path); back=Player(512,0,512,0,0,32768)
            self.assertEqual(j.update('TR1:1:5',[self.o],back,self.cells),[self.o])
            self.assertEqual(j.update('TR1:1:5',[],back,self.cells),[])
            self.assertEqual(j.update('TR1:1:5',[self.o],back,self.cells),[self.o])
            self.assertEqual(j.update('TR1:2:5',[self.o],back,self.cells),[])
            j.clear('TR1:1:5'); self.assertEqual(j.update('TR1:1:5',[self.o],back,self.cells),[])
    def test_models(self):
        for g,model in enumerate((93,149,176)):
            b=bytearray(0x6a); struct.pack_into('<h',b,0x10,model)
            self.assertEqual(parse_object(g,1,b).kind,'pickup')
        b=bytearray(0x6a); struct.pack_into('<h',b,0x10,190)
        self.assertIsNone(parse_object(1,1,b))
    def test_door(self):
        b=bytearray(0x6a); struct.pack_into('<h',b,0x10,57)
        self.assertEqual(parse_object(0,1,b).category,'closed')
        struct.pack_into('<h',b,0x12,1)
        self.assertEqual(parse_object(0,1,b).category,'open')

if __name__=='__main__': unittest.main()
