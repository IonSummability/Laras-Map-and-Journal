"""Synthetic written-journal UI checks using Tk (desktop/Xvfb)."""
import tempfile, tkinter as tk
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import minimap as m

if __name__=='__main__':
    root=tk.Tk(); root.withdraw(); o=m.Overlay.__new__(m.Overlay); o.tk=tk; o.panel=root; o.field_window=None; o.field_flush=None; o.editing=False; o.game_hwnd=None
    def find(w, cls):
        if isinstance(w,cls): return w
        for child in w.winfo_children():
            result=find(child,cls)
            if result is not None: return result
    with tempfile.TemporaryDirectory() as d:
        o.field_journal=m.FieldJournal(Path(d)/'field_journal.json')
        o.tracker=SimpleNamespace(level_key='TR1:1:12',history=SimpleNamespace(levels={'TR1:1:12':set(),'TR2:2:30':set()}),expedition=SimpleNamespace(levels={}))
        o.open_field_journal(); root.update()
        w=o.field_window; editor=find(w,tk.Text); listing=find(w,tk.Listbox)
        assert listing.size()==2
        editor.insert('1.0','North door needs a key.\nSchlüssel suchen.'); root.update(); assert o.field_flush()
        listing.selection_clear(0,'end'); listing.selection_set(1); listing.event_generate('<<ListboxSelect>>'); root.update(); assert editor.get('1.0','end-1c')==''
        editor.insert('1.0','Other level'); root.update(); assert o.field_flush()
        listing.selection_clear(0,'end'); listing.selection_set(0); listing.event_generate('<<ListboxSelect>>'); root.update(); assert editor.get('1.0','end-1c')=='North door needs a key.\nSchlüssel suchen.'
        assert m.FieldJournal(o.field_journal.path).get('TR2:2:30')=='Other level'
        print('Written journal GUI: level selection, multiline input, saving and reloading passed')
    root.destroy()
