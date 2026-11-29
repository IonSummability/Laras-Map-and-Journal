"""Persistent survey snapshots and segmented expedition routes."""
import json, math, time, os, logging
from pathlib import Path
from html import escape

TILE=1024

def band(y,width=1024): return math.floor((y+width/2)/width)*width

# Shared, resolution-independent field-note pictograms. Coordinates are normalized.
NOTE_SYMBOLS=('Pin','Lock','Mystery','Enemy','Item','Trap')
NOTE_SHAPES={
    'Pin': [('dot',(-.78,-.78,.78,.78))],
    'Lock': [('line',(-.48,-.05,-.48,-.55,-.25,-.78,.25,-.78,.48,-.55,.48,-.05)),('rect',(-.72,-.06,.72,.72)),('dot',(-.12,.18,.12,.43))],
    'Mystery': [('line',(-.45,-.43,-.32,-.72,.18,-.78,.48,-.52,.47,-.23,0,.1,0,.28)),('dot',(-.12,.52,.12,.76))],
    'Enemy': [('line',(-.68,.22,-.78,-.75,-.3,-.48,.3,-.48,.78,-.75,.68,.22,.38,.72,-.38,.72,-.68,.22)),('dot',(-.48,-.22,-.15,.06)),('dot',(.15,-.22,.48,.06)),('line',(-.29,.34,-.12,.49,0,.34,.12,.49,.29,.34))],
    'Item': [('line',(-.65,.69,-.79,.52,.12,-.38,.08,-.65,.39,-.81,.26,-.46,.46,-.27,.77,-.44,.68,-.08,.38,.05,-.52,.77,-.65,.69))],
    'Trap': [('line',(-.82,.7,0,-.8,.82,.7,-.82,.7)),('line',(0,-.36,0,.17)),('dot',(-.12,.36,.12,.56))],
}

def note_symbol(note):
    value=note.get('symbol','Pin')
    return value if isinstance(value,str) and value in NOTE_SYMBOLS else 'Pin'

def draw_note_symbol(canvas,x,y,r,symbol,ink,bg):
    symbol=note_symbol({'symbol':symbol}); col='#943e30'; tag=('field_note_symbol',)
    canvas.create_oval(x-r,y-r,x+r,y+r,fill=bg,outline=ink,width=1,tags=tag)
    for kind,coords in NOTE_SHAPES[symbol]:
        pts=[(x if i%2==0 else y)+v*r for i,v in enumerate(coords)]
        if kind=='dot': canvas.create_oval(*pts,fill=col,outline='',tags=tag)
        elif kind=='rect': canvas.create_rectangle(*pts,outline=col,width=max(1,round(r*.19)),tags=tag)
        else: canvas.create_line(*pts,fill=col,width=max(1,round(r*.19)),capstyle='round',joinstyle='round',tags=tag)

def note_svg(x,y,r,symbol,ink,bg):
    parts=[f'<circle cx="{x}" cy="{y}" r="{r}" fill="{bg}" stroke="{ink}"/>']
    for kind,coords in NOTE_SHAPES[note_symbol({'symbol':symbol})]:
        pts=[(x if i%2==0 else y)+v*r for i,v in enumerate(coords)]
        if kind=='dot':
            a,b,c,d=pts; parts.append(f'<ellipse cx="{(a+c)/2}" cy="{(b+d)/2}" rx="{(c-a)/2}" ry="{(d-b)/2}" fill="#943e30"/>')
        elif kind=='rect':
            a,b,c,d=pts; parts.append(f'<rect x="{a}" y="{b}" width="{c-a}" height="{d-b}" fill="none" stroke="#943e30"/>')
        else:
            pairs=' '.join(f'{pts[i]},{pts[i+1]}' for i in range(0,len(pts),2)); parts.append(f'<polyline points="{pairs}" fill="none" stroke="#943e30" stroke-width="{max(1,r*.19)}" stroke-linejoin="round" stroke-linecap="round"/>')
    return ''.join(parts)

class Expedition:
    def __init__(self,path):
        self.path=Path(path); self.levels={}; self.last=None; self.dirty=False; self.saved=0
        try:
            data=json.loads(self.path.read_text(encoding='utf-8'))
            if data.get('version')==1 and isinstance(data.get('levels'),dict): self.levels=data['levels']
        except FileNotFoundError: pass
        except (ValueError,OSError,AttributeError): logging.warning('Cannot read expedition journal')
    def entry(self,k): return self.levels.setdefault(k,{'rooms':{},'route':[]})
    def break_route(self): self.last=None
    def record(self,k,p,identity,reference,now):
        e=self.entry(k); route=e['route']; point=[p.x,p.z,reference,p.room,round(time.time())]
        if self.last:
            oldk,oldid,prev,oldtime=self.last
            distance=math.hypot(p.x-prev[0],p.z-prev[1])
            split=k!=oldk or identity!=oldid or now-oldtime>2 or distance>2048 or abs(reference-prev[2])>2048
            if not split and distance<256 and p.room==prev[3] and band(reference)==band(prev[2]):
                self.last=(k,identity,prev,now); return
        else: split=True
        if split and route and route[-1] is not None: route.append(None)
        route.append(point); self.last=(k,identity,point,now); self.dirty=True
    def snapshot(self,k,cells,visited,total,markers):
        e=self.entry(k); rooms={}
        for c in cells: rooms.setdefault(str(c.room),[]).append([c.x,c.z,c.floor,c.ceiling,c.pit,c.sky,c.room])
        e['rooms'].update(rooms); e['visited']=sorted(visited); e['total']=total
        # Replace marker snapshots only for rooms scanned in this geometry window.
        previous=[o for o in e.get('markers',[]) if str(o[3]) not in rooms]
        e['markers']=previous+[[o.x,o.z,o.y,o.room,o.category] for o in markers if str(o.room) in rooms]
        self.dirty=True
    def save(self,force=False):
        if not self.dirty or (not force and time.monotonic()-self.saved<10): return
        tmp=self.path.with_suffix('.tmp')
        try:
            tmp.write_text(json.dumps({'version':1,'levels':self.levels},separators=(',',':')),encoding='utf-8'); os.replace(tmp,self.path); self.dirty=False; self.saved=time.monotonic()
        except OSError: logging.exception('Cannot save expedition journal')
    def clear_route(self,k):
        if k not in self.levels: return
        self.levels[k]['route']=[]
        if self.last and self.last[0]==k: self.break_route()
        self.dirty=True; self.save(True)
    def clear(self,k): self.levels.pop(k,None); self.break_route(); self.dirty=True; self.save(True)

def route_edges(points,mode,reference=None,floor_filter=None):
    if mode=='off': return
    points=points[-100:] if mode=='recent' else points
    prev=None
    for p in points:
        if p is None or (reference is not None and abs(p[2]-reference)>512) or (floor_filter is not None and not floor_filter(p[2])): prev=None; continue
        if prev is not None: yield prev,p
        prev=p

def archive_svg(entry,notes,title,palette):
    cells=[c for room in entry.get('rooms',{}).values() for c in room]
    if not cells: return None
    x0=min(c[0] for c in cells); x1=max(c[0]+TILE for c in cells); z0=min(c[1] for c in cells); z1=max(c[1]+TILE for c in cells)
    s=min(920/max(TILE,x1-x0),780/max(TILE,z1-z0)); ox=500-(x1-x0)*s/2; oy=490-(z1-z0)*s/2
    def xy(x,z): return ox+(x-x0)*s,oy+(z1-z)*s
    base,ink,rule,border,inner,colors=palette; bg='#'+''.join(f'{v:02x}' for v in base)
    parts=[f'<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="1000" viewBox="0 0 1000 1000"><rect width="1000" height="1000" fill="{bg}"/><rect x="12" y="12" width="976" height="976" fill="none" stroke="{border}" stroke-width="3"/><rect x="20" y="20" width="960" height="960" fill="none" stroke="{inner}"/><text x="500" y="48" text-anchor="middle" font-family="Georgia" font-size="25" fill="{ink}">{escape(title)}</text>']
    # Overview: higher sectors paint last, with separate floor browsing in live survey.
    for c in sorted(cells,key=lambda c:c[2],reverse=True):
        x,y=xy(c[0],c[1]+TILE); parts.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{TILE*s:.2f}" height="{TILE*s:.2f}" fill="{colors[1]}" stroke="{rule}" stroke-width=".45"/>')
    for a,b in route_edges(entry.get('route',[]),'all'):
        x,y=xy(*a[:2]); u,v=xy(*b[:2]); parts.append(f'<path d="M{x:.2f} {y:.2f}L{u:.2f} {v:.2f}" stroke="#844b34" stroke-width="1.7" stroke-dasharray="2 4"/>')
    for x,z,y,r,cat in entry.get('markers',[]):
        u,v=xy(x,z); parts.append(f'<circle cx="{u:.2f}" cy="{v:.2f}" r="4" fill="{bg}" stroke="{ink}"/><text x="{u+6:.2f}" y="{v:.2f}" font-size="10" fill="{ink}">{escape(cat)}</text>')
    for n in notes:
        x,y=xy(n['x'],n['z']); parts.append(note_svg(x,y,8,note_symbol(n),ink,bg)+f'<text x="{x+10:.2f}" y="{y+12:.2f}" font-family="Georgia" font-style="italic" font-size="13" fill="{ink}">{escape(n["text"])}</text>')
    parts.append(f'<text x="500" y="965" text-anchor="middle" font-family="Georgia" font-size="15" fill="{ink}">{len(entry.get("visited",[]))} / {entry.get("total",0)} rooms recorded · Last observed survey</text></svg>'); return ''.join(parts)


def draw_book_map(canvas,entry,notes,palette):
    """Render the archived overview directly in the book; no external browser."""
    canvas.delete('all'); base,ink,rule,border,inner,colors=palette
    bg='#'+''.join(f'{v:02x}' for v in base); canvas.configure(bg=bg)
    w=max(1,canvas.winfo_width()); h=max(1,canvas.winfo_height())
    cells=[c for room in entry.get('rooms',{}).values() for c in room]
    if not cells:
        canvas.create_text(w/2,h/2,text='No recorded survey yet',fill=ink,font=('Georgia',12)); return
    x0=min(c[0] for c in cells); x1=max(c[0]+TILE for c in cells); z0=min(c[1] for c in cells); z1=max(c[1]+TILE for c in cells)
    scale=min(max(1,w-32)/(x1-x0),max(1,h-48)/(z1-z0)); ox=(w-(x1-x0)*scale)/2; oy=(h-(z1-z0)*scale)/2
    def xy(x,z): return ox+(x-x0)*scale,oy+(z1-z)*scale
    canvas.create_rectangle(5,5,w-5,h-5,outline=border)
    for c in sorted(cells,key=lambda c:c[2],reverse=True):
        a,b=xy(c[0],c[1]+TILE); canvas.create_rectangle(a,b,a+TILE*scale,b+TILE*scale,fill=colors[1],outline=rule,width=1)
    for a,b in route_edges(entry.get('route',[]),'all'):
        canvas.create_line(*xy(*a[:2]),*xy(*b[:2]),fill='#844b34',dash=(2,4))
    for x,z,y,r,cat in entry.get('markers',[]):
        a,b=xy(x,z); canvas.create_oval(a-3,b-3,a+3,b+3,fill=bg,outline=ink)
    for n in notes:
        a,b=xy(n['x'],n['z']); draw_note_symbol(canvas,a,b,7,note_symbol(n),ink,bg)
        canvas.create_text(a+9,b+7,text=n['text'],anchor='nw',fill=ink,font=('Georgia',9,'italic'),width=max(30,min(130,w-a-8)))
    canvas.create_text(w/2,h-12,text='Last recorded survey',fill=ink,font=('Georgia',9))
