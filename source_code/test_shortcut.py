import unittest
from types import SimpleNamespace
from unittest.mock import patch
import struct
import minimap as m

class ShortcutTests(unittest.TestCase):
    def run_steps(self, mode, sequence, first='View', second='R3'):
        sc=m.SurveyShortcut(mode,first,second); last=0; results=[]
        for t,buttons,active in sequence:
            results.append(sc.step(buttons,buttons&~last,active,t)); last=buttons
        return results
    def test_default_and_invalid(self):
        for sc in (m.SurveyShortcut(),m.SurveyShortcut(None,[],{})):
            self.assertEqual(sc.mode,'Disabled')
            self.assertEqual(sc.step(64,64,True,0),(False,64))
        self.assertNotEqual(m.SurveyShortcut('Button combination','A','A').first,m.SurveyShortcut('Button combination','A','A').second)
    def test_single(self):
        r=self.run_steps('Single button',[(0,0,1),(.1,32,1),(.2,32,1),(.3,0,1),(.4,0,1)])
        self.assertEqual(r,[(False,0),(False,0),(False,0),(True,0),(False,0)])
    def test_hold_short_and_long(self):
        r=self.run_steps(m.PAD_MODES[2],[(0,0,1),(.1,32,1),(.8,0,1),(1,32,1),(2.1,32,1),(2.2,0,1)])
        self.assertEqual(r[2],(False,32)); self.assertEqual(r[4],(False,0));self.assertEqual(r[-1],(True,0))
    def test_combo_both_order_and_staggered_release(self):
        for a,b in [(32,128),(128,32)]:
            r=self.run_steps(m.PAD_MODES[3],[(0,0,1),(.1,a,1),(.2,a|b,1),(.3,b,1),(.4,0,1)])
            self.assertEqual(r,[(False,0)]*4+[(True,0)])
    def test_partial_combo_preserves_editor_action(self):
        r=self.run_steps(m.PAD_MODES[3],[(0,0,1),(.1,32,1),(.2,0,1),(.3,128,1),(.4,0,1)])
        self.assertEqual(r[2],(False,32)); self.assertEqual(r[4],(False,128))
    def test_extra_button_cancels(self):
        r=self.run_steps(m.PAD_MODES[3],[(0,0,1),(.1,32,1),(.2,160,1),(.3,160|4096,1),(.4,0,1)])
        self.assertFalse(any(f for f,p in r)); self.assertEqual(r[3][1],160|4096)
    def test_focus_loss_and_reentry(self):
        r=self.run_steps(m.PAD_MODES[1],[(0,0,1),(.1,32,1),(.2,32,0),(.3,32,1),(.4,0,1),(.5,32,1),(.6,0,1)])
        self.assertEqual([x[0] for x in r],[False]*6+[True])
    def test_trigger_threshold_and_disconnect(self):
        p=m.Pad(); state=[128,0,0]; connected=[True]
        def read(i,b):
            if not connected[0]: return 1
            b.raw=struct.pack('<IHBBhhhh',0,state[2],state[0],state[1],0,0,0,0); return 0
        p.read=read
        self.assertEqual(p.poll()[0],0x10000); state[0]=100; self.assertEqual(p.poll()[0],0x10000)
        state[0]=95;self.assertEqual(p.poll()[0],0);state[1]=128;self.assertEqual(p.poll()[0],0x20000)
        connected[0]=False;self.assertEqual(p.poll()[0],0);self.assertFalse(p.connected)
    def test_disconnect_does_not_open(self):
        o=m.Overlay.__new__(m.Overlay);o.survey_shortcut=m.SurveyShortcut('Single button','View');o.pad_enabled=True;o.editing=False;o.atlas=False;o.note_dialog=False;o.pad_text=None
        state=[0];o.pad=SimpleNamespace(previous=0,connected=True,poll=lambda:(state[0],0,0));calls=[];o.begin_edit=lambda:calls.append('open')
        o.controller(True,False);state[0]=32;o.controller(True,False);o.pad.connected=False;state[0]=0;o.controller(True,False);self.assertEqual(calls,[])
