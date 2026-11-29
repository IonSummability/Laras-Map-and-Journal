"""Synthetic survey editor and controller keyboard canvas checks (desktop/Xvfb)."""
import tkinter as tk
import tempfile
from pathlib import Path
from types import SimpleNamespace
import minimap as m

if __name__=='__main__':
    root=tk.Tk(); root.withdraw(); o=m.Overlay.__new__(m.Overlay); o.root=root; o.tk=tk; o.canvas=tk.Canvas(root); o.atlas=True; o.editing=True; o.atlas_mode='all'; o.shape='circle'; o.theme='auto'; o.fancy_border=True; o.zoom=20; o.paper=None; o.paper_size=None; o.font_metrics={}; o.labels=m.START_LABELS.copy(); o.pad_enabled=True; o.pad_text=None; o.last_input='controller'; o.preset_index=1; o.atlas_zoom=1.; o.pan_x=o.pan_z=0; o.cursor=None; o.projection=None; o.marker_master=False
    p=m.Player(0,0,0,0,1); o.last_player=p
    o.tracker=SimpleNamespace(cells=[m.Cell(x*1024,z*1024,0,-1024,255,255,1) for x in range(-5,7) for z in range(-4,7)],visited={1,2},room_total=5,identity=(0,1,100,5),level_key='TR1:1:5')
    with tempfile.TemporaryDirectory() as d:
        o.notes=m.Notes(Path(d)/'annotations.json'); o.notes.add(o.tracker.level_key,2048,1024,0,'Unsolved puzzle'); o.notes.add(o.tracker.level_key,-2048,-1024,0,'Return later')
        count=0
        for size in (480,648,972,1944):
            o.text_scales={"mini":100,"survey":160}; o.atlas_size=size; o.cursor=(2048,1024); o.projection=None
            for typing in (False,True):
                o.pad_text=m.PadText('The north passage needs a key. Return to this place after checking the other room.') if typing else None
                o.draw(p,'TR1 · Caves'); root.update_idletasks()
                texts=[(o.canvas.itemcget(i,'text'),o.canvas.bbox(i)) for i in o.canvas.find_all() if o.canvas.type(i)=='text']
                assert any('Symbol:' in t for t,b in texts)
                assert any('Unsolved puzzle' in t for t,b in texts)
                if typing: assert any(t=='Field note' for t,b in texts) and any(t=='Space' for t,b in texts)
                for t,b in texts:
                    assert 0<=b[0]<b[2]<=size and 0<=b[1]<b[3]<=size,(size,t,b)
                count+=1
        print(f'{count} survey/keyboard canvas layouts passed')
    root.destroy()
