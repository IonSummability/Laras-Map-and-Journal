"""Synthetic elevation groups; no game memory or Windows calls required."""
import unittest
from types import SimpleNamespace
from expedition import band, route_edges
import minimap as m

class FloorGroupingTests(unittest.TestCase):
    def setUp(self):
        self.o=m.Overlay.__new__(m.Overlay)
        self.o.atlas=True; self.o.atlas_mode='all'; self.o.floor_band=None
        self.o.last_player=m.Player(0,0,0,0,1)
        self.o.tracker=SimpleNamespace(cells=[m.Cell(i*1024,0,y,y-1024,255,255,1) for i,y in enumerate(range(-6144,6145,1024),-6)],level_key='TR3:1:13')
    def test_synthetic_thirteen_elevations(self):
        self.assertEqual(len(self.o.survey_bands()),6)
        for name,count in [('Detailed',10),('Balanced',6),('Broad',3)]:
            self.o.floor_group=name
            self.assertEqual(len(self.o.survey_bands()),count)
    def test_small_and_sparse_levels(self):
        self.o.tracker.cells=[m.Cell(0,0,y,y-1024,255,255,1) for y in (0,8192)]
        for mode in m.FLOOR_GROUPS:
            self.o.floor_group=mode
            self.assertEqual(len(self.o.survey_bands()),2)
    def test_discovery_updates_cached_groups(self):
        self.o.floor_group='Broad'; self.o.survey_bands(); self.o.floor_band=6144
        self.o.tracker.cells=[m.Cell(0,0,y,y-1024,255,255,1) for y in (0,1024)]
        self.assertEqual(self.o.survey_bands(),[0]); self.assertEqual(self.o.floor_band,0)
    def test_navigation(self):
        self.o.floor_group='Broad'
        for d,expected in [(1,6144),(-1,0),(-1,-6144),(-1,None),(1,6144)]:
            self.o.step_floor(d); self.assertEqual(self.o.floor_band,expected)
    def test_group_change_resets_selection(self):
        self.o.floor_band=2048; self.o.save_size=lambda:None
        self.o.set_floor_group('Broad'); self.assertEqual(self.o.floor_group,'Broad'); self.assertIsNone(self.o.floor_band)
        self.o.set_floor_group('invalid'); self.assertEqual(self.o.floor_group,'Broad')
    def test_field_note_raw_elevations_and_selection(self):
        self.o.floor_group='Broad'; self.o.floor_band=0
        self.o.cursor=(1024,0); self.o.projection=(0,0,0,0,1)
        notes=[dict(x=1024,z=0,y=3072,text='other floor'),dict(x=1024,z=0,y=1024,text='same group')]
        self.o.notes=SimpleNamespace(get=lambda k:notes)
        self.assertIs(self.o.nearest_note(),notes[1]); self.assertEqual(self.o.annotation_floor(),1024)
        self.assertEqual(notes[1]['y'],1024)
        self.o.floor_group='Detailed'; self.o.floor_band=self.o.survey_band(1024)
        self.assertIs(self.o.nearest_note(),notes[1])
    def test_route_filter_does_not_bridge_floors(self):
        points=[[0,0,-1024,1,0],[1,0,1024,1,1],[2,0,3072,1,2],[3,0,0,1,3],[4,0,256,1,4]]
        self.o.floor_group='Broad'
        self.assertEqual(list(route_edges(points,'all',floor_filter=lambda y:self.o.survey_band(y)==0)),[(points[0],points[1]),(points[3],points[4])])
        self.assertEqual(band(768),1024)
        self.assertEqual(list(route_edges(points,'all',0)),[(points[3],points[4])])

    def test_both_directions_from_overview_at_each_group(self):
        for mode in m.FLOOR_GROUPS:
            self.o.floor_group=mode
            bands=self.o.survey_bands()
            for i,y in enumerate(bands):
                self.o.last_player=m.Player(-99999,y,-99999,0,1)
                for d in (-1,1):
                    self.o.floor_band=None
                    self.o.step_floor(d)
                    self.assertEqual(self.o.floor_band,bands[max(0,min(len(bands)-1,i+d))])
    def test_live_elevation_tolerance_symmetric(self):
        for mode,t in m.ELEVATION_TOLERANCES.items():
            self.o.floor_group=mode
            for y,expected in [(-t-256,'higher'),(-t,'level'),(-256,'level'),(0,'level'),(256,'level'),(t,'level'),(t+256,'lower')]:
                c=m.Cell(1024,0,y,y-1024,255,255,2)
                self.assertEqual(m.elevation(c,0,self.o.elevation_tolerance()),expected)
    def test_selected_lower_floor_not_filtered_by_player_room_or_height(self):
        p=self.o.last_player
        cells=[m.Cell(0,0,0,-1024,255,255,1),m.Cell(0,0,6144,5120,255,255,2)]
        self.o.tracker.cells=cells; self.o.floor_group='Balanced'; self.o.step_floor(1)
        chosen=self.o.floor_band
        self.assertEqual(chosen,6144)
        visible=m.display_layer([c for c in cells if self.o.survey_band(c.floor)==chosen],p,'all',chosen,self.o.elevation_tolerance(),selected_floor=True)
        self.assertEqual(list(visible.values()),[cells[1]])
