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
            o.atlas_size=size; o.cursor=(2048,1024); o.projection=None
            for typing, keyboard_scale in [(False,100), *((True,k) for k in (70,100,130,160))]:
                o.text_scales={"keyboard":keyboard_scale}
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
        # Shared symbol drawing: all six visible at close range, on both minimap shapes.
        o.atlas=False; o.editing=False; o.pad_text=None; o.size=500; o.mode='all'; o.zoom=20; o.show_field_notes=True
        o.notes.get(o.tracker.level_key).clear()
        for i,symbol in enumerate(m.NOTE_SYMBOLS): o.notes.add(o.tracker.level_key,(i-3)*1024,1024,0,'',symbol)
        o.notes.add(o.tracker.level_key,0,2048,8192,'Above','Lock')
        from expedition import NOTE_SHAPES
        expected=sum(1+len(NOTE_SHAPES[symbol]) for symbol in m.NOTE_SYMBOLS)
        for shape in ('circle','square'):
            o.shape=shape; o.mode='all'; o.draw(p,'TR1 · Caves')
            assert len(o.canvas.find_withtag('field_note_symbol'))==expected+1+len(NOTE_SHAPES['Lock'])
            o.mode='nearby'; o.draw(p,'TR1 · Caves'); assert len(o.canvas.find_withtag('field_note_symbol'))==expected
            o.show_field_notes=False; o.draw(p,'TR1 · Caves'); assert not o.canvas.find_withtag('field_note_symbol')
            o.show_field_notes=True
        o.atlas=True; o.editing=True; o.atlas_size=648; o.atlas_mode='all'; o.floor_band=0; o.cursor=(0,0); o.show_field_notes=False
        o.draw(p,'TR1 · Caves'); assert len(o.canvas.find_withtag('field_note_symbol'))==expected
        assert len(o.symbol_hitboxes)==6
        print('Field-note symbol rendering, elevation filtering, minimap toggle and selection strip verified')
        o.notes.get(o.tracker.level_key).clear()
        o.atlas_zoom=1.; o.draw(p,'TR1 · Caves'); _,_,ox,oz,_=o.projection
        o.notes.add(o.tracker.level_key,ox,oz,0,'','Lock')
        radii=[]
        for zoom in (1.,2.,4.,8.):
            o.atlas_zoom=zoom; o.draw(p,'TR1 · Caves')
            item=o.canvas.find_withtag('field_note_symbol')[0]
            x1,y1,x2,y2=o.canvas.coords(item); radii.append((x2-x1)/2)
        assert radii==[radii[0]*z for z in (1,2,4,8)],radii
        # Keep a short note centered in a large survey at every zoom level.
        o.atlas_size=1944; o.atlas_zoom=1.; o.draw(p,'TR1 · Caves')
        _,_,ox,oz,_=o.projection
        o.notes.get(o.tracker.level_key).clear()
        o.notes.add(o.tracker.level_key,ox,oz,0,'Key','Lock')
        from tkinter import font as tkfont
        measurements=[]
        for zoom in (1.,2.,4.,8.):
            o.pan_x=o.pan_z=0; o.atlas_zoom=zoom; o.draw(p,'TR1 · Caves')
            o.pan_x=200/o.projection[-1]; o.pan_z=-200/o.projection[-1]; o.draw(p,'TR1 · Caves')
            assert o.canvas.find_withtag('field_note_text'), (zoom,o.projection,o.view_bounds)
            item=o.canvas.find_withtag('field_note_text')[0]
            px=abs(int(tkfont.nametofont(o.canvas.itemcget(item,'font')).cget('size')))
            symbol=o.canvas.find_withtag('field_note_symbol')[0]
            x1,y1,x2,y2=o.canvas.coords(symbol)
            tx,ty=o.canvas.coords(item)
            assert o.canvas.itemcget(item,'anchor')=='w'
            assert abs(ty-(y1+y2)/2-(y2-y1)*0.25)<.01
            assert abs(tx-x2-2*zoom)<.01
            measurements.append((px,tx-x2,ty-(y1+y2)/2,(x2-x1)/2))
        assert all(all(abs(v-base*z)<.01 for v,base in zip(row,measurements[0])) for row,z in zip(measurements,(1,2,4,8))),measurements
        o.pan_x=o.pan_z=0
        print('Field-note font, offset and symbol scale together at 1x, 2x, 4x and 8x')
        # Player arrow and cursor share the map zoom, including their strokes.
        o.atlas_size=1944; o.cursor=(p.x,p.z); o.notes.get(o.tracker.level_key).clear()
        measures=[]
        for zoom in (1.,2.,4.,8.):
            o.atlas_zoom=zoom; o.pan_x=o.pan_z=0; o.draw(p,'TR1 · Caves')
            _,_,ox,oz,_=o.projection
            o.pan_x=p.x-ox; o.pan_z=p.z-oz; o.draw(p,'TR1 · Caves')
            row=[]
            for tag in ('player_arrow','player_halo','map_cursor'):
                item=o.canvas.find_withtag(tag)[0]; pts=o.canvas.coords(item)
                row.extend((max(pts[::2])-min(pts[::2]),max(pts[1::2])-min(pts[1::2]),float(o.canvas.itemcget(item,'width'))))
            measures.append(row)
        assert all(all(abs(v-base*z)<.01 for v,base in zip(row,measures[0])) for row,z in zip(measures,(1,2,4,8))),measures
        o.pan_x=o.pan_z=0
        print('Player arrow, halo and selection cursor scale at 1x, 2x, 4x and 8x')
        for size in (480,648,972,1944):
            o.atlas_size=size; o.atlas_zoom=1.; o.draw(p,'TR1 · Caves')
            for i, symbol in enumerate(m.NOTE_SYMBOLS):
                item=next(j for j in o.canvas.find_all() if o.canvas.type(j)=='text' and o.canvas.itemcget(j,'text')==f'{i+1} {symbol}')
                l,t,r,b=o.canvas.bbox(item); a,c,d,e=o.symbol_hitboxes[i]
                assert a<=l<r<=d and c<=t<b<=e,(size,symbol,(l,t,r,b),(a,c,d,e))
        print('Proportional symbol zoom and palette label bounds verified')
        # Stacked synthetic geometry: both directions must render their own
        # field notes and exclude Lara's arrow when she is on another floor.
        o.tracker.cells=[m.Cell(x*1024,z*1024,y,y-1024,255,255,r) for r,y in enumerate((-6144,0,6144),0) for x in range(-2,3) for z in range(-2,3)]
        o.floor_group='Balanced'; o.atlas_size=648; o.atlas_zoom=1.; o.pan_x=o.pan_z=0; o.cursor=(0,0)
        o.notes.get(o.tracker.level_key).clear()
        for y,text in [(-6144,'Upper floor'),(0,'Current floor'),(6144,'Lower floor')]:
            o.notes.add(o.tracker.level_key,0,0,y,text,'Pin')
        for direction,text,relative in [(1,'Lower floor','Below Lara'),(-1,'Upper floor','Above Lara')]:
            o.floor_band=None; o.atlas_mode='nearby'; o.step_floor(direction); o.draw(p,'TR3 · Jungle')
            assert [o.canvas.itemcget(i,'text') for i in o.canvas.find_withtag('field_note_text')]==[text]
            assert not o.canvas.find_withtag('player_arrow')
            assert any(relative in o.canvas.itemcget(i,'text') for i in o.canvas.find_all() if o.canvas.type(i)=='text')
        print('Actual Tk survey rendering verified for floors above and below Lara')
    root.destroy()
