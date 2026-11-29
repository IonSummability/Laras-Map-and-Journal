import tempfile, unittest, struct
from pathlib import Path
from minimap import Exploration, Tracker, PROFILES, GAME_RVA, ROOM_SIZE, SECTOR_SIZE

class FakeReader:
    def __init__(self):
        self.arr=0x100000; self.level=6; self.room=0; self.g=0; self.pid=1
    def alive(self): return True
    def dispose(self): pass
    def global_at(self,name,rva,n): return rva
    def integer(self,addr):
        return self.g if addr==GAME_RVA else self.level
    def pointer(self,addr): return self.arr if addr==PROFILES[self.g][3] else 0x900000
    def short(self,addr): return 3
    def read(self,addr,n):
        if addr in (0x2cb8ae,0x307c2e,0x361b4e): return struct.pack("<H",16384)
        if addr==0x900000:
            b=bytearray(n); struct.pack_into('<h',b,0x1c,self.room); struct.pack_into('<iii',b,0x58,self.room*4096+512,0,512); return b
        if self.arr<=addr<self.arr+3*ROOM_SIZE:
            b=bytearray(3*ROOM_SIZE)
            for i in range(3):
                o=i*ROOM_SIZE; struct.pack_into('<Q',b,o+0x10,0x800000+i*0x1000); struct.pack_into('<ii',b,o+0x28,i*4096,0); struct.pack_into('<i',b,o+0x30,0); struct.pack_into('<hh',b,o+0x3c,2,2)
            return b[addr-self.arr:addr-self.arr+n]
        if 0x800000<=addr<=0x802000:
            return bytes(bytearray([0]*8+[255,0,255,252])*4)
        raise AssertionError((addr,n))

class PersistenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.path=Path(self.tmp.name)/'exploration.json'
        self.t=Tracker(Exploration(self.path)); self.r=FakeReader(); self.t.reader=self.r
    def poll(self):
        p,status=self.t.poll(); self.assertIsNotNone(p,status)
    def test_reload_changed_pointer(self):
        self.poll(); self.r.room=1; self.poll(); self.r.arr=0x200000; self.r.room=0; self.poll()
        self.assertEqual(self.t.visited,{0,1}); self.assertEqual({c.room for c in self.t.cells},{0,1})
    def test_menu_and_relaunch(self):
        self.poll(); self.r.room=2; self.poll(); self.r.level=PROFILES[0][-1]; self.assertIsNone(self.t.poll()[0]); self.r.level=6; self.r.room=0; self.poll(); self.assertEqual(self.t.visited,{0,2})
        self.t.disconnect(); self.t=Tracker(Exploration(self.path)); self.t.reader=self.r; self.poll(); self.assertEqual(self.t.visited,{0,2})
    def test_level_and_game_isolation(self):
        self.poll(); self.r.room=1; self.poll(); self.r.level=7; self.r.room=2; self.poll(); self.assertEqual(self.t.visited,{2})
        self.r.g=1; self.r.level=6; self.r.room=0; self.poll(); self.assertEqual(self.t.visited,{0})
        self.r.g=0; self.poll(); self.assertEqual(self.t.visited,{0,1})
    def test_reset_only_current_level(self):
        self.poll(); self.r.room=1; self.poll(); self.r.level=7; self.r.room=2; self.poll(); self.t.clear_current(); self.poll()
        self.r.level=6; self.r.room=0; self.poll(); self.assertEqual(self.t.visited,{0,1})
        self.r.level=7; self.r.room=0; self.poll(); self.assertEqual(self.t.visited,{0,2})
    def test_bad_history(self):
        self.path.write_text('{bad json',encoding='utf-8')
        with self.assertLogs(level='ERROR'): h=Exploration(self.path)
        self.assertEqual(h.levels,{}); self.assertTrue(list(self.path.parent.glob('exploration.json.invalid-*')))
        h.reveal('TR1:6:3',1); self.assertEqual(Exploration(self.path).get('TR1:6:3',3),{1})
    def test_room_count_isolation(self):
        h=self.t.history; k=h.level_key(0,6,3); h.reveal(k,2); self.assertEqual(h.get(h.level_key(0,6,4),4),set())

if __name__=='__main__': unittest.main()
