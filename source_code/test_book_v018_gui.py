"""Exercise the journal layout, controller keyboard and retained dimensions under Tk."""
import tempfile, tkinter as tk, time
from pathlib import Path
from types import SimpleNamespace
import minimap as m
class Pad:
    buttons=0
    def poll(self): return self.buttons,0,0

def descendants(w):
    for child in w.winfo_children():
        yield child
        yield from descendants(child)

def pump(root,seconds=.10):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        root.update(); time.sleep(.005)

if __name__=='__main__':
    root=tk.Tk(); root.withdraw(); o=m.Overlay.__new__(m.Overlay); o.root=root; o.tk=tk; o.panel=root; o.field_window=None; o.field_flush=None; o.editing=False; o.game_hwnd=None; o.pad=Pad(); o.survey_shortcut=m.SurveyShortcut(); o.pad_enabled=True; o.book_size=None
    with tempfile.TemporaryDirectory() as d:
        o.field_journal=m.FieldJournal(Path(d)/'field_journal.json'); o.tracker=SimpleNamespace(level_key='TR1:1:12',history=SimpleNamespace(levels={'TR1:1:12':set(),'TR2:2:30':set()}),expedition=SimpleNamespace(levels={}))
        o.open_field_journal(); pump(root); w=o.field_window
        editor=next(x for x in descendants(w) if isinstance(x,tk.Text)); canvas=next(x for x in descendants(w) if isinstance(x,tk.Canvas)); listing=next(x for x in descendants(w) if isinstance(x,tk.Listbox));
        for widget in (editor,canvas,listing): assert widget.winfo_width()>100 and widget.winfo_height()>100
        assert editor.winfo_rootx()>canvas.winfo_rootx()>listing.winfo_rootx()
        editor.focus_force(); pump(root)
        def press(b):
            o.pad.buttons=b; pump(root); o.pad.buttons=0; pump(root)
        press(0x8000); assert any(isinstance(x,tk.Label) and x.cget('text')=='a' and x.winfo_ismapped() for x in descendants(w))
        press(0x1000); press(0x8000); assert editor.get('1.0','end-1c')=='a'
        press(2); assert listing.curselection()==(1,)
        press(1); assert editor.get('1.0','end-1c')=='a'
        w.geometry('1000x600'); pump(root); expected=(w.winfo_width(),w.winfo_height()); press(0x2000); assert o.field_window is None and o.book_size==expected
        o.open_field_journal(); pump(root); assert (o.field_window.winfo_width(),o.field_window.winfo_height())==expected
        print('Journal: three columns, controller keyboard, page navigation, close and reopen size passed')
    root.destroy()
