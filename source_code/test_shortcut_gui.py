"""Exercise the real settings UI, without Windows game APIs, using Tk/Xvfb."""
import json, tempfile, tkinter as tk
from tkinter import ttk
from pathlib import Path
import minimap as m

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as d:
        m.ROOT=Path(d)
        for name in ('ancestor','getstyle','setstyle','showwin','set_region'):
            setattr(m,name,lambda *a:1)
        def make(scale):
            class Proxy:
                @staticmethod
                def Tk():
                    root=tk.Tk(); root.tk.call('tk','scaling',scale); return root
                def __getattr__(self,k): return getattr(tk,k)
            return m.Overlay(Proxy())
        def walk(widget):
            for child in widget.winfo_children():
                yield child; yield from walk(child)
        settings=m.ROOT/'settings.json'; checks=0
        for scale in (1.,1.333,2.,3.,4.):
            settings.write_text(json.dumps({'gamepad_l3':True,'unrelated_setting':'keep'}))
            o=make(scale); o.root.update()
            assert o.survey_shortcut.mode=='Disabled'
            assert o.floor_group=='Balanced'
            assert str(o.shortcut_first_box.cget('state'))=='disabled' and str(o.shortcut_second_box.cget('state'))=='disabled'
            assert tuple(o.control_nav)==('Map','Appearance','Journal','Markers','Audio','Expedition')
            for name, button in o.control_nav.items():
                button.invoke(); o.root.update()
                assert o.control_page==name
                assert str(button.cget('style'))=='LMJ.Active.TButton'
                canvas,pane=o.control_canvases[name]
                assert canvas.winfo_width()>0 and canvas.winfo_height()>0
                assert pane.winfo_height()>=pane.winfo_reqheight()-2
                for w in walk(pane):
                    if w.winfo_ismapped():
                        assert w.winfo_width()>=w.winfo_reqwidth()-2,(scale,name,str(w),w.winfo_width(),w.winfo_reqwidth())
                        assert w.winfo_height()>=w.winfo_reqheight()-2,(scale,name,str(w),w.winfo_height(),w.winfo_reqheight())
                canvas.yview_moveto(1); o.root.update()
                assert canvas.yview()[1]>=.99
                canvas.yview_moveto(0)
                checks+=1
            o.shortcut_mode_var.set(m.PAD_MODES[3]); o.shortcut_first_var.set('LT'); o.shortcut_second_var.set('R3'); o.set_pad(); o.root.update()
            assert str(o.shortcut_first_box.cget('state'))=='readonly' and str(o.shortcut_second_box.cget('state'))=='readonly'
            assert 'LT' not in o.shortcut_second_box.cget('values')
            o.floor_group_var.set('Broad'); o.set_floor_group('Broad'); assert o.floor_band is None
            saved=json.loads(settings.read_text()); assert saved['floor_group']=='Broad'; assert saved['gamepad_shortcut']==dict(mode=m.PAD_MODES[3],first='LT',second='R3'); assert saved['unrelated_setting']=='keep' and 'gamepad_l3' not in saved
            o.root.destroy(); o=make(scale); o.root.update()
            assert o.floor_group=='Broad' and o.floor_group_var.get()=='Broad'
            assert o.survey_shortcut.mask==(0x10000|0x80) and o.survey_shortcut.mode==m.PAD_MODES[3]
            o.shortcut_mode_var.set(m.PAD_MODES[2]); o.set_pad(); assert str(o.shortcut_second_box.cget('state'))=='disabled'
            o.root.destroy()
        print(f'{checks} control panel layouts passed; shortcut settings and legacy migration verified at 5 scaling factors')
