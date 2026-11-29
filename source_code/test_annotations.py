import tempfile, unittest
from pathlib import Path
from types import SimpleNamespace
import minimap as m

class NotesTests(unittest.TestCase):
    def test_persistence_and_separation(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'annotations.json'; a=m.Notes(path)
            a.add('TR1:1:5',1.2,3.8,0,'Return later'); a.add('TR2:1:5',50,60,10,'Locked door')
            b=m.Notes(path); self.assertEqual(b.get('TR1:1:5'),[{'x':1,'z':4,'y':0,'text':'Return later'}]); self.assertEqual(len(b.get('TR2:1:5')),1)
            b.get('TR1:1:5')[0]['text']='Edited'; b.save(); self.assertEqual(m.Notes(path).get('TR1:1:5')[0]['text'],'Edited')
            b.get('TR1:1:5').clear(); b.save(); self.assertFalse(m.Notes(path).get('TR1:1:5')); self.assertTrue(m.Notes(path).get('TR2:1:5'))
    def test_chord_hold_and_release(self):
        p=m.Pad(); self.assertFalse(p.chord(0x40,0,True)); self.assertFalse(p.chord(0xc0,1,True)); self.assertFalse(p.chord(0xc0,1.5,True)); self.assertTrue(p.chord(0xc0,2,True)); self.assertFalse(p.chord(0xc0,4,True)); self.assertFalse(p.chord(0xc0,5,False)); self.assertFalse(p.chord(0xc0,6,True)); self.assertFalse(p.chord(0,7,True)); self.assertFalse(p.chord(0xc0,8,True)); self.assertTrue(p.chord(0xc0,9,True))
    def test_controller_disabled_during_play(self):
        o=m.Overlay.__new__(m.Overlay); o.pad_enabled=True; o.survey_shortcut=m.SurveyShortcut(); o.editing=False
        o.pad=SimpleNamespace(poll=lambda: self.fail('Controller should not be polled during normal gameplay'))
        o.controller(True,False)
    def test_projection_click(self):
        o=m.Overlay.__new__(m.Overlay); o.editing=True; o.pad_text=None; o.projection=(200,200,1000,2000,.5); o.view_bounds=(10,10,390,390); o.note_click(SimpleNamespace(x=250,y=150)); self.assertEqual(o.cursor,(1100,2100))
        o.note_click(SimpleNamespace(x=0,y=0)); self.assertEqual(o.cursor,(1100,2100))
    def test_cursor_navigation(self):
        o=m.Overlay.__new__(m.Overlay); o.editing=True; o.projection=(200,200,0,0,.5); o.cursor=(0,0); o.pan_x=o.pan_z=0; o.view_bounds=(10,10,390,390)
        o.move_cursor(20,30); self.assertEqual(o.cursor,(40,60)); self.assertEqual((o.pan_x,o.pan_z),(0,0))
        o.move_cursor(200,0); self.assertGreater(o.pan_x,0)

if __name__=='__main__': unittest.main()

class PadTextTests(unittest.TestCase):
    def test_controller_typing(self):
        t=m.PadText(); t.choose(); self.assertEqual(t.text,'a'); t.move(1,0); t.caps=True; t.choose(); self.assertEqual(t.text,'aB'); t.append(' '); t.backspace(); self.assertEqual(t.text,'aB'); t.move(0,-1); self.assertEqual(t.row,5)
    def test_limit(self):
        t=m.PadText('x'*99); t.choose(); t.choose(); self.assertEqual(len(t.text),100)

class ModalNoteTests(unittest.TestCase):
    def test_modal_tick_only_reschedules(self):
        o=m.Overlay.__new__(m.Overlay); o.note_dialog=True
        scheduled=[]; o.root=SimpleNamespace(after=lambda ms,fn: scheduled.append((ms,fn)))
        o.tick()
        self.assertEqual(scheduled,[(40,o.tick)])

    def test_note_dialog_guard_and_result(self):
        from unittest.mock import patch
        o=m.Overlay.__new__(m.Overlay); o.editing=True; o.cursor=(1,2)
        o.note_dialog=False; o.pad_text=None; o.root=object(); o.preset_index=0
        o.tracker=SimpleNamespace(level_key='test'); o.nearest_note=lambda: None
        results=[]; o.commit_note=lambda *args: results.append(args)
        def ask(title,prompt,**kwargs):
            self.assertTrue(o.note_dialog); self.assertEqual(title,'Field note'); return 'hello'
        with patch('tkinter.simpledialog.askstring',side_effect=ask): o.edit_note()
        self.assertFalse(o.note_dialog); self.assertEqual(results,[('hello',None,'test')])

class MousePanTests(unittest.TestCase):
    def setUp(self):
        self.o=m.Overlay.__new__(m.Overlay); o=self.o
        o.editing=True; o.pad_text=None; o.note_dialog=False; o.projection=(200,200,1000,2000,.5); o.view_bounds=(10,10,390,390); o.pan_x=o.pan_z=0; o.cursor=(1000,2000)
        self.edits=[]; o.edit_note=lambda: self.edits.append(o.cursor)
    def e(self,x,y): return SimpleNamespace(x=x,y=y)
    def test_drag_at_fit_zoom(self):
        o=self.o; o.atlas_zoom=1.; o.start_left_drag(self.e(200,200)); o.drag_left(self.e(240,230)); o.finish_left_drag(self.e(250,220))
        self.assertEqual((o.pan_x,o.pan_z),(-100,40)); self.assertEqual(o.cursor,(1000,2000)); self.assertFalse(self.edits)
    def test_click_and_double_click(self):
        o=self.o; o.start_left_drag(self.e(250,150)); o.finish_left_drag(self.e(251,150)); self.assertEqual(o.cursor,(1102,2100)); self.assertEqual(o.pan_x,0)
        o.start_double_click(self.e(250,150)); o.finish_left_drag(self.e(250,150)); self.assertEqual(self.edits,[(1100,2100)])
    def test_double_click_drag_does_not_edit(self):
        o=self.o; o.start_double_click(self.e(200,200)); o.drag_left(self.e(250,200)); o.finish_left_drag(self.e(250,200)); self.assertFalse(self.edits); self.assertEqual(o.pan_x,-100)
    def test_middle_drag_and_release(self):
        o=self.o; o.start_drag(self.e(200,200)); o.drag_survey(self.e(220,180)); o.finish_drag(); o.drag_survey(self.e(250,150)); self.assertEqual((o.pan_x,o.pan_z),(-40,-40))
    def test_outside_and_modal(self):
        o=self.o; o.start_left_drag(self.e(1,1)); o.finish_left_drag(self.e(200,200)); o.note_dialog=True; o.start_left_drag(self.e(200,200)); o.drag_left(self.e(250,250)); o.finish_left_drag(self.e(250,250)); self.assertEqual((o.pan_x,o.pan_z),(0,0)); self.assertFalse(self.edits)


class FieldNoteSymbolTests(unittest.TestCase):
    def test_roundtrip_all_symbols_and_legacy(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'annotations.json'; notes=m.Notes(path)
            for i,symbol in enumerate(m.NOTE_SYMBOLS): notes.add('level',i*100,0,0,'',symbol)
            notes.add('other',10,20,0,'Old note')
            loaded=m.Notes(path)
            self.assertEqual([m.note_symbol(n) for n in loaded.get('level')],list(m.NOTE_SYMBOLS))
            self.assertEqual(loaded.get('other'),[{'x':10,'z':20,'y':0,'text':'Old note'}])
            self.assertEqual(m.note_symbol({'symbol':[]}), 'Pin')
    def test_quick_placement_retype_and_text_edit(self):
        with tempfile.TemporaryDirectory() as d:
            o=m.Overlay.__new__(m.Overlay); o.editing=True; o.pad_text=None; o.note_dialog=False
            o.notes=m.Notes(Path(d)/'annotations.json'); o.cursor=(100,200); o.tracker=SimpleNamespace(level_key='test')
            o.annotation_floor=lambda:0; o.audio_event=lambda *a:None
            o.nearest_note=lambda: next(iter(o.notes.get('test')),None)
            o.select_note_symbol(1); o.edit_note(quick=True)
            n=o.notes.get('test')[0]; self.assertEqual(m.note_symbol(n),'Lock'); self.assertEqual(n['text'],'')
            o.commit_note('Needs a key',n,'test'); o.select_note_symbol(5); o.edit_note(quick=True)
            self.assertEqual(len(o.notes.get('test')),1); self.assertEqual(n['text'],'Needs a key'); self.assertEqual(m.note_symbol(n),'Trap')
            o.commit_note(None,n,'test'); self.assertEqual(n['text'],'Needs a key')
            o.select_note_symbol(0); o.edit_note(quick=True); self.assertEqual(m.note_symbol(n),'Pin')
    def test_selection_does_not_change_while_typing(self):
        o=m.Overlay.__new__(m.Overlay); o.editing=True; o.pad_text=None; o.note_dialog=False
        o.select_note_symbol(2); o.pad_text=m.PadText(); o.select_note_symbol(4); self.assertEqual(o.current_note_symbol(),'Mystery')
    def test_mouse_symbol_strip(self):
        o=m.Overlay.__new__(m.Overlay); o.editing=True; o.pad_text=None; o.note_dialog=False
        o.symbol_hitboxes=[(10,100,30,120),(31,100,60,120)]; o.start_left_drag(SimpleNamespace(x=45,y=110))
        self.assertEqual(o.current_note_symbol(),'Lock'); self.assertIsNone(o.left_origin)
