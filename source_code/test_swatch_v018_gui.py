"""Legend swatches follow fitted font scaling on both maps."""
import tkinter as tk
from types import SimpleNamespace
import minimap as m
if __name__=='__main__':
    root=tk.Tk(); root.withdraw(); o=m.Overlay.__new__(m.Overlay); o.tk=tk; o.root=root; o.paper=None; o.paper_size=None; o.zoom=20; o.mode='nearby'; o.atlas_mode='all'; o.canvas=tk.Canvas(root); o.tracker=SimpleNamespace(cells=[m.Cell(0,0,0,-1024,255,255,1)],visited={1},room_total=5,identity=(0,1,100,5)); o.shape='square'; o.labels=m.START_LABELS.copy(); o.size=500; o.atlas_size=1600; o.editing=False
    for atlas in (False,True):
        o.atlas=atlas; widths=[]
        for scale in (70,100,160):
            o.text_scales={'mini':scale,'survey':scale}; o.draw(m.Player(100,0,100,0,1),'Caves'); root.update_idletasks(); items=o.canvas.find_withtag('elevation_swatch'); assert len(items)==3
            a=o.canvas.coords(items[0]); widths.append(a[2]-a[0]); assert all(o.canvas.coords(i)[2]-o.canvas.coords(i)[0]==widths[-1] for i in items)
        assert widths[0]<widths[1]<widths[2],widths
        print(('Survey' if atlas else 'Minimap')+' legend swatch widths:',widths)
    root.destroy()
