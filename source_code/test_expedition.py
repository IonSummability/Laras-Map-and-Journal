import tempfile,unittest
from pathlib import Path
import xml.etree.ElementTree as ET
import minimap as m
from expedition import Expedition,band,route_edges,archive_svg

class ExpeditionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.path=Path(self.tmp.name)/'expedition.json'; self.e=Expedition(self.path); self.k='TR1:1:2'
    def record(self,x,t,identity=1): self.e.record(self.k,m.Player(x,0,0,0,0),identity,0,t)
    def test_reload_and_restart(self):
        self.record(0,0);self.record(512,1);self.record(0,1.1,2);self.record(512,2,2);self.e.save(True)
        other=Expedition(self.path); r=other.levels[self.k]['route'];self.assertEqual(len(list(route_edges(r,'all'))),2);self.assertIn(None,r)
        other.record(self.k,m.Player(1024,0,0,0,0),2,0,3);self.assertEqual(len(list(route_edges(other.levels[self.k]['route'],'all'))),2)
    def test_teleport_and_modes(self):
        self.record(0,0);self.record(512,1);self.record(99999,2);r=self.e.levels[self.k]['route'];self.assertEqual(len(list(route_edges(r,'all'))),1);self.assertEqual(list(route_edges(r,'off')),[])
    def test_snapshot_and_svg(self):
        c=m.Cell(0,0,0,-1024,255,255,0);d=m.Cell(1024,0,1024,-1024,255,255,1)
        self.e.snapshot(self.k,[c],{0},2,[]);self.e.snapshot(self.k,[d],{0,1},2,[]); self.e.save(True)
        entry=Expedition(self.path).levels[self.k]; self.assertEqual(len(entry['rooms']),2)
        svg=archive_svg(entry,[{'x':0,'z':0,'text':'< & >'}],'Caves',m.THEMES['cavern']); ET.fromstring(svg);self.assertIn('&lt; &amp; &gt;',svg)
    def test_floor_cycle(self):
        from types import SimpleNamespace
        o=m.Overlay.__new__(m.Overlay);o.atlas=True;o.atlas_mode='room';o.floor_band=None;o.floor_group='Detailed';o.mode='nearby';o.tracker=SimpleNamespace(cells=[m.Cell(0,0,y,y-1024,255,255,1) for y in (-1024,0,1024)])
        for expected in (-1024,0,1024,None): o.toggle_height();self.assertEqual(o.floor_band,expected)
        self.assertEqual(o.mode,'nearby');self.assertEqual(o.atlas_mode,'nearby')
    def test_bands(self):
        self.assertEqual([band(y) for y in (-768,-256,0,256,768)],[-1024,0,0,0,1024])
    def test_clear(self):
        self.record(0,0);self.e.clear(self.k);self.assertNotIn(self.k,Expedition(self.path).levels)

    def test_clear_route_preserves_other_data(self):
        self.record(0,0); self.record(512,1)
        self.e.snapshot(self.k,[m.Cell(0,0,0,-1024,255,255,0)],{0},2,[])
        other='TR2:1:2'; self.e.record(other,m.Player(0,0,0,0,0),1,0,2)
        self.record(1024,3)
        import copy
        expected=copy.deepcopy(self.e.levels); expected[self.k]['route']=[]
        self.e.clear_route(self.k)
        self.assertIsNone(self.e.last)
        self.assertEqual(Expedition(self.path).levels,expected)
        self.record(1536,4); self.assertEqual(len(self.e.levels[self.k]['route']),1)
        self.record(2048,5); self.assertEqual(len(list(route_edges(self.e.levels[self.k]['route'],'all'))),1)
        self.e.clear_route('missing'); self.assertNotIn('missing',self.e.levels)
