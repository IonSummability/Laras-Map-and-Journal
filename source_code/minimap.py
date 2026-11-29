"""TRR MiniMap experimental read-only overlay. Windows x64, Python 3.9+.
Memory offsets adapted from Burn's TRR Multiplayer (GPL-3.0); see NOTICE.
"""
import ctypes as C
from ctypes import wintypes as W
from dataclasses import replace
import math, os, struct, time, logging, sys, json, random
from dataclasses import dataclass
from pathlib import Path
from journal_audio import Audio
from expedition import Expedition, band, route_edges, archive_svg, NOTE_SYMBOLS, note_symbol, draw_note_symbol

PROFILES = {
    0: ('tomb1.dll', 0x105ab8, 0x33ea90, 0x420d68, 0x420c30, 24),
    1: ('tomb2.dll', 0x15e228, 0x37ae30, 0x45d160, 0x432fb0, 63),
    2: ('tomb3.dll', 0x1b782c, 0x3d4d30, 0x494f60, 0x494090, 63),
}
# Public Steam Challenge Mode Update 4 tables from upstream GPL source.
STEAM_PROFILES = {
    0: PROFILES[0],
    1: ('tomb2.dll', 0x15f208, 0x37cbb0, 0x45eee0, 0x434d30, 63),
    2: ('tomb3.dll', 0x1b882c, 0x3d6ad0, 0x496d00, 0x495e30, 63),
}
STEAM_ENTITY_PROFILES=((0x420d78,0x3f06c8),(0x532700,0x434d34),(0x4c0d28,0x495eb4))
STEAM_CAMERA=(0x2cb8ae,0x3099ae,0x3638ee)
LEGACY_CAMERA=(0x2cb8ae,0x307c2e,0x361b4e)
GAME_RVA = 0xf0438
PHOTO_RVA = 0x38f774

def engine_snapshot(r,profile):
    name,lv,lara,rooms,count,menu=profile
    level=r.integer(r.global_at(name,lv,4))
    if level<0 or level==menu or level>255: raise ReadError('No playable level')
    pptr=r.pointer(r.global_at(name,lara,8)); arr=r.pointer(r.global_at(name,rooms,8)); n=r.short(r.global_at(name,count,2))
    if not ptr_ok(pptr) or not ptr_ok(arr) or not 1<=n<=4096: raise ReadError('Level not ready')
    p=Player.parse(r.read(pptr,0x6a))
    if not 0<=p.room<n or max(abs(p.x),abs(p.y),abs(p.z))>100000000: raise ReadError('Invalid Lara snapshot')
    room=Room.parse(r.read(arr+p.room*ROOM_SIZE,ROOM_SIZE),0)
    if not room.valid() or not room.near(p,TILE*2): raise ReadError('Lara/current room bounds do not agree')
    return level,arr,n,p

def choose_profile(r,g):
    for variant,profile in [('steam',STEAM_PROFILES[g]),('legacy',PROFILES[g])]:
        try: return variant,profile,engine_snapshot(r,profile)
        except (ReadError,ValueError,struct.error): pass
    raise ReadError('No supported engine snapshot')

ROOM_SIZE, SECTOR_SIZE, TILE = 0xa8, 12, 1024
ROOT = Path(sys.executable).resolve().parent if getattr(sys,"frozen",False) else Path(__file__).resolve().parent
SIZE = 500
MIN_SIZE, MAX_SIZE = 300, 1000
OPACITY = .91
DEFAULT_MAP_ZOOM = 20.0
START_ZOOM = DEFAULT_MAP_ZOOM
START_MODE = 'nearby'
START_SHAPE = 'square'
START_THEME = 'auto'
START_LABELS = {'header': True, 'elevation': True, 'exploration': True, 'large_text': True, 'compass': True, 'vertical_links': False}
START_ROTATION = 'fixed'
START_BORDER = True
THEMES = {
    'parchment': ((211,183,137),'#50351f','#90683c','#75502e','#ae8553',('#bf8a43','#a18454','#74858a')),
    'cavern': ((178,183,181),'#303b3d','#697779','#48575a','#899596',('#a68b62','#858f8e','#667e98')),
    'jungle': ((184,190,145),'#34452c','#73834d','#52613b','#9ca66b',('#b19a57','#788b59','#668b91')),
    'sandstone': ((222,193,145),'#624323','#a77b45','#866033','#c3a16b',('#c18b48','#ae9368','#82939b')),
    'snow': ((207,216,218),'#384c56','#81939b','#536873','#a1b4bc',('#b89b6e','#97a8ae','#758eaa')),
    'atlantean': ((193,155,136),'#58342c','#936653','#74483c','#b28a75',('#be985b','#a77967','#778a91')),
    'industrial': ((181,188,194),'#34434d','#73828c','#52636e','#929fa8',('#b29a71','#82939e','#657f9b')),
}
# IDs from Burn's TRR Multiplayer game.js, cross-checked against the
# Remastered campaign lists at tombraiders.net/stella/savegame/TRRsaves.html.
# Explicit ID mapping avoids TR3's selectable region order and UB's reordered campaign.
LEVELS = {
    0: [
        ("Croft Manor", 'manor'), ("Caves", 'cavern'), ("City of Vilcabamba", 'jungle'),
        ("Lost Valley", 'jungle'), ("Tomb of Qualopec", 'sandstone'),
        ("St. Francis' Folly", 'parchment'), ("Colosseum", 'parchment'), ("Palace Midas", 'parchment'),
        ("The Cistern", 'water'), ("Tomb of Tihocan", 'parchment'), ("City of Khamoon", 'sandstone'),
        ("Obelisk of Khamoon", 'sandstone'), ("Sanctuary of the Scion", 'sandstone'),
        ("Natla's Mines", 'cavern'), ("Atlantis", 'atlantean'), ("The Great Pyramid", 'atlantean'),
        ("Return to Egypt", 'sandstone'), ("Temple of the Cat", 'sandstone'),
        ("Atlantean Stronghold", 'atlantean'), ("The Hive", 'atlantean')],
    1: [
        ("Croft Manor", 'manor'), ("The Great Wall", 'jungle'), ("Venice", 'venice'),
        ("Bartoli's Hideout", 'venice'), ("Opera House", 'venice'), ("Offshore Rig", 'industrial'),
        ("Diving Area", 'industrial'), ("40 Fathoms", 'water'), ("Wreck of the Maria Doria", 'water'),
        ("Living Quarters", 'water'), ("The Deck", 'water'), ("Tibetan Foothills", 'snow'),
        ("Barkhang Monastery", 'parchment'), ("Catacombs of the Talion", 'cavern'), ("Ice Palace", 'snow'),
        ("Temple of Xian", 'sandstone'), ("Floating Islands", 'jade'), ("Dragon's Lair", 'jade'),
        ("Home Sweet Home", 'manor'), ("The Cold War", 'snow'), ("Fool's Gold", 'industrial'),
        ("Furnace of the Gods", 'sandstone'), ("Kingdom", 'jungle'), ("Nightmare in Vegas", 'venice')],
    2: [
        ("Croft Manor", 'manor'), ("Jungle", 'jungle'), ("Temple Ruins", 'jungle'),
        ("River Ganges", 'jungle'), ("Caves of Kaliya", 'cavern'), ("Coastal Village", 'jungle'),
        ("Crash Site", 'jungle'), ("Madubu Gorge", 'jungle'), ("Temple of Puna", 'sandstone'),
        ("Thames Wharf", 'urban'), ("Aldwych", 'urban'), ("Lud's Gate", 'urban'), ("City", 'urban'),
        ("Nevada Desert", 'sandstone'), ("High Security Compound", 'industrial'), ("Area 51", 'industrial'),
        ("Antarctica", 'snow'), ("RX-Tech Mines", 'snow'), ("Lost City of Tinnos", 'cavern'),
        ("Meteorite Cavern", 'atlantean'), ("All Hallows", 'urban'), ("Highland Fling", 'moor'),
        ("Willard's Lair", 'cavern'), ("Shakespeare Cliff", 'industrial'), ("Sleeping with the Fishes", 'water'),
        ("It's a Madhouse!", 'venice'), ("Reunion", 'atlantean')]
}
THEMES.update({
    'water': ((166,185,184),'#324c50','#6a8583','#496663','#a1b7b2',('#b69a65','#879f98','#6f8fa4')),
    'venice': ((211,179,156),'#573d32','#a07860','#785446','#c3a08a',('#c49a59','#a78b75','#8798a0')),
    'jade': ((164,185,157),'#304b40','#748c6f','#476a53','#a0b49a',('#b5a16b','#849b79','#7795a0')),
    'urban': ((176,172,166),'#3c3937','#77736b','#55524b','#a29b91',('#a68b66','#928b7f','#70828f')),
    'moor': ((182,190,164),'#414b37','#778363','#586449','#a0ad90',('#b4a16e','#89967a','#748b96')),
    'manor': ((221,201,163),'#59432c','#a48b60','#80643f','#c5b18a',('#b99458','#ad9874','#80939c')),
})
def level_info(identity):
    if identity:
        game,level=identity[:2]
        entries=LEVELS.get(game,())
        if 0<=level<len(entries): return entries[level]
    return None, 'parchment'

def theme_for(identity, preference='auto'):
    return preference if preference in THEMES else level_info(identity)[1]

def map_transform(yaw, rotation):
    # +Z is map north; Lara yaw 0 faces +Z. Positive yaw faces +X.
    a=yaw*math.tau/65536 if rotation=='player' else 0.
    co,si=math.cos(a),math.sin(a)
    return lambda x,y: (co*x+si*y,-si*x+co*y)

def clip_polygon(points, planes):
    # Convex viewport, expressed as ax+by<=d. Keeps rotated sectors out of label bands.
    for a,b,d in planes:
        if not points: break
        result=[]; prev=points[-1]; pv=d-a*prev[0]-b*prev[1]
        for cur in points:
            cv=d-a*cur[0]-b*cur[1]
            if (pv>=0)!=(cv>=0):
                t=pv/(pv-cv); result.append((prev[0]+t*(cur[0]-prev[0]),prev[1]+t*(cur[1]-prev[1])))
            if cv>=0: result.append(cur)
            prev,pv=cur,cv
        points=result
    return points

def clip_segment(p,q,planes):
    lo,hi=0.,1.; dx=q[0]-p[0]; dy=q[1]-p[1]
    for a,b,d in planes:
        v=d-a*p[0]-b*p[1]; k=a*dx+b*dy
        if abs(k)<1e-10:
            if v<0: return None
        elif k>0: hi=min(hi,v/k)
        else: lo=max(lo,v/k)
        if lo>hi: return None
    return (p[0]+lo*dx,p[1]+lo*dy,p[0]+hi*dx,p[1]+hi*dy)

MODES = ('nearby', 'all', 'room')
MODE_LABELS = {'nearby': 'Nearby floors', 'all': 'All explored floors', 'room': 'Current room'}
FLOOR_GROUPS = {'Detailed': 1024, 'Balanced': 2048, 'Broad': 3072}
FLOOR_LIMITS = {'Detailed': 10, 'Balanced': 6, 'Broad': 3}
DEFAULT_FLOOR_GROUP = 'Balanced'
# Symmetric live elevation tolerance, independent of the survey's absolute bands.
ELEVATION_TOLERANCES = {'Detailed': 1024, 'Balanced': 2048, 'Broad': 3072}
DEFAULT_ELEVATION_TOLERANCE = ELEVATION_TOLERANCES[DEFAULT_FLOOR_GROUP]
DEFAULT_HOTKEYS = {'toggle':'SCROLL_LOCK', 'zoom_in':'NUMPAD_ADD', 'zoom_out':'NUMPAD_SUBTRACT', 'toggle_height':'NUMPAD_MULTIPLY', 'toggle_atlas':'INSERT'}
HOTKEYS = DEFAULT_HOTKEYS.copy()
VK_NAMES = {'SCROLL_LOCK':0x91, 'PAUSE':0x13, 'INSERT':0x2d, 'HOME':0x24, 'END':0x23,
            'PAGE_UP':0x21, 'PAGE_DOWN':0x22, 'NUMPAD_ADD':0x6b, 'NUMPAD_SUBTRACT':0x6d,
            'NUMPAD_MULTIPLY':0x6a, 'NUMPAD_DIVIDE':0x6f, **{f'NUMPAD_{i}':0x60+i for i in range(10)}}

def parse_hotkeys(cfg):
    result=DEFAULT_HOTKEYS.copy(); used=set()
    if not isinstance(cfg,dict): cfg={}
    for action in result:
        raw=cfg.get(action,result[action]); name=str(raw).strip().upper() if raw is not None else ''
        if name in ('','NONE','OFF'): result[action]=None
        elif name not in VK_NAMES or VK_NAMES[name] in used:
            logging.warning('Invalid or duplicate hotkey for %s: %s; disabled',action,name); result[action]=None
        else: result[action]=name; used.add(VK_NAMES[name])
    return result

def floor_reference(cells,p):
    candidates=[c for c in cells if c.room==p.room and c.x<=p.x<c.x+TILE and c.z<=p.z<c.z+TILE]
    if candidates:
        f=min(candidates,key=lambda c:abs(c.floor-p.y)).floor
        if abs(f-p.y)<=1536: return f
    return p.y

def elevation(cell,reference,tolerance=DEFAULT_ELEVATION_TOLERANCE):
    delta=cell.floor-reference # Tomb Raider Y increases downward.
    return 'higher' if delta < -tolerance else 'lower' if delta > tolerance else 'level'



def i16(b,o): return struct.unpack_from('<h',b,o)[0]
def u16(b,o): return struct.unpack_from('<H',b,o)[0]
def i32(b,o): return struct.unpack_from('<i',b,o)[0]
def u64(b,o): return struct.unpack_from('<Q',b,o)[0]
def s8(b,o): return struct.unpack_from('<b',b,o)[0]
def ptr_ok(p): return 0x10000 <= p < 0x800000000000

@dataclass(frozen=True)
class Player:
    x:int; y:int; z:int; yaw:int; room:int; camera_yaw:int=None
    @classmethod
    def parse(cls,b):
        return cls(i32(b,0x58),i32(b,0x5c),i32(b,0x60),u16(b,0x66),i16(b,0x1c))

@dataclass(frozen=True)
class Room:
    id:int; ptr:int; x:int; z:int; nx:int; nz:int
    @classmethod
    def parse(cls,b,idx):
        o=idx*ROOM_SIZE
        return cls(idx,u64(b,o+0x10),i32(b,o+0x28),i32(b,o+0x30),i16(b,o+0x3e),i16(b,o+0x3c))
    def valid(self):
        return ptr_ok(self.ptr) and 1 <= self.nx <= 256 and 1 <= self.nz <= 256 and self.nx*self.nz <= 32768 and abs(self.x)<100000000 and abs(self.z)<100000000
    def near(self,p,r):
        return self.x-r<=p.x<=self.x+self.nx*TILE+r and self.z-r<=p.z<=self.z+self.nz*TILE+r

@dataclass(frozen=True)
class Cell:
    x:int; z:int; floor:int; ceiling:int; pit:int; sky:int; room:int

def sectors(room, b):
    for x in range(room.nx):
        for z in range(room.nz):
            o=(x*room.nz+z)*SECTOR_SIZE
            floor, ceiling=s8(b,o+9),s8(b,o+11)
            if floor == -127 or ceiling == -127 or floor <= ceiling:
                continue
            yield Cell(room.x+x*TILE,room.z+z*TILE,floor*256,ceiling*256,b[o+8],b[o+10],room.id)

def layer(cells, p, all_heights=False):
    result={}; scores={}
    for c in cells:
        # Prefer Lara's room, otherwise sectors whose vertical interval contains her.
        distance=max(0,c.ceiling-p.y,p.y-c.floor)
        if c.room != p.room and not all_heights and distance>512: continue
        k=(c.x,c.z)
        score=(c.room!=p.room,distance,abs(c.floor-p.y))
        if k not in scores or score<scores[k]:
            result[k]=c; scores[k]=score
    return result

def display_layer(cells,p,mode,reference,tolerance=DEFAULT_ELEVATION_TOLERANCE,selected_floor=False):
    result={}; scores={}
    for c in cells:
        if mode=='room' and c.room!=p.room: continue
        distance=max(0,c.ceiling-p.y,p.y-c.floor)
        floor_distance=abs(c.floor-reference)
        if mode=='nearby' and c.room!=p.room and (distance>tolerance or floor_distance>tolerance): continue
        k=(c.x,c.z)
        score=(floor_distance,c.room!=p.room,distance,c.room) if selected_floor else (c.room!=p.room,floor_distance,distance,c.room)
        if k not in scores or score<scores[k]: result[k]=c; scores[k]=score
    return result

def heading(yaw):
    a=yaw*math.tau/65536
    return math.sin(a),-math.cos(a)

class ReadError(Exception): pass

if os.name=='nt':
    k=C.WinDLL('kernel32',use_last_error=True); u=C.WinDLL('user32',use_last_error=True)
    def api(lib,name,restype,*args):
        f=getattr(lib,name); f.restype=restype; f.argtypes=args; return f
    snapshot=api(k,'CreateToolhelp32Snapshot',W.HANDLE,W.DWORD,W.DWORD)
    close=api(k,'CloseHandle',W.BOOL,W.HANDLE)
    openproc=api(k,'OpenProcess',W.HANDLE,W.DWORD,W.BOOL,W.DWORD)
    rpm=api(k,'ReadProcessMemory',W.BOOL,W.HANDLE,C.c_void_p,C.c_void_p,C.c_size_t,C.POINTER(C.c_size_t))
    exitcode=api(k,'GetExitCodeProcess',W.BOOL,W.HANDLE,C.POINTER(W.DWORD))
    class PE(C.Structure):
        _fields_=[('size',W.DWORD),('usage',W.DWORD),('pid',W.DWORD),('heap',C.c_size_t),('module',W.DWORD),('threads',W.DWORD),('parent',W.DWORD),('priority',W.LONG),('flags',W.DWORD),('name',W.WCHAR*260)]
    class ME(C.Structure):
        _fields_=[('size',W.DWORD),('module',W.DWORD),('pid',W.DWORD),('globaluse',W.DWORD),('processuse',W.DWORD),('base',C.c_void_p),('basesize',W.DWORD),('hmodule',W.HMODULE),('name',W.WCHAR*256),('path',W.WCHAR*260)]
    pfirst=api(k,'Process32FirstW',W.BOOL,W.HANDLE,C.POINTER(PE)); pnext=api(k,'Process32NextW',W.BOOL,W.HANDLE,C.POINTER(PE))
    mfirst=api(k,'Module32FirstW',W.BOOL,W.HANDLE,C.POINTER(ME)); mnext=api(k,'Module32NextW',W.BOOL,W.HANDLE,C.POINTER(ME))
    fg=api(u,'GetForegroundWindow',W.HWND); winpid=api(u,'GetWindowThreadProcessId',W.DWORD,W.HWND,C.POINTER(W.DWORD))
    clientrect=api(u,'GetClientRect',W.BOOL,W.HWND,C.POINTER(W.RECT)); toscreen=api(u,'ClientToScreen',W.BOOL,W.HWND,C.POINTER(W.POINT))
    ancestor=api(u,'GetAncestor',W.HWND,W.HWND,W.UINT)
    getstyle=api(u,'GetWindowLongPtrW',C.c_ssize_t,W.HWND,C.c_int); setstyle=api(u,'SetWindowLongPtrW',C.c_ssize_t,W.HWND,C.c_int,C.c_ssize_t)
    poswin=api(u,'SetWindowPos',W.BOOL,W.HWND,W.HWND,C.c_int,C.c_int,C.c_int,C.c_int,W.UINT)
    showwin=api(u,'ShowWindow',W.BOOL,W.HWND,C.c_int); key=api(u,'GetAsyncKeyState',C.c_short,C.c_int)
    foreground=api(u,'SetForegroundWindow',W.BOOL,W.HWND)
    attach_input=api(u,'AttachThreadInput',W.BOOL,W.DWORD,W.DWORD,W.BOOL)
    current_thread=api(k,'GetCurrentThreadId',W.DWORD)
    focus_window=api(u,'SetFocus',W.HWND,W.HWND)
    clip_cursor=api(u,'ClipCursor',W.BOOL,C.POINTER(W.RECT))
    release_capture=api(u,'ReleaseCapture',W.BOOL)
    ellipse_region=api(C.WinDLL('gdi32',use_last_error=True),'CreateEllipticRgn',W.HANDLE,C.c_int,C.c_int,C.c_int,C.c_int)
    delete_region=api(C.WinDLL('gdi32',use_last_error=True),'DeleteObject',W.BOOL,W.HANDLE)
    set_region=api(u,'SetWindowRgn',C.c_int,W.HWND,W.HANDLE,W.BOOL)
    INVALID=C.c_void_p(-1).value

    def entries(flag,pid,typ,first,next_):
        h=snapshot(flag,pid)
        if not h or h==INVALID: raise ReadError('snapshot failed: '+str(C.get_last_error()))
        try:
            e=typ(); e.size=C.sizeof(e)
            ok=first(h,C.byref(e))
            while ok:
                yield e
                ok=next_(h,C.byref(e))
        finally: close(h)

    def find_game():
        for e in entries(2,0,PE,pfirst,pnext):
            if e.name.lower()=='tomb123.exe': return e.pid
        return None

    class Reader:
        def __init__(self,pid):
            self.pid=pid; self.handle=openproc(0x1010,False,pid); self.modules={}
            if not self.handle: raise ReadError('OpenProcess failed: '+str(C.get_last_error()))
        def dispose(self):
            if self.handle: close(self.handle); self.handle=None
        def alive(self):
            c=W.DWORD(); return bool(exitcode(self.handle,C.byref(c))) and c.value==259
        def refresh_modules(self):
            self.modules={e.name.lower():(e.base,e.basesize) for e in entries(0x18,self.pid,ME,mfirst,mnext)}
        def base(self,name):
            if name not in self.modules: self.refresh_modules()
            if name not in self.modules: raise ReadError(name+' not loaded')
            return self.modules[name][0]
        def read(self,addr,n):
            if not ptr_ok(addr) or not 1<=n<=4*1024*1024: raise ReadError('invalid read address/size')
            b=C.create_string_buffer(n); got=C.c_size_t()
            if not rpm(self.handle,addr,b,n,C.byref(got)) or got.value!=n:
                raise ReadError('ReadProcessMemory at 0x%x (%d bytes): %d'%(addr,n,C.get_last_error()))
            return b.raw
        def integer(self,addr): return i32(self.read(addr,4),0)
        def short(self,addr): return i16(self.read(addr,2),0)
        def pointer(self,addr): return u64(self.read(addr,8),0)
        def global_at(self,name,rva,n):
            b=self.base(name); size=self.modules[name][1]
            if rva+n>size: raise ReadError('RVA outside module: '+name)
            return b+rva

def atomic_json(path, data):
    tmp=path.with_name(path.name+'.tmp')
    with tmp.open('w',encoding='utf-8') as f:
        json.dump(data,f,indent=2,sort_keys=True); f.write('\n')
        f.flush(); os.fsync(f.fileno())
    os.replace(tmp,path)

class Exploration:
    """Persistent room discovery, independent of process addresses and saves."""
    def __init__(self,path):
        self.path=Path(path); self.levels={}; self.dirty=False
        try:
            data=json.loads(self.path.read_text(encoding='utf-8'))
            if data.get('version')!=1 or not isinstance(data['levels'],dict): raise ValueError('unknown exploration format')
            for k,rooms in data['levels'].items():
                if isinstance(rooms,list): self.levels[k]={r for r in rooms if type(r) is int and 0<=r<4096}
        except FileNotFoundError: pass
        except (OSError,ValueError,TypeError,KeyError,AttributeError):
            logging.exception('Unable to read exploration history')
            try:
                if self.path.exists(): self.path.replace(self.path.with_name(self.path.name+'.invalid-'+str(time.time_ns())))
            except OSError: logging.exception('Unable to back up invalid history')
    @staticmethod
    def level_key(game,level,count): return f'TR{game+1}:{level}:{count}'
    def get(self,k,count): return {r for r in self.levels.get(k,set()) if 0<=r<count}
    def reveal(self,k,room):
        rooms=self.levels.setdefault(k,set())
        if room not in rooms:
            rooms.add(room); self.dirty=True
        if self.dirty: self.save()
    def clear(self,k):
        self.levels.pop(k,None); self.dirty=True; self.save()
    def save(self):
        if not self.dirty: return
        try:
            atomic_json(self.path,{'version':1,'levels':{k:sorted(v) for k,v in self.levels.items()}})
            self.dirty=False
        except OSError: logging.exception('Unable to save exploration history')


# Entity layout from Burn's multiplayer source, object IDs from TRX catalog.
ENTITY_SIZE=0xe50
ENTITY_PROFILES=((0x420d78,0x3f06c8),(0x530980,0x432fb4),(0x4bef88,0x494114))
MARKER_DEFAULTS={'pickup':True,'key':True,'switch':True,'closed':True,'open':False}
MARKER_IDS=(
    {'pickup':set(range(84,92))|{93,94},'key':set(range(110,114))|set(range(129,133))|{126,141,142},'switch':{55,56},'door':set(range(57,68))},
    {'pickup':set(range(135,151)),'key':set(range(174,178))|set(range(193,197))|{205,206},'switch':{104,105},'door':set(range(106,117))},
    {'pickup':set(range(160,178)),'key':set(range(205,209))|set(range(224,228))|set(range(236,238))|set(range(240,244)),'switch':{129,130},'door':set(range(131,142))},
)
@dataclass(frozen=True)
class MapObject:
    index:int; model:int; room:int; x:int; y:int; z:int; state:int; flags:int; kind:str
    @property
    def token(self): return f'{self.index}:{self.model}:{self.room}:{self.x}:{self.y}:{self.z}'
    @property
    def category(self): return ('open' if self.state==1 else 'closed') if self.kind=='door' else self.kind

def parse_object(game,index,b):
    model=i16(b,0x10)
    kind=next((k for k,ids in MARKER_IDS[game].items() if model in ids),None)
    if kind is None: return None
    return MapObject(index,model,i16(b,0x1c),i32(b,0x58),i32(b,0x5c),i32(b,0x60),i16(b,0x12),u16(b,0x2c),kind)

def can_discover(obj,p,cells):
    # Conservative camera-facing proxy: same room, nearby, no obvious blocked sectors.
    if obj.room!=p.room or abs(obj.y-p.y)>1536: return False
    dx,dz=obj.x-p.x,obj.z-p.z; dist=math.hypot(dx,dz)
    if dist>6*TILE: return False
    if dist>0.75*TILE:
        if p.camera_yaw is None: return False
        hx,hy=heading(p.camera_yaw)
        if (dx*hx-dz*hy)/dist<.5: return False
    # Require known collision sectors along the horizontal segment. Not a true raycast.
    roomcells={(c.x//TILE,c.z//TILE) for c in cells if c.room==p.room}
    for i in range(1,max(2,math.ceil(dist/256))):
        t=i/max(2,math.ceil(dist/256))
        if (math.floor((p.x+dx*t)/TILE),math.floor((p.z+dz*t)/TILE)) not in roomcells: return False
    return True

class ObjectJournal:
    def __init__(self,path):
        self.path=Path(path); self.levels={}
        try:
            data=json.loads(self.path.read_text(encoding='utf-8'))
            self.levels={k:set(v) for k,v in data.get('levels',{}).items() if isinstance(v,list) and all(isinstance(t,str) for t in v)}
        except FileNotFoundError: pass
        except (OSError,ValueError,TypeError,AttributeError): logging.warning('Cannot read marker journal')
    def save(self):
        try: atomic_json(self.path,{'version':1,'levels':{k:sorted(v) for k,v in self.levels.items()}})
        except OSError: logging.exception('Cannot save marker journal')
    def clear(self,k): self.levels.pop(k,None); self.save()
    def update(self,k,objects,p,cells):
        known=self.levels.setdefault(k,set()); before=len(known)
        known.update(o.token for o in objects if can_discover(o,p,cells))
        if len(known)!=before: self.save()
        return [o for o in objects if o.token in known]

class Tracker:
    def __init__(self, history=None):
        self.history=history if history is not None else Exploration(ROOT/'exploration.json')
        self.reader=None; self.identity=None; self.level_key=None; self.visited=set(); self.cells=[]
        self.object_journal=ObjectJournal(self.history.path.with_name("markers.json")); self.markers=[]; self.last_objects=0; self.marker_enabled=True
        self.expedition=Expedition(self.history.path.with_name("expedition.json"))
        self.radius=TILE*24
        self.last_geometry=0; self.last_connect=0; self.last_log=0; self.last_error=''; self.room_total=0
    def reset(self):
        self.expedition.break_route()
        self.markers=[]; self.last_objects=0; self.identity=None; self.level_key=None; self.visited.clear(); self.cells=[]; self.last_geometry=0; self.room_total=0
    def clear_current(self):
        if self.level_key is not None:
            self.expedition.clear(self.level_key); self.object_journal.clear(self.level_key); self.markers=[]; self.last_objects=0; self.history.clear(self.level_key); self.visited.clear(); self.cells=[]; self.last_geometry=0
    def disconnect(self):
        self.history.save(); self.expedition.save(True)
        if self.reader: self.reader.dispose()
        self.reader=None; self.profile_game=None; self.reset()
    def poll(self):
        now=time.monotonic()
        if self.reader and not self.reader.alive(): self.disconnect()
        if not self.reader:
            if now-self.last_connect<1: return None,'Waiting for Tomb Raider'
            self.last_connect=now; pid=find_game()
            if not pid: return None,'Waiting for Tomb Raider'
            self.reader=Reader(pid); self.reader.refresh_modules()
        r=self.reader
        g=r.integer(r.global_at('tomb123.exe',GAME_RVA,4))
        if g not in PROFILES: self.reset(); return None,'Waiting for active engine'
        # Keep the validated profile for this loaded engine; try the other only when necessary.
        try:
            if getattr(self,'profile_game',None)!=g: raise ReadError('Engine changed')
            profile=self.active_profile; variant=self.profile_variant
            level,arr,n,p=engine_snapshot(r,profile)
        except ReadError:
            # A menu is not a reason to probe another layout after a successful selection.
            if getattr(self,'profile_game',None)==g:
                name,lv,_,_,_,menu=self.active_profile
                if r.integer(r.global_at(name,lv,4))==menu:
                    self.reset(); return None,'Waiting for a level'
            # Synthetic tests and older readers may not expose native module metadata.
            if not hasattr(r,'modules'):
                profile=PROFILES[g]; variant='legacy'
                if r.integer(r.global_at(profile[0],profile[1],4))==profile[-1]:
                    self.reset(); return None,'Waiting for a level'
                level,arr,n,p=engine_snapshot(r,profile)
            else: variant,profile,(level,arr,n,p)=choose_profile(r,g)
            self.active_profile=profile; self.profile_variant=variant; self.profile_game=g
        name,lv,lara,rooms,count,menu=profile
        try:
            camera_rva=(STEAM_CAMERA if variant=='steam' else LEGACY_CAMERA)[g]
            p=replace(p,camera_yaw=u16(r.read(r.global_at(name,camera_rva,2),2),0))
        except ReadError: pass
        ident=(g,level,arr,n)
        if ident!=self.identity:
            self.reset(); self.identity=ident; self.level_key=self.history.level_key(g,level,n)
            self.visited=self.history.get(self.level_key,n)
        self.room_total=n
        new=p.room not in self.visited; candidate=self.visited | {p.room}
        if new or now-self.last_geometry>=.25 or getattr(self,'geometry_radius',None)!=self.radius:
            headers=r.read(arr,n*ROOM_SIZE); cells=[]
            for idx in sorted(candidate):
                room=Room.parse(headers,idx)
                if not room.valid() or not room.near(p,self.radius): continue
                try: cells.extend(sectors(room,r.read(room.ptr,room.nx*room.nz*SECTOR_SIZE)))
                except ReadError:
                    if idx==p.room: raise
            # Avoid publishing data read across a level/engine transition.
            if r.integer(r.global_at('tomb123.exe',GAME_RVA,4))!=g or r.pointer(r.global_at(name,rooms,8))!=arr or r.integer(r.global_at(name,lv,4))!=level:
                self.reset(); return None,'Loading level'
            self.cells=cells; self.last_geometry=now; self.geometry_radius=self.radius
        self.visited=candidate
        self.expedition.record(self.level_key,p,ident,floor_reference(self.cells,p),now)
        if new or self.history.dirty: self.history.reveal(self.level_key,p.room)
        if self.marker_enabled and now-self.last_objects>=.25:
            self.last_objects=now
            try:
                self.scan_objects(r,g,name,arr,n,p)
            except (ReadError,ValueError,struct.error) as e:
                self.markers=[]
                if now-self.last_log>=2: logging.warning('Marker scan unavailable: %s',e)
        elif not self.marker_enabled: self.markers=[]
        if new or now-self.last_log>=2:
            self.expedition.snapshot(self.level_key,self.cells,self.visited,n,self.markers)
            self.last_log=now
        self.expedition.save()
        return p,'TR%d  |  LEVEL %02d  |  ROOM %d'%(g+1,level,p.room)

    def scan_objects(self,r,g,name,arr,n,p):
        er,cr=(STEAM_ENTITY_PROFILES if getattr(self,"profile_variant",None)=="steam" else ENTITY_PROFILES)[g]; ep=r.pointer(r.global_at(name,er,8)); total=r.short(r.global_at(name,cr,2))
        if not ptr_ok(ep) or not 1<=total<=8192: raise ReadError('Invalid entity table')
        headers=r.read(arr,n*ROOM_SIZE); objects=[]; visited_ids=set()
        for room in sorted(self.visited):
            if not Room.parse(headers,room).near(p,self.radius): continue
            idx=i16(headers,room*ROOM_SIZE+0x60); chain=set()
            while 0<=idx<total and idx not in chain and len(chain)<total:
                chain.add(idx); b=r.read(ep+idx*ENTITY_SIZE,0x6a)
                nxt=i16(b,0x1e)
                if i16(b,0x1c)==room and idx not in visited_ids:
                    visited_ids.add(idx); o=parse_object(g,idx,b)
                    if o and not (o.flags & 0x8000) and max(abs(o.x),abs(o.y),abs(o.z))<100000000: objects.append(o)
                idx=nxt
        if r.pointer(r.global_at(name,er,8))!=ep or r.pointer(r.global_at(name,getattr(self,"active_profile",PROFILES[g])[3],8))!=arr: raise ReadError('Entity table changed')
        self.markers=self.object_journal.update(self.level_key,objects,p,self.cells)

def atlas_view(cells,p,width,height):
    # Fit the entire discovered footprint, including Lara, with breathing room.
    xs=[p.x]; zs=[p.z]
    for c in cells:
        xs.extend((c.x,c.x+TILE)); zs.extend((c.z,c.z+TILE))
    x0,x1=min(xs),max(xs); z0,z1=min(zs),max(zs)
    scale=min(width/max(TILE*4,x1-x0),height/max(TILE*4,z1-z0),40/TILE)*.88
    return (x0+x1)/2,(z0+z1)/2,scale

class Notes:
    def __init__(self,path):
        self.path=path
        try:
            data=json.loads(path.read_text(encoding='utf-8')); self.levels=data['levels']
            if not isinstance(self.levels,dict): raise ValueError()
            self.levels={k:[n for n in v if isinstance(n,dict) and isinstance(n.get('text'),str) and all(type(n.get(a)) in (int,float) and math.isfinite(n[a]) and abs(n[a])<1e9 for a in ('x','y','z'))] for k,v in self.levels.items() if isinstance(v,list)}
        except (OSError,ValueError,KeyError,TypeError): self.levels={}
    def get(self,k): return self.levels.get(k,[])
    def add(self,k,x,z,y,text,symbol='Pin'):
        if not k: return
        n={'x':round(x),'z':round(z),'y':round(y),'text':text[:100]}
        symbol=note_symbol({'symbol':symbol})
        if symbol!='Pin': n['symbol']=symbol
        self.levels.setdefault(k,[]).append(n); self.save()
    def save(self): atomic_json(self.path,{'version':1,'levels':self.levels})

def journal_order(k):
    try:
        a,b,c=k.split(':'); game=int(a[2:]); level=int(b); count=int(c)
        if a.startswith('TR') and 1<=game<=3 and level>=0 and count>=0: return game,level,count
    except (ValueError,TypeError,AttributeError): pass
    return 99,0,0

class FieldJournal:
    """Independent written pages, not erased by map exploration resets."""
    def __init__(self,path):
        self.path=Path(path); self.pages={}
        try:
            data=json.loads(self.path.read_text(encoding='utf-8'))
            if data.get('version')==1 and isinstance(data.get('pages'),dict):
                self.pages={k:v for k,v in data['pages'].items() if isinstance(v,str) and journal_order(k)[0]<99}
        except FileNotFoundError: pass
        except (OSError,ValueError,AttributeError): logging.error('Unable to read written journal')
    def get(self,k): return self.pages.get(k,'')
    def put(self,k,text):
        if journal_order(k)[0]>=99: raise ValueError('Invalid level')
        if text==self.get(k): return
        pages=self.pages.copy(); pages[k]=text
        atomic_json(self.path,{'version':1,'pages':pages}); self.pages=pages

class PadText:
    rows=('ABCDEFGH','IJKLMNOP','QRSTUVWX','YZ012345','6789ÄÖÜß','.,?!-/: ')
    def __init__(self,text=''):
        self.text=text[:100]; self.row=0; self.col=0; self.caps=False
    def move(self,dx,dy):
        self.row=(self.row+dy)%len(self.rows); self.col=(self.col+dx)%len(self.rows[0])
    def char(self,r,c):
        ch=self.rows[r][c]
        return ch.upper() if self.caps and ch!='ß' else ch.lower()
    def append(self,ch): self.text=(self.text+ch)[:100]
    def choose(self): self.append(self.char(self.row,self.col))
    def backspace(self): self.text=self.text[:-1]

# XInput digital buttons plus virtual trigger bits (50% press, 38% release).
PAD_BUTTONS={'A':0x1000,'B':0x2000,'X':0x4000,'Y':0x8000,
             'LB':0x100,'RB':0x200,'LT':0x10000,'RT':0x20000,
             'L3':0x40,'R3':0x80,'View':0x20,'Menu':0x10,
             'D-pad Up':1,'D-pad Down':2,'D-pad Left':4,'D-pad Right':8}
PAD_MODES=('Disabled','Single button','Hold button (1 second)','Button combination')

class SurveyShortcut:
    """Release-triggered shortcut; defer conflicting editor actions until resolved."""
    def __init__(self,mode='Disabled',first='View',second='R3'):
        self.mode=mode if mode in PAD_MODES else 'Disabled'
        self.first=first if isinstance(first,str) and first in PAD_BUTTONS else 'View'
        self.second=second if isinstance(second,str) and second in PAD_BUTTONS else 'R3'
        if self.second==self.first: self.second=next(b for b in PAD_BUTTONS if b!=self.first)
        self.mask=PAD_BUTTONS[self.first] | (PAD_BUTTONS[self.second] if self.mode==PAD_MODES[3] else 0)
        self.reset()
    def reset(self):
        self.ready=False; self.pending=0; self.complete=False; self.start=None
    def step(self,buttons,pressed,active,now):
        if not active or self.mode=='Disabled':
            self.reset(); return False,pressed
        if not self.ready:
            if not buttons: self.ready=True
            return False,pressed
        if buttons & ~self.mask:
            deferred=self.pending; self.reset(); return False,pressed|deferred
        if buttons:
            if self.start is None: self.start=now
            self.pending |= pressed
            if buttons==self.mask: self.complete=True
            return False,pressed & ~self.mask
        if self.start is None: return False,pressed
        fire=self.complete and (self.mode!=PAD_MODES[2] or now-self.start>=1.)
        deferred=self.pending; self.reset(); self.ready=True
        return fire,0 if fire else pressed|deferred

class Pad:
    def __init__(self):
        self.read=None; self.previous=0; self.since=None; self.fired=False; self.connected=False; self.trigger_bits=0
        if os.name=='nt':
            for name in ('xinput1_4','xinput1_3','xinput9_1_0'):
                try:
                    self.read=C.WinDLL(name).XInputGetState; self.read.argtypes=[C.c_uint,C.c_void_p]; self.read.restype=C.c_uint; break
                except (OSError,AttributeError): pass
    def poll(self):
        if self.read:
            for i in range(4):
                b=C.create_string_buffer(16)
                if self.read(i,b)==0:
                    _,buttons,lt,rt,lx,ly,rx,ry=struct.unpack('<IHBBhhhh',b.raw)
                    self.connected=True
                    self.trigger_bits=sum(bit for val,bit in ((lt,0x10000),(rt,0x20000)) if val >= (96 if self.trigger_bits&bit else 128))
                    return buttons|self.trigger_bits,lx,ly
        self.connected=False; self.trigger_bits=0
        return 0,0,0
    def chord(self,buttons,now,active):
        held=(buttons&0xc0)==0xc0 # both stick clicks
        if not held:
            self.since=None; self.fired=False; return False
        if not active:
            self.since=None; self.fired=True; return False
        if self.since is None: self.since=now
        if not self.fired and now-self.since>=.8:
            self.fired=True; return True
        return False

def parse_minimap_position(value):
    """Normalized position within the available game-client travel area."""
    if not isinstance(value, dict): value={}
    result=[]
    for key,default in (('x',100),('y',0)):
        try: result.append(max(0,min(100,round(float(value.get(key,default))))))
        except (ValueError,TypeError,OverflowError): result.append(default)
    return tuple(result)

def minimap_offset(width,height,size,position=(100,0)):
    # Keep the original 18px margin whenever the client is large enough.
    def axis(length,percent):
        travel=max(0,length-size); margin=min(18,travel//2)
        return margin+round((travel-2*margin)*percent/100)
    return axis(width,position[0]),axis(height,position[1])

class Overlay:
    def __init__(self,tk):
        self.tk=tk; self.root=tk.Tk(); self.root.title('Lara\'s Map and Journal'); self.root.overrideredirect(True)
        try: self.root.iconbitmap(str((Path(getattr(sys,'_MEIPASS',ROOT))/'journal.ico')))
        except tk.TclError: pass
        self.atlas=False; self.atlas_mode='all'; self.atlas_size=0; self.last_atlas_draw=0; self.shape=START_SHAPE; self.theme=START_THEME; self.rotation=START_ROTATION; self.fancy_border=START_BORDER; self.labels=START_LABELS.copy(); self.size=SIZE; self.paper=None; self.paper_size=None; self.save_job=None; self.font_metrics={}
        self.root.geometry('%dx%d+0+0'%(SIZE,SIZE)); self.root.configure(bg='#c6a575'); self.root.attributes('-topmost',True); self.root.attributes('-alpha',OPACITY)
        self.canvas=tk.Canvas(self.root,width=SIZE,height=SIZE,bg='#c6a575',highlightthickness=0); self.canvas.pack(fill='both',expand=True)
        self.root.update_idletasks(); self.hwnd=ancestor(self.root.winfo_id(),2) or self.root.winfo_id()
        setstyle(self.hwnd,-20,(getstyle(self.hwnd,-20)|0x08000000|0x80|0x20)&~0x40000)
        showwin(self.hwnd,0); self.shown=False; self.bounds=None; self.tracker=Tracker(); self.enabled=True; self.zoom=START_ZOOM; self.mode=START_MODE; self.keys={}; self.last_error=0; self.stopped=False
        self.root.protocol('WM_DELETE_WINDOW',self.stop)
        self.marker_options=MARKER_DEFAULTS.copy(); self.marker_master=True; self.show_field_notes=True
        try:
            cfg=json.loads((ROOT/'settings.json').read_text(encoding='utf-8')); self.marker_master=cfg.get('markers_enabled',True) is not False
            self.marker_options.update({k:v for k,v in cfg.get('markers',{}).items() if k in MARKER_DEFAULTS and type(v) is bool})
            self.show_field_notes=cfg.get('show_field_notes',True) is not False
        except (OSError,ValueError,AttributeError): pass
        self.minimap_position=parse_minimap_position(cfg.get('minimap_position') if isinstance(locals().get('cfg'),dict) else None)
        self.tracker.marker_enabled=self.marker_master
        self.notes=Notes(ROOT/'annotations.json'); self.field_journal=FieldJournal(ROOT/'field_journal.json'); self.field_window=None; self.field_flush=None; self.pad=Pad(); self.pad_enabled=True; self.survey_shortcut=SurveyShortcut()
        self.editing=False; self.game_hwnd=None; self.cursor=None; self.note_dialog=False; self.projection=None; self.atlas_zoom=1.; self.pan_x=self.pan_z=0
        self.symbol_index=0; self.last_input='keyboard'; self.pad_text=None; self.pad_text_old=None; self.edit_started=0; self.edit_level=None; self.view_bounds=None; self.last_player=None; self.interactive_atlas=True
        try:
            self.pad_enabled=cfg.get('gamepad_enabled',True) is not False
            # Legacy L3 is intentionally not migrated: TR3 uses it to sprint.
            shortcut=cfg.get('gamepad_shortcut',{})
            if isinstance(shortcut,dict):
                self.survey_shortcut=SurveyShortcut(shortcut.get('mode'),shortcut.get('first'),shortcut.get('second'))
            self.interactive_atlas=cfg.get('interactive_atlas',True) is not False
        except (NameError,AttributeError): pass
        self.canvas.bind('<ButtonPress-1>',self.start_left_drag)
        self.canvas.bind('<B1-Motion>',self.drag_left)
        self.canvas.bind('<ButtonRelease-1>',self.finish_left_drag)
        self.root.bind('<Escape>',lambda e:self.cancel_text_or_close())
        self.root.bind('<Return>',lambda e:self.finish_text_or_edit())
        self.root.bind('<Delete>',lambda e:self.delete_note() if self.pad_text is None else None)
        self.root.bind('<MouseWheel>',lambda e:self.survey_zoom(1.2 if e.delta>0 else 1/1.2) if self.editing else None)
        for k,dx,dz in [('Left',-18,0),('Right',18,0),('Up',0,18),('Down',0,-18)]:
            self.root.bind('<'+k+'>',lambda e,a=dx,b=dz:self.move_cursor(a,b))
        self.root.bind('<Home>',lambda e:self.fit_survey())
        for i in range(len(NOTE_SYMBOLS)):
            self.root.bind(str(i+1),lambda e,index=i:self.select_note_symbol(index))
        self.root.bind('<p>',lambda e:self.edit_note(quick=True))
        self.root.bind('<j>',lambda e:self.open_field_journal() if self.editing and self.pad_text is None else None)
        self.root.bind('<g>',lambda e:self.step_floor(1) if self.editing and self.pad_text is None and not self.note_dialog else None)
        self.root.bind('<h>',lambda e:self.step_floor(-1) if self.editing and self.pad_text is None and not self.note_dialog else None)
        self.root.bind('<Button-3>',lambda e:self.fit_survey())
        self.canvas.bind('<Double-Button-1>',self.start_double_click)
        self.canvas.bind('<ButtonPress-2>',self.start_drag)
        self.canvas.bind('<B2-Motion>',self.drag_survey)
        self.canvas.bind('<ButtonRelease-2>',self.finish_drag)
        self.floor_group=DEFAULT_FLOOR_GROUP
        if isinstance(locals().get('cfg'),dict) and isinstance(cfg.get('floor_group'),str) and cfg['floor_group'] in FLOOR_GROUPS: self.floor_group=cfg['floor_group']
        self.transition_pending=False; self.floor_band=None; self.route_mode="off"; self.passage_marks=False; self.animate_map=True; self.hide_photo=True; self.animation_start=None
        try:
            self.route_mode=cfg.get("route_mode","off"); self.passage_marks=cfg.get("passage_marks",False); self.animate_map=cfg.get("animate_map",True); self.hide_photo=cfg.get("hide_photo",True)
        except (NameError,AttributeError): pass
        self.book_size=None
        try:
            dims=cfg.get("book_size")
            if isinstance(dims,list) and len(dims)==2: self.book_size=tuple(int(v) for v in dims)
        except (NameError,AttributeError,TypeError,ValueError): pass
        self.text_scales={"mini":100,"survey":100,"keyboard":100}
        for k in self.text_scales:
            try: self.text_scales[k]=max(70,min(160,int(cfg.get("text_scales",{}).get(k,100))))
            except (NameError,AttributeError,TypeError,ValueError): pass
        self.audio=Audio(cfg.get("audio",{}) if isinstance(locals().get("cfg"),dict) else {})
        self.make_controls(); self.apply_shape()
    def make_controls(self):
        from tkinter import ttk, font
        tk=self.tk
        self.panel=tk.Toplevel(self.root); self.panel.title('Lara\'s Map and Journal - Controls'); self.panel.resizable(True,True)
        # Scoped styles: do not change the theme of the map or journal windows.
        style=ttk.Style(self.panel)
        style.configure('LMJ.Nav.TButton',padding=(14,9),anchor='w',font=('Segoe UI',10))
        style.configure('LMJ.Active.TButton',padding=(14,9),anchor='w',font=('Segoe UI',10,'bold'))
        style.configure('LMJ.Group.TLabelframe',padding=10)
        style.configure('LMJ.Group.TLabelframe.Label',font=('Segoe UI',10,'bold'))
        style.configure('LMJ.Body.TButton',padding=(8,5))
        frame=ttk.Frame(self.panel,padding=14); frame.pack(fill='both',expand=True)
        # Wrap against the actual content width, not a fixed number of screen pixels.
        # Tk's point-sized fonts grow with Windows DPI; fixed pixel widths do not.
        def help_label(parent, text=None, textvariable=None, pady=4):
            options={'textvariable':textvariable} if textvariable is not None else {'text':text}
            label=ttk.Label(parent,justify='left',anchor='w',**options)
            label.configure(wraplength=font.nametofont('TkDefaultFont',root=self.root).measure('M'*36))
            label.pack(fill='x',pady=pady)
            def reflow(event):
                width=max(1,event.width)
                if int(label.cget('wraplength'))!=width: label.configure(wraplength=width)
            label.bind('<Configure>',reflow,add='+')
            return label
        ttk.Label(frame,text='Lara\'s Map and Journal  1.0',font=('Segoe UI',15,'bold')).pack(anchor='w')
        self.control_status=tk.StringVar(value='Waiting for game'); help_label(frame,textvariable=self.control_status,pady=(4,8))
        self.toggle_button=ttk.Button(frame,style='LMJ.Body.TButton',command=self.toggle); self.toggle_button.pack(fill='x',pady=(0,8))
        body=ttk.Frame(frame); body.pack(fill='both',expand=True)
        sidebar=ttk.Frame(body,padding=(0,0,12,0)); sidebar.pack(side='left',fill='y')
        ttk.Label(sidebar,text='SETTINGS',font=('Segoe UI',9,'bold')).pack(anchor='w',pady=(0,8))
        ttk.Separator(body,orient='vertical').pack(side='left',fill='y',padx=(0,12))
        content=ttk.Frame(body); content.pack(side='left',fill='both',expand=True)
        self.control_pages={}; self.control_nav={}; self.control_canvases={}
        def show_page(name):
            for key, page in self.control_pages.items():
                page.pack_forget()
                self.control_nav[key].configure(style='LMJ.Active.TButton' if key==name else 'LMJ.Nav.TButton',text=('▸  ' if key==name else '    ')+key)
            self.control_pages[name].pack(fill='both',expand=True)
            self.control_page=name
        def make_page(name,subtitle):
            page=ttk.Frame(content); self.control_pages[name]=page
            ttk.Label(page,text=name,font=('Segoe UI',14,'bold')).pack(anchor='w',pady=(0,3))
            help_label(page,subtitle,pady=(0,10))
            viewport=ttk.Frame(page); viewport.pack(fill='both',expand=True)
            canvas=tk.Canvas(viewport,highlightthickness=0,borderwidth=0,background=style.lookup('TFrame','background') or '#eeeeee',width=1,height=1)
            scroll=ttk.Scrollbar(viewport,orient='vertical',command=canvas.yview)
            scroll.pack(side='right',fill='y'); canvas.pack(side='left',fill='both',expand=True)
            canvas.configure(yscrollcommand=scroll.set)
            pane=ttk.Frame(canvas,padding=(2,2,8,2)); window=canvas.create_window(0,0,anchor='nw',window=pane)
            pane.bind('<Configure>',lambda e,c=canvas:c.configure(scrollregion=c.bbox('all')))
            canvas.bind('<Configure>',lambda e,c=canvas,w=window:c.itemconfigure(w,width=e.width))
            self.control_canvases[name]=(canvas,pane)
            button=ttk.Button(sidebar,text=name,style='LMJ.Nav.TButton',command=lambda n=name:show_page(n))
            button.pack(fill='x',pady=(0,5)); self.control_nav[name]=button
            return pane
        def group(parent,title):
            section=ttk.LabelFrame(parent,text=title,style='LMJ.Group.TLabelframe')
            section.pack(fill='x',pady=(0,10)); return section
        nav=make_page('Map','Survey, zoom, position and orientation.')
        appearance=make_page('Appearance','Customize the map and virtual keyboard.')
        journal=make_page('Journal','Survey shortcuts and exploration data.')
        markers=make_page('Markers','Choose what appears on your maps.')
        audio_tab=make_page('Audio','Adjust journal sounds and original voice cues.')
        expedition_tab=make_page('Expedition','Manage trails and recorded adventures.')
        nav_actions=group(nav,'Survey'); nav_zoom=group(nav,'Zoom and size'); nav_position=group(nav,'Minimap position'); nav_view=group(nav,'Map view')
        appearance_style=group(appearance,'Shape and theme'); appearance_labels=group(appearance,'Map details'); appearance_text=group(appearance,'Text and keyboard size')
        journal_controls=group(journal,'Controller and survey'); journal_keys=group(journal,'Keyboard shortcuts'); journal_data=group(journal,'Exploration data')
        marker_game=group(markers,'Discovered objects'); marker_notes=group(markers,'Field notes')
        audio_sound=group(audio_tab,'Sound and volume'); audio_voice=group(audio_tab,'Voice frequency'); audio_source=group(audio_tab,'Audio source')
        expedition_trail=group(expedition_tab,'Expedition trail'); expedition_options=group(expedition_tab,'Survey options'); expedition_archive=group(expedition_tab,'Recorded adventures'); expedition_keys=group(expedition_tab,'Survey controls')
        self.audio_vars={}
        for k,label in [('physical','Cloth / pencil sounds'),('voice','Rare original Lara voice')]:
            v=tk.BooleanVar(value=self.audio.cfg[k]); self.audio_vars[k]=v
            ttk.Checkbutton(audio_sound,text=label,variable=v,command=self.set_audio).pack(anchor='w')
        for k,label in [('physical_volume','Physical volume'),('voice_volume','Voice volume')]:
            v=tk.IntVar(value=self.audio.cfg[k]); self.audio_vars[k]=v
            ttk.Label(audio_sound,text=label).pack(anchor='w',pady=(8,0))
            ttk.Scale(audio_sound,from_=0,to=100,variable=v,command=lambda x:self.set_audio()).pack(fill='x')
        self.frequency_labels={}
        for k,label,maximum in [('voice_note_chance','Voice when placing a field note',100),('voice_open_chance','Voice when opening map',100),('voice_cooldown','Minimum interval',300)]:
            self.audio_vars[k]=tk.DoubleVar(value=self.audio.cfg[k])
            self.frequency_labels[k]=tk.StringVar()
            ttk.Label(audio_voice,textvariable=self.frequency_labels[k]).pack(anchor='w',pady=(8,0))
            ttk.Scale(audio_voice,from_=0,to=maximum,variable=self.audio_vars[k],command=lambda x:self.set_audio()).pack(fill='x')
        ttk.Button(audio_voice,style='LMJ.Body.TButton',text='Restore recommended rarity',command=self.reset_frequency).pack(fill='x',pady=(3,0))
        self.update_frequency_label()
        ttk.Button(audio_source,style='LMJ.Body.TButton',text='Choose game folder / archive folder',command=self.audio_folder).pack(fill='x',pady=8)
        self.marker_master_var=tk.BooleanVar(value=self.marker_master)
        ttk.Checkbutton(marker_game,text='Show discovered markers',variable=self.marker_master_var,command=self.set_markers).pack(anchor='w')
        ttk.Separator(marker_game).pack(fill='x',pady=8)
        self.marker_vars={}
        for k,label in [('pickup','Supplies'),('key','Keys / puzzle items'),('switch','Switches / levers'),('closed','Closed doors'),('open','Open doors')]:
            v=tk.BooleanVar(value=self.marker_options[k]); self.marker_vars[k]=v
            ttk.Checkbutton(marker_game,text=label,variable=v,command=self.set_markers).pack(anchor='w')
        self.field_notes_var=tk.BooleanVar(value=self.show_field_notes)
        ttk.Checkbutton(marker_notes,text='Show field notes on minimap',variable=self.field_notes_var,command=self.set_markers).pack(anchor='w',pady=(8,0))
        help_label(marker_game,'Only nearby discovered objects are shown.\nDiscoveries are remembered across reloads.',pady=(10,0))
        ttk.Button(nav_actions,style='LMJ.Body.TButton',text='Open survey / field notes',command=self.begin_edit).pack(fill='x',pady=(0,4))
        ttk.Button(nav_actions,style='LMJ.Body.TButton',text='Toggle passive survey',command=self.toggle_atlas).pack(fill='x',pady=(0,8))
        self.pad_var=tk.BooleanVar(value=self.pad_enabled)
        self.interactive_var=tk.BooleanVar(value=self.interactive_atlas)
        ttk.Checkbutton(journal_controls,text='Interactive survey hotkey',variable=self.interactive_var,command=self.set_pad).pack(anchor='w')
        ttk.Checkbutton(journal_controls,text='Controller in survey editor',variable=self.pad_var,command=self.set_pad).pack(anchor='w')
        ttk.Separator(journal_controls).pack(fill='x',pady=6)
        ttk.Label(journal_controls,text='Controller survey shortcut',font=('Segoe UI',10,'bold')).pack(anchor='w')
        self.shortcut_mode_var=tk.StringVar(value=self.survey_shortcut.mode)
        self.shortcut_first_var=tk.StringVar(value=self.survey_shortcut.first)
        self.shortcut_second_var=tk.StringVar(value=self.survey_shortcut.second)
        shortcut_mode=ttk.Combobox(journal_controls,state='readonly',values=PAD_MODES,textvariable=self.shortcut_mode_var)
        shortcut_mode.pack(fill='x',pady=3)
        shortcut_row=ttk.Frame(journal_controls); shortcut_row.pack(fill='x',pady=3)
        self.shortcut_first_box=ttk.Combobox(shortcut_row,state='readonly',values=tuple(PAD_BUTTONS),textvariable=self.shortcut_first_var,width=12)
        self.shortcut_first_box.pack(side='left',fill='x',expand=True)
        ttk.Label(shortcut_row,text='+').pack(side='left',padx=5)
        self.shortcut_second_box=ttk.Combobox(shortcut_row,state='readonly',values=tuple(PAD_BUTTONS),textvariable=self.shortcut_second_var,width=12)
        self.shortcut_second_box.pack(side='left',fill='x',expand=True)
        for box in (shortcut_mode,self.shortcut_first_box,self.shortcut_second_box):
            box.bind('<<ComboboxSelected>>',lambda e:self.set_pad())
        self.refresh_shortcut_controls()
        help_label(journal_controls,'Pause first. Insert or the chosen shortcut opens the survey on release. Game inputs are not blocked: avoid sprint and Photo Mode bindings.',pady=(4,6))
        self.zoom_label=tk.StringVar(); ttk.Label(nav_zoom,textvariable=self.zoom_label).pack(anchor='w')
        z=ttk.Frame(nav_zoom); z.pack(fill='x',pady=3)
        ttk.Button(z,style='LMJ.Body.TButton',text='−',command=self.zoom_out).pack(side='left',fill='x',expand=True)
        ttk.Button(z,style='LMJ.Body.TButton',text='+',command=self.zoom_in).pack(side='left',fill='x',expand=True)
        self.size_label=tk.StringVar(); ttk.Label(nav_zoom,textvariable=self.size_label).pack(anchor='w',pady=(8,0))
        self.size_var=tk.DoubleVar(value=self.size)
        ttk.Scale(nav_zoom,from_=MIN_SIZE,to=MAX_SIZE,variable=self.size_var,command=self.set_size).pack(fill='x',pady=3)
        sizes=ttk.Frame(nav_zoom); sizes.pack(fill='x')
        for val in (360,500,700,900):
            ttk.Button(sizes,style='LMJ.Body.TButton',text=str(val),width=5,command=lambda v=val:self.set_size(v)).pack(side='left',expand=True)
        self.position_vars={}; self.position_labels={}
        for axis,title,value in zip(('x','y'),('Horizontal (Left / Right)','Vertical (Top / Bottom)'),self.minimap_position):
            v=tk.DoubleVar(value=value); self.position_vars[axis]=v
            label=tk.StringVar(value=f'{title}: {value}%'); self.position_labels[axis]=label
            ttk.Label(nav_position,textvariable=label).pack(anchor='w')
            ttk.Scale(nav_position,from_=0,to=100,variable=v,command=lambda val,key=axis:self.set_minimap_position(key,val)).pack(fill='x',pady=(0,3))
        ttk.Button(nav_position,style='LMJ.Body.TButton',text='Reset position (Top Right)',command=self.reset_minimap_position).pack(fill='x',pady=(2,4))
        self.mode_label=tk.StringVar(value=MODE_LABELS[self.mode]); ttk.Label(nav_view,text='Height display').pack(anchor='w',pady=(8,0))
        combo=ttk.Combobox(nav_view,state='readonly',values=[MODE_LABELS[m] for m in MODES],textvariable=self.mode_label)
        combo.pack(fill='x',pady=3); combo.bind('<<ComboboxSelected>>',lambda e:self.set_mode(MODES[combo.current()]))
        ttk.Label(nav_view,text='Survey floor grouping').pack(anchor='w',pady=(8,0))
        self.floor_group_var=tk.StringVar(value=self.floor_group)
        floor_combo=ttk.Combobox(nav_view,state='readonly',values=tuple(FLOOR_GROUPS),textvariable=self.floor_group_var)
        floor_combo.pack(fill='x',pady=3); floor_combo.bind('<<ComboboxSelected>>',lambda e:self.set_floor_group(self.floor_group_var.get()))
        help_label(nav_view,'Detailed: up to 10 floors. Balanced: up to 6. Broad: up to 3. Broader grouping also makes live elevation colours less sensitive.')
        self.rotation_var=tk.StringVar(value=self.rotation)
        ttk.Label(nav_view,text='Orientation').pack(anchor='w',pady=(8,0))
        for key,label in (('fixed','North up'),('player','Camera up')):
            ttk.Radiobutton(nav_view,text=label,value=key,variable=self.rotation_var,command=self.set_rotation).pack(anchor='w')
        self.shape_var=tk.StringVar(value=self.shape)
        shapes=ttk.Frame(appearance_style); shapes.pack(fill='x')
        for shape in ('square','circle'):
            ttk.Radiobutton(shapes,text=shape.title(),value=shape,variable=self.shape_var,command=lambda:self.set_shape(self.shape_var.get())).pack(side='left',expand=True)
        self.theme_var=tk.StringVar(value=self.theme)
        ttk.Label(appearance_style,text='Theme').pack(anchor='w',pady=(8,0))
        themes=ttk.Combobox(appearance_style,state='readonly',values=['auto',*THEMES],textvariable=self.theme_var)
        themes.pack(fill='x'); themes.bind('<<ComboboxSelected>>',lambda e:self.set_theme(self.theme_var.get()))
        self.border_var=tk.BooleanVar(value=self.fancy_border)
        ttk.Checkbutton(appearance_style,text='Ornate border',variable=self.border_var,command=self.set_border).pack(anchor='w',pady=(6,0))
        opts=ttk.Frame(appearance_labels); opts.pack(fill='x')
        opts.columnconfigure(0,weight=1); opts.columnconfigure(1,weight=1)
        self.label_vars={}
        for i,(name,label) in enumerate((('header','Level heading'),('elevation','Elevation key'),('exploration','Room count'),('large_text','Larger text'),('compass','N E S W compass'),('vertical_links','Vertical links'))):
            v=tk.BooleanVar(value=self.labels[name]); self.label_vars[name]=v
            ttk.Checkbutton(opts,text=label,variable=v,command=self.set_labels).grid(row=i//2,column=i%2,sticky='w',padx=(0,8),pady=2)
        self.text_scale_vars={}; self.text_scale_labels={}
        for k,title in [('mini','Minimap text'),('survey','Large map text'),('keyboard','Virtual keyboard size')]:
            v=tk.DoubleVar(value=self.text_scales[k]); self.text_scale_vars[k]=v
            label=tk.StringVar(value=f'{title}: {self.text_scales[k]}%'); self.text_scale_labels[k]=label
            ttk.Label(appearance_text,textvariable=label).pack(anchor='w',pady=(6,0))
            ttk.Scale(appearance_text,from_=70,to=160,variable=v,command=lambda x,key=k:self.set_text_scale(key,x)).pack(fill='x')
        self.route_var=tk.StringVar(value=self.route_mode)
        ttk.Label(expedition_trail,text='Display mode').pack(anchor='w')
        route=ttk.Combobox(expedition_trail,textvariable=self.route_var,values=('off','recent','all'),state='readonly'); route.pack(fill='x'); route.bind('<<ComboboxSelected>>',lambda e:self.set_expedition())
        ttk.Button(expedition_trail,style='LMJ.Body.TButton',text='Reset exploration trail',command=self.clear_trail).pack(fill='x',pady=(4,6))
        self.passage_var=tk.BooleanVar(value=self.passage_marks); self.animate_var=tk.BooleanVar(value=self.animate_map); self.photo_var=tk.BooleanVar(value=self.hide_photo)
        for var,label in [(self.passage_var,'Experimental vertical passage hints'),(self.animate_var,'Cloth opening fade'),(self.photo_var,'Hide during Photo Mode')]:
            ttk.Checkbutton(expedition_options,text=label,variable=var,command=self.set_expedition).pack(anchor='w',pady=3)
        ttk.Button(expedition_archive,style='LMJ.Body.TButton',text='Browse recorded levels',command=self.browse_expedition).pack(fill='x',pady=(0,4))
        ttk.Button(expedition_archive,style='LMJ.Body.TButton',text='Open expedition book',command=self.open_field_journal).pack(fill='x',pady=(0,8))
        help_label(expedition_keys,'D-pad Up / Down: Browse Floors\nR3: Fit Map\nG: Floor Down  ·  H: Floor Up',pady=0)
        shortcuts=ttk.Frame(journal_keys); shortcuts.pack(fill='x')
        shortcuts.columnconfigure(1,weight=1)
        for row,(action,label) in enumerate([('toggle','Show / hide'),('zoom_in','Zoom in'),('zoom_out','Zoom out'),('toggle_height','Height mode'),('toggle_atlas','Large map')]):
            ttk.Label(shortcuts,text=label).grid(row=row,column=0,sticky='w',padx=(0,16),pady=1)
            ttk.Label(shortcuts,text=(HOTKEYS[action] or 'disabled').replace('_',' ').title()).grid(row=row,column=1,sticky='w',pady=1)
        help_label(journal_data,'Exploration is saved automatically.',pady=(0,6))
        ttk.Button(journal_data,style='LMJ.Body.TButton',text='Forget current level',command=self.clear).pack(fill='x')
        show_page('Map')
        buttons=ttk.Frame(frame); buttons.pack(fill='x',pady=(12,0))
        ttk.Button(buttons,style='LMJ.Body.TButton',text='Minimize',command=self.panel.iconify).pack(side='left',fill='x',expand=True)
        ttk.Button(buttons,style='LMJ.Body.TButton',text='Exit',command=self.stop).pack(side='left',fill='x',expand=True)
        self.panel.protocol('WM_DELETE_WINDOW',self.stop)
        self.sync_controls()
        self.panel.update_idletasks()
        # Scale minimum dimensions with font metrics, cap to the available display.
        unit=font.nametofont('TkDefaultFont',root=self.root).measure('M')
        sw,sh=self.panel.winfo_screenwidth(),self.panel.winfo_screenheight()
        minw=min(int(sw*.90),max(540,unit*55)); minh=min(int(sh*.75),max(380,unit*33))
        self.panel.minsize(minw,minh)
        self.panel.geometry(f'{min(int(sw*.92),max(minw,unit*72))}x{min(int(sh*.85),max(minh,unit*65))}')
        # Bind only the control-panel toplevel, not the overlay or other dialogs.
        def scroll_page(event):
            canvas,pane=self.control_canvases[self.control_page]
            widget=event.widget
            while widget is not None and widget!=pane and widget!=canvas:
                widget=getattr(widget,'master',None)
            if widget is None: return
            if getattr(event,'num',0)==4: delta=-1
            elif getattr(event,'num',0)==5: delta=1
            else: delta=-1 if event.delta>0 else 1
            canvas.yview_scroll(delta*3,'units'); return 'break'
        self.panel.bind('<MouseWheel>',scroll_page,add='+')
        self.panel.bind('<Button-4>',scroll_page,add='+')
        self.panel.bind('<Button-5>',scroll_page,add='+')
    def set_expedition(self):
        self.route_mode=self.route_var.get(); self.passage_marks=self.passage_var.get(); self.animate_map=self.animate_var.get(); self.hide_photo=self.photo_var.get(); self.save_size(); self.last_atlas_draw=0
    def browse_expedition(self):
        from tkinter import ttk, filedialog, messagebox
        journal=self.tracker.expedition; journal.save(True)
        w=self.tk.Toplevel(self.panel); w.title('Expedition journal')
        keys=sorted((k for k,e in journal.levels.items() if e.get('rooms')),key=lambda k:tuple(int(v) for v in k[2:].split(':')))
        def info(k):
            a,b,_=k.split(':'); return level_info((int(a[2:])-1,int(b)))
        lb=self.tk.Listbox(w,width=48,height=14); lb.pack(fill='both',expand=True,padx=12,pady=8)
        for k in keys: lb.insert('end',f'{k.split(":")[0]} · {info(k)[0] or k} · {len(journal.levels[k].get("visited",[]))} rooms')
        def export(view=False):
            if not lb.curselection(): return
            k=keys[lb.curselection()[0]]; title,theme=info(k); data=archive_svg(journal.levels[k],self.notes.get(k),title or k,THEMES[theme])
            if not data: return
            if view:
                folder=ROOT/'surveys'; folder.mkdir(exist_ok=True); dest=folder/(k.replace(':','-')+'.svg')
            else: dest=filedialog.asksaveasfilename(parent=w,defaultextension='.svg',filetypes=[('Scalable vector map','*.svg')],initialfile=(title or 'Survey').replace('/','-')+'.svg')
            if dest:
                try:
                    Path(dest).write_text(data,encoding='utf-8')
                    if view: os.startfile(dest)
                except OSError as e: messagebox.showerror('Export',str(e),parent=w)
        ttk.Button(w,text='View survey',command=lambda:export(True)).pack(fill='x',padx=12,pady=4)
        ttk.Button(w,text='Export survey (SVG)',command=export).pack(fill='x',padx=12,pady=4)
    def open_field_journal(self):
        from tkinter import ttk, filedialog, messagebox
        tk=self.tk
        if self.field_window is not None and self.field_window.winfo_exists():
            self.field_window.deiconify(); self.field_window.lift(); self.field_window.focus_force(); return
        current=self.tracker.level_key
        keys=sorted(set(self.tracker.history.levels)|set(self.tracker.expedition.levels)|set(self.field_journal.pages)|({current} if current else set()),key=journal_order)
        keys=[k for k in keys if journal_order(k)[0]<99]
        if not keys:
            messagebox.showinfo('Field journal','Enter a level to begin your journal.',parent=self.panel); return
        if self.editing: self.end_edit(False)
        w=tk.Toplevel(self.root if hasattr(self,'root') else self.panel); w.withdraw(); self.field_window=w; w.title('Lara’s field journal'); w.configure(bg='#d2bc95')
        sw,sh=w.winfo_screenwidth(),w.winfo_screenheight(); sx=sy=0
        if os.name=='nt' and self.game_hwnd:
            rect=W.RECT(); pt=W.POINT(0,0)
            if clientrect(self.game_hwnd,C.byref(rect)) and toscreen(self.game_hwnd,C.byref(pt)):
                sw,sh=rect.right,rect.bottom; sx,sy=pt.x,pt.y
        bw,bh=getattr(self,'book_size',None) or (int(sw*.84),int(sh*.80))
        bw=max(1,min(max(850,bw),int(sw*.94))); bh=max(1,min(max(420,bh),int(sh*.90)))
        w.geometry(f'{bw}x{bh}{sx+(sw-bw)//2:+d}{sy+(sh-bh)//2:+d}'); w.minsize(min(850,bw),min(420,bh))
        def native_handle():
            return ancestor(w.winfo_id(),2) or w.winfo_id()
        def book_active():
            if os.name=='nt': return fg()==native_handle()
            focused=w.focus_displayof(); return focused is not None and focused.winfo_toplevel()==w
        def activate():
            if not w.winfo_exists(): return
            w.lift()
            if os.name=='nt':
                target=native_handle(); front=fg(); tid=winpid(front,None) if front else 0; own=current_thread(); attached=False
                try:
                    if tid and tid!=own: attached=bool(attach_input(own,tid,True))
                    foreground(target)
                    if fg()==target:
                        focus_window(editor.winfo_id()); editor.focus_force(); release_capture(); clip_cursor(None)
                finally:
                    if attached: attach_input(own,tid,False)
            else: editor.focus_force()

        # A bound book with a chapter index and two facing parchment pages.
        leather='#493425'; gold='#b99961'; paper='#f1e4c8'; ink='#513b27'; rule='#aa9067'
        w.configure(bg=leather)
        outer=tk.Frame(w,bg=leather,padx=12,pady=10); outer.pack(fill='both',expand=True)
        mast=tk.Frame(outer,bg=leather); mast.pack(fill='x',pady=(0,8))
        tk.Label(mast,text='Lara’s Field Journal',font=('Georgia',23,'bold'),bg=leather,fg='#f4dfb4').pack(side='left')
        tk.Label(mast,text='EXPLORATION  •  CARTOGRAPHY  •  DISCOVERIES',font=('Georgia',10),bg=leather,fg='#d6b77d').pack(side='right')
        tk.Frame(outer,bg=gold,height=2).pack(fill='x',pady=(0,8))
        body=tk.Frame(outer,bg='#79583b'); body.pack(fill='both',expand=True)
        body.grid_rowconfigure(0,weight=1); body.grid_columnconfigure(0,weight=1,minsize=140); body.grid_columnconfigure(1,weight=3,minsize=220); body.grid_columnconfigure(2,weight=3,minsize=220)
        def page(column,background):
            frame=tk.Frame(body,bg=background,highlightthickness=1,highlightbackground=rule,padx=10,pady=8)
            frame.grid(row=0,column=column,sticky='nsew',padx=(3,3),pady=4); frame.pack_propagate(False); return frame
        def section(parent,text):
            tk.Label(parent,text=text,font=('Georgia',10,'bold'),bg=parent.cget('bg'),fg='#80613f').pack(anchor='w',pady=(0,5))
            tk.Frame(parent,bg=rule,height=1).pack(fill='x',pady=(0,8))
        left=page(0,'#dfcba6'); section(left,'CHAPTER INDEX')
        listing=tk.Listbox(left,width=27,exportselection=False,bg='#e8d6b5',fg=ink,selectbackground='#866746',selectforeground='#fff1d2',font=('Georgia',11),borderwidth=0,highlightthickness=0,activestyle='none')
        listing.pack(side='left',fill='both',expand=True); scrollbar=ttk.Scrollbar(left,command=listing.yview); scrollbar.pack(side='right',fill='y'); listing.configure(yscrollcommand=scrollbar.set)
        def title(k):
            game,level,_=journal_order(k); return 'TR%d · %s'%(game,level_info((game-1,level))[0] or f'Level {level}')
        for k in keys: listing.insert('end',title(k))
        map_page=page(1,paper); section(map_page,'I.  RECORDED SURVEY')
        map_canvas=tk.Canvas(map_page,width=350,height=350,bg='#e0cba6',highlightthickness=1,highlightbackground=rule); map_canvas.pack(fill='both',expand=True)
        tk.Label(map_page,text='❦',font=('Georgia',13),bg=paper,fg=rule).pack(pady=(4,0))
        right=page(2,paper); section(right,'II.  FIELD RECORD')
        heading=tk.Label(right,text='',font=('Georgia',16,'bold'),anchor='w',justify='left',wraplength=400,bg=paper,fg=ink); heading.pack(fill='x',pady=(0,4))
        folio=tk.Label(right,text='',font=('Georgia',10,'italic'),anchor='w',bg=paper,fg='#80613f'); folio.pack(fill='x',pady=(0,8))
        right.bind('<Configure>',lambda e:heading.configure(wraplength=max(100,e.width-24)))
        editor=tk.Text(right,width=1,height=1,wrap='word',undo=True,font=('Georgia',13),padx=12,pady=10,spacing1=3,spacing2=3,spacing3=6,bg='#faf0da',fg=ink,insertbackground=ink,selectbackground='#b99b6f',selectforeground='#342518',relief='flat',highlightthickness=1,highlightbackground='#c9b18b',highlightcolor=rule)
        sc=ttk.Scrollbar(right,command=editor.yview); sc.pack(side='right',fill='y'); editor.configure(yscrollcommand=sc.set); editor.pack(side='left',fill='both',expand=True)
        state={'key':None,'job':None,'loading':False}; status=tk.StringVar(value='')
        def flush():
            if state['job'] is not None: w.after_cancel(state['job']); state['job']=None
            if state['key'] is None: return True
            try:
                self.field_journal.put(state['key'],editor.get('1.0','end-1c')); status.set('Saved'); return True
            except OSError:
                status.set('Not saved — try again'); return False
        self.field_flush=flush
        def changed(event=None):
            if not editor.edit_modified(): return
            editor.edit_modified(False)
            if state['loading']: return
            if state['job'] is not None: w.after_cancel(state['job'])
            status.set('Writing…'); state['job']=w.after(600,flush)
        def render_page(event=None):
            from expedition import draw_book_map
            k=state['key']; entry=self.tracker.expedition.levels.get(k,{})
            game,level,_=journal_order(k) if k else (1,0,0)
            notes=getattr(self,'notes',None)
            draw_book_map(map_canvas,entry,notes.get(k) if notes and k else [],THEMES[level_info((game-1,level))[1]])
        map_canvas.bind('<Configure>',render_page)
        def select(event=None):
            if not listing.curselection(): return
            k=keys[listing.curselection()[0]]
            if state['key']==k: return
            if not flush():
                listing.selection_clear(0,'end'); listing.selection_set(keys.index(state['key'])); return
            state['loading']=True; state['key']=k; heading.configure(text=title(k)); folio.configure(text=f'Chapter {keys.index(k)+1:02d} / {len(keys):02d}'); editor.delete('1.0','end'); editor.insert('1.0',self.field_journal.get(k)); editor.edit_reset(); editor.edit_modified(False); state['loading']=False; status.set('Saved'); render_page()
        def close():
            if not flush(): return
            self.book_size=(w.winfo_width(),w.winfo_height())
            if hasattr(self,'save_job'): self.save_size()
            self.field_flush=None; self.field_window=None; w.destroy()
            self.survey_shortcut.reset()
            if self.game_hwnd: foreground(self.game_hwnd)
        def export():
            if not flush() or state['key'] is None: return
            dest=filedialog.asksaveasfilename(parent=w,defaultextension='.txt',filetypes=[('Text document','*.txt')],initialfile=title(state['key']).replace('/','-')+'.txt')
            if dest:
                try: Path(dest).write_text(title(state['key'])+'\n\n'+self.field_journal.get(state['key']),encoding='utf-8')
                except OSError as e: messagebox.showerror('Export',str(e),parent=w)
        bottom=tk.Frame(outer,bg=leather); bottom.pack(fill='x',pady=(8,0))
        tk.Label(bottom,textvariable=status,bg=leather,fg='#f4dfb4').pack(side='left')
        ttk.Button(bottom,text='Close journal',command=close).pack(side='right',padx=4)
        ttk.Button(bottom,text='Export page',command=export).pack(side='right',padx=4)
        ttk.Button(bottom,text='Save',command=flush).pack(side='right',padx=4)
        # Controller navigation is active only while this book owns focus.
        pad=getattr(self,'pad',None); previous=0; neutral=False; keyboard=None; keys_ui=[]
        def gamepad_book():
            nonlocal previous,neutral,keyboard
            if not w.winfo_exists(): return
            if pad and getattr(self,'pad_enabled',False):
                buttons,_,_=pad.poll(); pressed=buttons&~previous; previous=buttons
                active=book_active()
                if active and os.name=='nt': clip_cursor(None)
                if not active: neutral=False
                elif not neutral: neutral=buttons==0
                elif keyboard is None:
                    if pressed&0x2000: close(); return
                    if pressed&3:
                        i=max(0,min(len(keys)-1,listing.curselection()[0]+(-1 if pressed&1 else 1))); listing.selection_clear(0,'end'); listing.selection_set(i); listing.see(i); select()
                    if pressed&0x8000:
                        keyboard=PadText(); status.set('Controller text entry'); keyframe.pack(fill='x',pady=4); redraw_keys()
                else:
                    if pressed&1: keyboard.move(0,-1)
                    if pressed&2: keyboard.move(0,1)
                    if pressed&4: keyboard.move(-1,0)
                    if pressed&8: keyboard.move(1,0)
                    if pressed&0x0100: keyboard.caps=not keyboard.caps
                    if pressed&0x0200: keyboard.append(' ')
                    if pressed&0x0020: keyboard.append('\n')
                    if pressed&0x1000: keyboard.choose()
                    if pressed&0x4000: keyboard.backspace()
                    if pressed&0x8000:
                        editor.insert('end-1c',keyboard.text); flush(); keyboard=None; keyframe.pack_forget()
                    elif pressed&0x2000: keyboard=None; keyframe.pack_forget(); status.set('Saved')
                    if keyboard is not None and pressed: redraw_keys()
            w.after(40,gamepad_book)
        keyframe=tk.Frame(outer,bg='#d2bc95'); keypreview=tk.Label(keyframe,bg='#eee0bf',fg='#65462c',anchor='w'); keypreview.pack(fill='x')
        keygrid=tk.Frame(keyframe,bg='#d2bc95'); keygrid.pack()
        for r in range(6):
            row=[]
            for col in range(8):
                label=tk.Label(keygrid,width=4,font=("Georgia",max(8,round(12*getattr(self,"text_scales",{}).get("keyboard",100)/100))),padx=2,pady=2,bg='#e0cba6',fg='#65462c'); label.grid(row=r,column=col,padx=1,pady=1); row.append(label)
            keys_ui.append(row)
        tk.Label(keyframe,text='D-pad: Select · A: Letter · X: Erase · Y: Append · B: Cancel · LB: Case · RB: Space · View: New Line',bg='#d2bc95',fg='#65462c').pack()
        def redraw_keys():
            keypreview.configure(text=keyboard.text+'▏')
            for r,row in enumerate(keys_ui):
                for col,label in enumerate(row): label.configure(text=keyboard.char(r,col),bg='#b59a72' if (r,col)==(keyboard.row,keyboard.col) else '#e0cba6')
        tk.Label(bottom,text='Pad: Up/Down Pages · Y: Write · B: Close',bg=leather,fg='#d6b77d').pack(side='left',padx=8)
        w.after(40,gamepad_book)
        editor.bind('<<Modified>>',changed); listing.bind('<<ListboxSelect>>',select)
        w.bind('<Control-s>',lambda e:flush()); w.protocol('WM_DELETE_WINDOW',close)
        i=keys.index(current) if current in keys else 0; listing.selection_set(i); listing.see(i); select(); w.deiconify(); w.update_idletasks(); editor.focus_set(); activate()
        if os.name=='nt':
            for delay in (80,200,400): w.after(delay,lambda: activate() if w.winfo_exists() and not book_active() and fg()==self.game_hwnd else None)
        w.bind('<Escape>',lambda e:close())
    def update_frequency_label(self):
        for k,label,unit,recommended in [('voice_note_chance','Voice when placing a field note','%',20),('voice_open_chance','Voice when opening map','%',5),('voice_cooldown','Minimum interval',' s',300)]:
            f=round(self.audio_vars[k].get())
            self.frequency_labels[k].set(f'{label}: {f}{unit}'+(' (recommended)' if f==recommended else ''))
    def reset_frequency(self):
        for k,v in [('voice_note_chance',20),('voice_open_chance',5),('voice_cooldown',300)]: self.audio_vars[k].set(v)
        self.set_audio()
    def set_audio(self):
        self.audio.cfg.update({k:(v.get() if k in ('physical','voice') else round(float(v.get()))) for k,v in self.audio_vars.items()}); self.update_frequency_label(); self.save_size()
    def audio_folder(self):
        from tkinter import filedialog
        p=filedialog.askdirectory(parent=self.panel,title='Select Tomb Raider installation or archive folder')
        if p: self.audio.cfg['game_path']=p; self.audio.cache.clear(); self.save_size()
    def audio_event(self,event):
        audio=getattr(self,'audio',None)
        if audio is None: return
        root=None
        r=getattr(self.tracker,'reader',None)
        if r and os.name=='nt':
            try:
                buf=C.create_unicode_buffer(32768); n=W.DWORD(len(buf))
                if C.windll.kernel32.QueryFullProcessImageNameW(C.c_void_p(r.handle),0,buf,C.byref(n)): root=str(Path(buf.value).parent)
            except Exception: pass
        audio.event(event,root)
    def refresh_shortcut_controls(self):
        mode=self.shortcut_mode_var.get()
        first=self.shortcut_first_var.get()
        choices=tuple(b for b in PAD_BUTTONS if b!=first)
        self.shortcut_second_box.configure(values=choices)
        if self.shortcut_second_var.get() not in choices: self.shortcut_second_var.set(choices[0])
        self.shortcut_first_box.configure(state='disabled' if mode=='Disabled' else 'readonly')
        self.shortcut_second_box.configure(state='readonly' if mode==PAD_MODES[3] else 'disabled')
    def set_pad(self):
        self.pad_enabled=self.pad_var.get(); self.interactive_atlas=self.interactive_var.get()
        self.refresh_shortcut_controls()
        self.survey_shortcut=SurveyShortcut(self.shortcut_mode_var.get(),self.shortcut_first_var.get(),self.shortcut_second_var.get())
        self.save_size()
    def begin_edit(self):
        if self.editing: return
        if not self.game_hwnd or not self.tracker.level_key: return
        if not self.atlas: self.toggle_atlas()
        self.editing=True; self.cursor=None; self.atlas_zoom=1.; self.pan_x=self.pan_z=0
        self.edit_started=time.monotonic(); self.edit_level=self.tracker.level_key; self.projection=None
        if self.pad_enabled: self.pad.previous=self.pad.poll()[0]
        setstyle(self.hwnd,-20,getstyle(self.hwnd,-20)&~(0x08000000|0x20))
        self.place(self.game_hwnd); self.root.update_idletasks()
        # Request focus without synthesizing game input. If refused, retain
        # the survey and allow the user to click it to activate.
        if self.bounds:
            x,y,n=self.bounds; poswin(self.hwnd,C.c_void_p(-1),x,y,n,n,0x0040|0x0020)
        showwin(self.hwnd,5); self.request_editor_focus()
        self.editor_focused=False; self.pad_neutral=False
    def request_editor_focus(self):
        if not self.editing: return
        front=fg(); tid=winpid(front,None) if front else 0; own=current_thread(); attached=False
        try:
            if tid and tid!=own: attached=bool(attach_input(own,tid,True))
            foreground(self.hwnd)
            if fg()==self.hwnd:
                focus_window(self.root.winfo_id()); self.root.focus_force(); self.canvas.focus_set(); self.release_editor_cursor()
        finally:
            if attached: attach_input(own,tid,False)
        self.last_atlas_draw=0
    def release_editor_cursor(self):
        # Never change cursor clipping while the game or another application is foreground.
        if not self.editing or fg()!=self.hwnd: return False
        release_capture()
        return bool(clip_cursor(None))
    def end_edit(self,return_focus=True):
        if not self.editing: return
        self.left_origin=None; self.drag_origin=None; self.editing=False; self.cursor=None; self.projection=None; self.atlas_zoom=1.; self.pan_x=self.pan_z=0; self.pad_text=None
        setstyle(self.hwnd,-20,getstyle(self.hwnd,-20)|0x08000000|0x20)
        if self.atlas: self.toggle_atlas()
        self.hide()
        if return_focus and self.game_hwnd: foreground(self.game_hwnd)
    def can_pan(self,event=None):
        if not self.editing or self.pad_text is not None or not self.projection or not self.view_bounds or getattr(self,'note_dialog',False): return False
        if event is None: return True
        l,t,r,b=self.view_bounds
        return l<=event.x<=r and t<=event.y<=b
    def start_drag(self,event):
        self.drag_origin=(event.x,event.y) if self.can_pan(event) else None
    def drag_survey(self,event):
        if not self.can_pan() or getattr(self,'drag_origin',None) is None: return
        x,y=self.drag_origin; self.drag_origin=(event.x,event.y); scale=self.projection[-1]
        if scale<=0: return
        self.pan_x-=(event.x-x)/scale; self.pan_z+=(event.y-y)/scale
        self.last_input='keyboard'; self.last_atlas_draw=0
    def finish_drag(self,event=None):
        self.drag_origin=None
    def start_left_drag(self,event):
        self.left_origin=None; self.left_moved=False; self.left_double=False
        if self.editing and self.pad_text is None and not getattr(self,'note_dialog',False):
            for i,(l,t,r,b) in enumerate(getattr(self,'symbol_hitboxes',())):
                if l<=event.x<=r and t<=event.y<=b:
                    if hasattr(self,'hwnd') and not getattr(self,'editor_focused',False): self.request_editor_focus()
                    self.last_input='keyboard'; self.select_note_symbol(i); return
        if self.can_pan(event):
            if hasattr(self,'hwnd') and not getattr(self,'editor_focused',False): self.request_editor_focus()
            self.left_origin=(event.x,event.y); self.start_drag(event)
    def start_double_click(self,event):
        self.start_left_drag(event); self.left_double=self.left_origin is not None
    def drag_left(self,event):
        origin=getattr(self,'left_origin',None)
        if origin is None or not self.can_pan(): return
        if not self.left_moved and math.hypot(event.x-origin[0],event.y-origin[1])<5: return
        self.left_moved=True; self.drag_survey(event)
    def finish_left_drag(self,event):
        origin=getattr(self,'left_origin',None)
        if origin is not None and self.can_pan():
            self.drag_left(event)
            if not self.left_moved and self.can_pan(event):
                self.note_click(event)
                if self.left_double:
                    self.left_origin=None; self.finish_drag(); self.edit_note(); return
        self.left_origin=None; self.finish_drag()
    def note_click(self,event):
        if self.editing and hasattr(self,'hwnd') and not getattr(self,'editor_focused',False): self.request_editor_focus()
        if self.editing and self.pad_text is None and self.projection and self.view_bounds:
            l,t,r,b=self.view_bounds
            if not (l<=event.x<=r and t<=event.y<=b): return
            cx,cy,x,z,scale=self.projection
            self.cursor=(x+(event.x-cx)/scale,z-(event.y-cy)/scale); self.last_input='keyboard'; self.last_atlas_draw=0
    def move_cursor(self,dx,dz,source='keyboard'):
        if not self.editing or getattr(self,'pad_text',None) is not None or self.cursor is None or not self.projection: return
        scale=self.projection[-1]; x,z=self.cursor
        self.cursor=(x+dx/scale,z+dz/scale); self.last_input=source; self.last_atlas_draw=0
        if self.view_bounds:
            cx,cy,ox,oz,_=self.projection; l,t,r,b=self.view_bounds
            sx=cx+(self.cursor[0]-ox)*scale; sy=cy-(self.cursor[1]-oz)*scale
            self.pan_x+=(sx-max(l+25,min(r-25,sx)))/scale
            self.pan_z-=(sy-max(t+25,min(b-25,sy)))/scale
    def fit_survey(self):
        if self.editing and self.pad_text is None:
            self.atlas_zoom=1.; self.pan_x=self.pan_z=0; self.cursor=None; self.last_atlas_draw=0
    def survey_zoom(self,factor):
        if not self.editing or self.pad_text is not None: return
        self.atlas_zoom=max(1.,min(8.,self.atlas_zoom*factor)); self.last_atlas_draw=0
        if self.atlas_zoom==1: self.pan_x=self.pan_z=0
        elif self.cursor is not None and self.projection:
            _,_,ox,oz,_=self.projection
            self.pan_x+=self.cursor[0]-ox; self.pan_z+=self.cursor[1]-oz
    def field_note_zoom(self, atlas):
        if atlas:
            return getattr(self, 'atlas_zoom', 1.) if getattr(self, 'editing', False) else 1.
        return self.zoom / DEFAULT_MAP_ZOOM
    def field_note_radius(self, size, atlas):
        base=max(11, round(size*.012)) if atlas else max(7,min(10,round(size*.018)))
        return base * self.field_note_zoom(atlas)
    def nearest_note(self):
        if self.cursor is None or not self.projection: return None
        notes=self.notes.get(self.tracker.level_key); x,z=self.cursor
        self.survey_groups()
        chosen=getattr(self,'floor_band',None)
        if chosen is not None: notes=[n for n in notes if self.survey_band(n['y'])==chosen]
        if chosen is None and self.atlas_mode!='all' and self.last_player is not None:
            ref=floor_reference(self.tracker.cells,self.last_player); notes=[n for n in notes if abs(n['y']-ref)<=self.elevation_tolerance()]
        candidate=min(notes,key=lambda n:math.hypot(n['x']-x,n['z']-z),default=None)
        return candidate if candidate and math.hypot(candidate['x']-x,candidate['z']-z)*self.projection[-1]<max(20,self.field_note_radius(getattr(self,'atlas_size',648),True)+4) else None
    def select_note_symbol(self,index):
        if not self.editing or getattr(self,'pad_text',None) is not None or getattr(self,'note_dialog',False): return
        self.symbol_index=index%len(NOTE_SYMBOLS)
        self.last_atlas_draw=0
    def current_note_symbol(self):
        return NOTE_SYMBOLS[getattr(self,'symbol_index',0)%len(NOTE_SYMBOLS)]
    def annotation_floor(self):
        p=self.last_player
        if p is None: return 0
        x,z=self.cursor; ref=floor_reference(self.tracker.cells,p)
        self.survey_groups()
        chosen=getattr(self,'floor_band',None)
        if chosen is not None: ref=chosen
        cell=next((c for c in display_layer([c for c in self.tracker.cells if chosen is None or self.survey_band(c.floor)==chosen],p,'all' if chosen is not None else self.atlas_mode,ref,self.elevation_tolerance(),selected_floor=chosen is not None).values() if c.x<=x<c.x+TILE and c.z<=z<c.z+TILE),None)
        return cell.floor if cell else ref
    def cancel_text_or_close(self):
        if self.pad_text is not None: self.pad_text=None; self.last_atlas_draw=0
        else: self.end_edit()
    def finish_text_or_edit(self):
        if self.pad_text is not None: self.finish_pad_text()
        else: self.edit_note()
    def begin_pad_text(self):
        if self.cursor is None: return
        self.pad_text_old=self.nearest_note(); self.pad_text_level=self.tracker.level_key
        self.pad_text=PadText(self.pad_text_old['text'] if self.pad_text_old else ''); self.last_atlas_draw=0
    def finish_pad_text(self):
        if self.pad_text is None: return
        text=self.pad_text.text; self.pad_text=None
        self.commit_note(text,self.pad_text_old,self.pad_text_level); self.last_atlas_draw=0
    def commit_note(self,text,old,level):
        if text is not None and self.tracker.level_key==level and self.editing:
            try:
                if old:
                    old['text']=text.strip()[:100]; self.notes.save()
                else: self.notes.add(level,*self.cursor,self.annotation_floor(),text.strip(),self.current_note_symbol())
                self.audio_event('write')
            except OSError: logging.exception('Unable to save annotations')
            self.last_atlas_draw=0
    def edit_note(self,quick=False):
        if not self.editing or self.cursor is None or self.note_dialog or self.pad_text is not None: return
        old=self.nearest_note(); level=self.tracker.level_key
        if not level: return
        if quick:
            if old:
                symbol=self.current_note_symbol()
                if symbol=='Pin': old.pop('symbol',None)
                else: old['symbol']=symbol
                try: self.notes.save()
                except OSError: logging.exception('Unable to save field note symbol')
                self.last_atlas_draw=0; return
            text=''
        else:
            from tkinter import simpledialog
            self.note_dialog=True
            try: text=simpledialog.askstring('Field note','Field note (100 characters):',initialvalue=old['text'] if old else '',parent=self.root)
            finally: self.note_dialog=False
        self.commit_note(text,old,level)
    def delete_note(self):
        if not self.editing or self.pad_text is not None: return
        old=self.nearest_note()
        if old:
            self.notes.get(self.tracker.level_key).remove(old)
            try: self.notes.save(); self.audio_event('erase')
            except OSError: logging.exception('Unable to save annotations')
            self.last_atlas_draw=0
    def controller(self,game_active,editor_active):
        shortcut=self.survey_shortcut
        if not self.pad_enabled or getattr(self,'field_window',None) is not None:
            shortcut.reset(); return
        if not self.editing and shortcut.mode=='Disabled': return
        buttons,lx,ly=self.pad.poll(); pressed=buttons&~self.pad.previous; self.pad.previous=buttons
        active=(game_active or editor_active) and not getattr(self,'note_dialog',False) and getattr(self,'pad_text',None) is None
        if not getattr(self.pad,'connected',True):
            shortcut.reset(); self.pad_neutral=False; return
        fire,pressed=shortcut.step(buttons,pressed,active,time.monotonic())
        if fire:
            if self.editing: self.end_edit()
            elif self.atlas: self.toggle_atlas()
            else: self.begin_edit()
            return
        if not self.editing: return
        if not (self.editing and editor_active and not self.note_dialog):
            self.pad_neutral=False
            return
        if not getattr(self,'pad_neutral',False):
            if (buttons&0xffff)==0 and abs(lx)<8000 and abs(ly)<8000: self.pad_neutral=True
            return
        if time.monotonic()-self.edit_started<.35: return
        if pressed or abs(lx)>8000 or abs(ly)>8000: self.last_input='controller'
        if self.pad_text is not None:
            t=self.pad_text
            if pressed&0x2000: self.cancel_text_or_close(); return
            if pressed&0x8000: self.finish_pad_text(); return
            if pressed&0x0001: t.move(0,-1)
            if pressed&0x0002: t.move(0,1)
            if pressed&0x0004: t.move(-1,0)
            if pressed&0x0008: t.move(1,0)
            if pressed&0x1000: t.choose()
            if pressed&0x4000: t.backspace()
            if pressed&0x0100: t.caps=not t.caps
            if pressed&0x0200: t.append(' ')
            if pressed: self.last_atlas_draw=0
            return
        if self.cursor is not None and self.projection:
            dx=lx/32768 if abs(lx)>8000 else 0; dz=ly/32768 if abs(ly)>8000 else 0
            if dx or dz: self.move_cursor(dx*12,dz*12,source='controller')
        if pressed&0x0004: self.select_note_symbol(getattr(self,'symbol_index',0)-1)
        if pressed&0x0008: self.select_note_symbol(getattr(self,'symbol_index',0)+1)
        if pressed&0x0001: self.step_floor(-1)
        if pressed&0x0002: self.step_floor(1)
        if pressed&0x0080 and not buttons&0x0040: self.fit_survey()
        if pressed&0x1000: self.edit_note(quick=True)
        if pressed&0x8000: self.begin_pad_text()
        if pressed&0x0020: self.open_field_journal(); return
        if pressed&0x4000: self.delete_note()
        if pressed&0x2000: self.end_edit(); return
        if pressed&0x0100: self.survey_zoom(1/1.2)
        if pressed&0x0200: self.survey_zoom(1.2)
    def sync_controls(self):
        self.toggle_button.configure(text='Hide minimap' if self.enabled else 'Show minimap')
        self.zoom_label.set('Zoom: %.0f%%'%(self.zoom/20*100))
        self.mode_label.set(MODE_LABELS[self.mode])
        self.size_label.set(f'Map size: {self.size} × {self.size} pixels')
    def stop(self):
        if self.stopped: return
        if self.field_flush is not None and not self.field_flush(): return
        self.stopped=True; self.save_size(); self.tracker.disconnect(); self.root.destroy()
    def is_game_foreground(self):
        h=fg(); pid=W.DWORD(); winpid(h,C.byref(pid)); return h if self.tracker.reader and pid.value==self.tracker.reader.pid else None
    def hide(self):
        if self.shown: showwin(self.hwnd,0); self.shown=False
    def place(self,h):
        SIZE=self.size
        rect=W.RECT(); pt=W.POINT(0,0)
        if not clientrect(h,C.byref(rect)) or not toscreen(h,C.byref(pt)): self.hide(); return False
        if self.atlas:
            SIZE=max(1,int(min(rect.right,rect.bottom)*.90))
            self.atlas_size=SIZE
            x=pt.x+(rect.right-SIZE)//2; y=pt.y+(rect.bottom-SIZE)//2
        else:
            if rect.right<SIZE+20 or rect.bottom<SIZE+20: self.hide(); return False
            dx,dy=minimap_offset(rect.right,rect.bottom,SIZE,getattr(self,'minimap_position',(100,0)))
            x=pt.x+dx; y=pt.y+dy
        if not self.shown or self.bounds!=(x,y,SIZE):
            if getattr(self,'transition_pending',False):
                # Synchronize Tk geometry with native placement while transparent.
                self.root.geometry(f'{SIZE}x{SIZE}{x:+d}{y:+d}'); self.root.update_idletasks()
            poswin(self.hwnd,C.c_void_p(-1),x,y,SIZE,SIZE,0x0010|0x0040); self.bounds=(x,y,SIZE); self.shown=True
        return True
    def shortcuts(self,active,editor_active=False):
        # Poll only the configured non-modifier keys; never register or swallow game input.
        for action,name in HOTKEYS.items():
            if not name: continue
            vk=VK_NAMES[name]; held=bool(key(vk)&0x8000)
            if held and not self.keys.get(vk):
                if editor_active and not self.note_dialog and action in ('toggle_atlas','toggle'): self.cancel_text_or_close()
                elif self.editing and active and not self.note_dialog and action in ('toggle_atlas','toggle'): self.end_edit()
                elif editor_active and not self.note_dialog and action=='toggle_height' and self.pad_text is None: self.toggle_height()
                elif active and not self.editing:
                    if action=='toggle_atlas' and self.interactive_atlas:
                        if self.atlas: self.toggle_atlas()
                        else: self.begin_edit()
                    else: getattr(self,action)()
            self.keys[vk]=held
    def toggle_atlas(self):
        if getattr(self,'editing',False): self.end_edit(); return
        self.root.attributes('-alpha',0.0); self.hide(); self.transition_pending=True
        self.atlas=not self.atlas; self.floor_band=None; self.animation_start=None; self.audio_event('open' if self.atlas else 'close'); self.bounds=None; self.tracker.last_geometry=0; self.tracker.last_objects=0
        self.last_atlas_draw=0; self.apply_shape()
        if not self.atlas: self.root.geometry(f'{self.size}x{self.size}')
    def toggle(self):
        if self.atlas: self.toggle_atlas(); return
        self.enabled=not self.enabled; self.sync_controls()
    def zoom_in(self): self.zoom=min(40,self.zoom*1.25); self.sync_controls()
    def zoom_out(self): self.zoom=max(6,self.zoom/1.25); self.sync_controls()
    def set_mode(self,mode): self.mode=mode; self.sync_controls()
    def elevation_tolerance(self):
        return ELEVATION_TOLERANCES.get(getattr(self,'floor_group',DEFAULT_FLOOR_GROUP),DEFAULT_ELEVATION_TOLERANCE)
    def survey_groups(self):
        mode=getattr(self,'floor_group',DEFAULT_FLOOR_GROUP)
        cells=getattr(getattr(self,'tracker',None),'cells',None)
        cached=getattr(self,'_survey_groups_cache',None)
        if cached is not None and cached[0] is cells and cached[1]==mode:
            return cached[2:]
        width=FLOOR_GROUPS[mode]; limit=FLOOR_LIMITS[mode]
        bands=sorted({band(c.floor,width) for c in (cells or ())})
        mapping={}
        if len(bands)>limit:
            for i in range(limit):
                group=bands[i*len(bands)//limit:(i+1)*len(bands)//limit]
                representative=group[len(group)//2]
                mapping.update((y,representative) for y in group)
        representatives=sorted(set(mapping.values())) if mapping else bands
        self._survey_groups_cache=(cells,mode,width,bands,mapping,representatives)
        # If discovery changes the grouping, avoid retaining an invalid floor.
        chosen=getattr(self,'floor_band',None)
        if chosen is not None and chosen not in representatives:
            self.floor_band=min(representatives,key=lambda y:abs(y-chosen)) if representatives else None
        return width,bands,mapping,representatives
    def survey_band(self,y):
        width,bands,mapping,_=self.survey_groups()
        original=band(y,width)
        if not mapping: return original
        if original in mapping: return mapping[original]
        return mapping[min(bands,key=lambda v:abs(v-original))]
    def survey_bands(self):
        return self.survey_groups()[3]
    def set_floor_group(self,value):
        if value not in FLOOR_GROUPS: return
        self.floor_group=value; self.floor_band=None; self.last_atlas_draw=0
        self.save_size()
    def step_floor(self,direction):
        if not self.atlas: return
        bands=self.survey_bands()
        if not bands: return
        current=getattr(self,'floor_band',None)
        if current not in bands:
            p=getattr(self,'last_player',None)
            ref=self.survey_band(floor_reference(self.tracker.cells,p)) if p is not None else 0
            i=min(range(len(bands)),key=lambda i:abs(bands[i]-ref))
            # Start from Lara's group, then actually move in the requested direction.
            # At the outermost group select Lara's floor rather than skipping it.
            self.floor_band=bands[max(0,min(len(bands)-1,i+direction))]
        else:
            i=bands.index(current)+direction
            self.floor_band=bands[i] if 0<=i<len(bands) else None
        self.atlas_mode='all'; self.last_atlas_draw=0
    def toggle_height(self):
        if self.atlas:
            current=getattr(self,'floor_band',None)
            bands=self.survey_bands()
            if current is not None:
                i=bands.index(current) if current in bands else -1
                self.floor_band=bands[i+1] if i+1<len(bands) else None
                if self.floor_band is None: self.atlas_mode='nearby'
            elif self.atlas_mode=='room' and bands: self.floor_band=bands[0]; self.atlas_mode='all'
            else: self.atlas_mode=MODES[(MODES.index(self.atlas_mode)+1)%len(MODES)]
            self.last_atlas_draw=0
        else: self.set_mode(MODES[(MODES.index(self.mode)+1)%len(MODES)])
    def apply_shape(self):
        circle=self.shape=='circle' and not self.atlas
        region=ellipse_region(0,0,self.size,self.size) if circle else None
        if circle and not region: raise OSError('Unable to create circular window region')
        if not set_region(self.hwnd,region,True):
            if region: delete_region(region)
            logging.warning('Unable to change window region')
    def set_shape(self,shape):
        self.shape=shape; self.apply_shape(); self.save_size()
    def set_text_scale(self,key,value):
        n=max(70,min(160,round(float(value))))
        self.text_scales[key]=n
        self.text_scale_labels[key].set(f'{ {"mini":"Minimap text","survey":"Large map text","keyboard":"Virtual keyboard size"}[key]}: {n}%')
        self.last_atlas_draw=0
        if self.save_job is not None: self.root.after_cancel(self.save_job)
        self.save_job=self.root.after(500,self.save_size)
    def set_labels(self):
        self.labels={k:v.get() for k,v in self.label_vars.items()}; self.save_size()
    def set_markers(self):
        self.show_field_notes=self.field_notes_var.get(); self.marker_master=self.marker_master_var.get(); self.tracker.marker_enabled=self.marker_master; self.marker_options={k:v.get() for k,v in self.marker_vars.items()}; self.save_size()
    def set_rotation(self):
        self.rotation=self.rotation_var.get(); self.save_size()
    def set_border(self):
        self.fancy_border=self.border_var.get(); self.save_size()
    def set_theme(self,theme):
        self.theme=theme; self.save_size()
    def set_minimap_position(self,axis,value):
        x,y=getattr(self,'minimap_position',(100,0)); n=max(0,min(100,round(float(value))))
        self.minimap_position=(n,y) if axis=='x' else (x,n)
        self.position_vars[axis].set(n)
        title='Horizontal (Left / Right)' if axis=='x' else 'Vertical (Top / Bottom)'
        self.position_labels[axis].set(f'{title}: {n}%')
        self.bounds=None
        if self.save_job is not None: self.root.after_cancel(self.save_job)
        self.save_job=self.root.after(500,self.save_size)
    def reset_minimap_position(self):
        self.set_minimap_position('x',100); self.set_minimap_position('y',0)
        self.save_size()
    def set_size(self,value):
        size=max(MIN_SIZE,min(MAX_SIZE,round(float(value)/10)*10))
        if size==self.size: return
        self.size=size; self.size_var.set(size); self.bounds=None
        if not self.atlas: self.root.geometry(f'{size}x{size}'); self.canvas.configure(width=size,height=size)
        self.root.update_idletasks(); self.apply_shape(); self.tracker.last_geometry=0; self.sync_controls()
        if self.save_job is not None: self.root.after_cancel(self.save_job)
        self.save_job=self.root.after(500,self.save_size)
    def save_size(self):
        if self.save_job is not None:
            self.root.after_cancel(self.save_job); self.save_job=None
        try:
            path=ROOT/'settings.json'
            try: cfg=json.loads(path.read_text(encoding='utf-8'))
            except FileNotFoundError: cfg={}
            if not isinstance(cfg,dict): raise ValueError('settings must be an object')
            cfg.pop('gamepad_l3',None); cfg.pop('gamepad_open_chord',None)
            cfg.update(floor_group=getattr(self,'floor_group',DEFAULT_FLOOR_GROUP),minimap_position=dict(zip(('x','y'),getattr(self,'minimap_position',(100,0)))),book_size=self.book_size,text_scales=self.text_scales,size=self.size,shape=self.shape,theme=self.theme,labels=self.labels,rotation=self.rotation,ornate_border=self.fancy_border,markers_enabled=self.marker_master,show_field_notes=getattr(self,'show_field_notes',True),markers=self.marker_options,gamepad_enabled=self.pad_enabled,gamepad_shortcut=dict(mode=self.survey_shortcut.mode,first=self.survey_shortcut.first,second=self.survey_shortcut.second),interactive_atlas=self.interactive_atlas,audio=self.audio.cfg,route_mode=self.route_mode,passage_marks=self.passage_marks,animate_map=self.animate_map,hide_photo=self.hide_photo); atomic_json(path,cfg)
        except (OSError,ValueError,TypeError): logging.exception('Unable to save size setting')
    def clear_trail(self):
        from tkinter import messagebox
        key=self.tracker.level_key
        if key is None:
            messagebox.showinfo('Exploration trail','Load a level first.',parent=self.panel); return
        if messagebox.askyesno('Reset exploration trail?', 'Erase the recorded route for this level only? Discovered rooms, markers, field notes and journal pages will be kept. Recording will continue from your current position.',parent=self.panel):
            self.tracker.expedition.clear_route(key); self.last_atlas_draw=0
    def clear(self):
        from tkinter import messagebox
        if self.tracker.level_key is None:
            messagebox.showinfo('Exploration','Load a level first.',parent=self.panel); return
        if messagebox.askyesno('Forget this level?', 'Erase the minimap discoveries for this level only? Other levels are not affected.',parent=self.panel):
            self.tracker.clear_current()
    def parchment(self,size,theme):
        # Cached procedural paper, no external artwork or dependencies. Low-resolution
        # grain is enlarged by Tk; text and map linework remain full resolution.
        cloth=getattr(self,"atlas",False); shape="square" if cloth else getattr(self,"shape","square")
        if self.paper_size==(size,theme,shape,cloth): return self.paper
        n=max(1,size//(2 if size<=400 else 5)); rng=random.Random(137); data=bytearray()
        for y in range(n):
            for x in range(n):
                edge=(n/2-math.hypot(x-n/2,y-n/2)) if shape=="circle" else min(x,y,n-1-x,n-1-y)
                shade=min(1.,max(0.,edge/24))*20-20
                mottling=4*math.sin(x*.11+y*.09)+3*math.cos(y*.23-x*.08)+2*math.sin(x*.37+y*.22)+rng.uniform(-3,3)+shade
                if cloth:
                    mottling+= (2 if x%2 else -2)+(2 if y%2 else -2)+5*math.sin(x*.07)*math.sin(y*.035)
                data.extend(max(0,min(255,round(v+mottling))) for v in THEMES[theme][0])
        img=self.tk.PhotoImage(data=f'P6\n{n} {n}\n255\n'.encode()+data,format='PPM')
        factor=math.ceil(size/n); self.paper=img.zoom(factor,factor); self.paper_size=(size,theme,shape,cloth)
        return self.paper
    def draw(self,p,status):
        self.symbol_hitboxes=[]
        atlas=getattr(self,'atlas',False); SIZE=self.atlas_size if atlas else self.size; c=self.canvas; c.delete('all')
        if atlas: self.survey_groups()
        from tkinter import font as tkfont
        labels=getattr(self,'labels',START_LABELS)
        mode=self.atlas_mode if atlas else self.mode
        header,legend,count=(labels.get(k,True) for k in ('header','elevation','exploration'))
        circle=not atlas and getattr(self,'shape','square')=='circle'
        size=SIZE; pad=max(12,round(size*.04)); mid=size/2
        factor=1.12 if labels.get('large_text',True) else 1.
        text_scale=getattr(self,'text_scales',{}).get('survey' if atlas else 'mini',100)/100
        cache=getattr(self,'font_metrics',None)
        if cache is None: self.font_metrics=cache={}
        def font(px,bold=False):
            k=(px,bold)
            if k not in cache: cache[k]=tkfont.Font(root=self.root,family='Georgia',size=-px,weight='bold' if bold else 'normal')
            return cache[k]
        def chord(y,h=0):
            if not circle: return size-2*pad
            d=max(abs(y-mid),abs(y+h-mid)); return 2*math.sqrt(max(0,(mid-11)**2-d*d))
        def fit(strings,px,y,bold=False,columns=1):
            while px>8:
                ft=font(px,bold); h=ft.metrics('linespace')
                if max(ft.measure(t) for t in strings)+6<=chord(y,h)/columns: break
                px-=1
            return font(px,bold)
        theme=theme_for(getattr(self.tracker,'identity',None),getattr(self,'theme','auto')); base,ink,rule,border,inner,colors=THEMES[theme]
        c.create_image(0,0,image=self.parchment(size,theme),anchor='nw')
        lo=pad; hi=size-pad; small=max(9,round((max(11,round(size*.027*factor)) if atlas else min(26,max(11,round(size*.027*factor))))*text_scale)); large=max(10,round((max(12,round(size*.036*factor)) if atlas else min(36,max(12,round(size*.033*factor))))*text_scale))
        if header:
            top=round(size*.12) if circle else pad
            name,_=level_info(getattr(self.tracker,'identity',None))
            title=name or status.replace('  |  ',' · ').title().replace('Tr','TR')
            # Split the long debug heading in a circular map for more legible type.
            detail=MODE_LABELS[mode]+(' · Survey map' if atlas else '')
            if atlas and getattr(self,'floor_band',None) is not None:
                bands=self.survey_bands()[::-1]
                if self.floor_band in bands:
                    detail=f'Floor {bands.index(self.floor_band)+1} / {len(bands)}'
                    if p is not None:
                        relative=self.floor_band-self.survey_band(floor_reference(self.tracker.cells,p))
                        detail+=' · '+('Lara’s elevation' if relative==0 else 'Above Lara' if relative<0 else 'Below Lara')
            if circle and ' · Room ' in title:
                title,room=title.split(' · Room ',1); detail=f'Room {room} · {detail}'
            tf=fit([title],large,top,True); ty=top+tf.metrics('linespace')+3
            df=fit([detail],small,ty)
            c.create_text(mid,top,text=title,anchor='n',fill=ink,font=tf)
            c.create_text(mid,ty,text=detail,anchor='n',fill=border,font=df)
            lo=ty+df.metrics('linespace')+10
            w=chord(lo-4)*.85; c.create_line(mid-w/2,lo-4,mid+w/2,lo-4,fill=rule)
        # Reserve only the space needed by enabled footer labels.
        count_text='%d / %d rooms explored'%(len(self.tracker.visited),self.tracker.room_total)
        editing=atlas and getattr(self,'editing',False)
        if editing:
            # Separate two instruction lines from the geometry and existing legend.
            hints=['A: Place / Change Symbol  ·  Y: Field Note  ·  X: Erase  ·  B: Close  ·  LB/RB: Zoom',
                   'D-pad Left/Right: Symbol  ·  Up/Down: Floors  ·  R3: Fit  ·  View: Journal  ·  Stick: Cursor'] if self.pad_enabled and self.last_input=='controller' else ['Click / Arrows: Cursor  ·  Enter: Field Note  ·  Delete: Erase  ·  Esc: Close','Drag: Pan  ·  Wheel: Zoom  ·  Home: Fit  ·  G/H: Floor Down/Up  ·  J: Journal']
            selected=self.nearest_note()
            if not getattr(self,'editor_focused',True): hints[0]='Click Map to Activate Controls · Insert: Close · Pause Game First'
            hints.append(('Symbol: '+self.current_note_symbol()+(' · 1–6: Select · P: Place / Change' if self.last_input!='controller' else ''))+(' · Selected: '+note_symbol(selected) if selected else ''))
            f=fit(hints,min(small,round(size*.035)),size-pad-70); line=f.metrics('linespace')+3
            width=(size-2*pad)/len(NOTE_SYMBOLS)
            pf=fit([f'{i+1} {symbol}' for i,symbol in enumerate(NOTE_SYMBOLS)],small,size-pad,columns=len(NOTE_SYMBOLS))
            palette_height=max(line+2,pf.metrics('linespace')+8)
            hi=size-pad-line*3-palette_height-12
            for i,hint in enumerate(hints): c.create_text(mid,hi+7+i*line,text=hint,anchor='n',fill=ink,font=f)
            # Clickable symbol palette, deliberately outside the panning area.
            y=hi+7+3*line
            for i,symbol in enumerate(NOTE_SYMBOLS):
                x=pad+i*width; bounds=(x+1,y,x+width-1,y+palette_height)
                self.symbol_hitboxes.append(bounds)
                if symbol==self.current_note_symbol(): c.create_rectangle(*bounds,fill=inner,outline=border)
                c.create_text(x+width/2,y+palette_height/2,text=f'{i+1} {symbol}',fill=ink,font=pf)
        if count:
            y=round(size*.85) if circle else hi-small-5
            cf=fit([count_text],small,y); ch=cf.metrics('linespace')
            if not circle: y=hi-ch-5
            c.create_text(mid,y,text=count_text,anchor='n',fill=ink,font=cf)
            hi=y-7
        if legend:
            names=('Higher','Same level','Lower')
            px=small
            while True:
                lf=font(px); icon=max(6,round(lf.metrics('linespace')*.52)); gap=max(2,round(icon*.25)); height=icon+gap+lf.metrics('linespace')
                y=min(hi-height-7,round(size*.80)) if circle else hi-height-7
                w=min(size-2*pad,chord(y,height)*.97)
                if px<=8 or max(icon,max(lf.measure(t) for t in names))+6<=w/3: break
                px-=1
            for i,(label,col) in enumerate(zip(names,colors)):
                x=mid-w/2+(i+.5)*w/3
                c.create_rectangle(x-icon/2,y,x+icon/2,y+icon,fill=col,outline=border,width=max(1,round(icon/12)),tags=('elevation_swatch',))
                c.create_text(x,y+icon+gap,text=label,anchor='n',fill=ink,font=lf)
            hi=y-7
        if count or legend:
            w=chord(hi+4)*.85; c.create_line(mid-w/2,hi+4,mid+w/2,hi+4,fill=rule)
        # Geometry and headings use the same rotation, clipped before painting.
        if circle: pad=14
        if p is None: return
        cx,cy=size/2,(lo+hi)/2; scale=self.zoom/TILE
        rotation='fixed' if atlas else getattr(self,'rotation','fixed'); transform=map_transform(p.camera_yaw if p.camera_yaw is not None else 0,rotation)
        origin_x,origin_z=p.x,p.z
        if atlas:
            origin_x,origin_z,scale=atlas_view(self.tracker.cells,p,size-2*pad,hi-lo)
            if getattr(self,'editing',False):
                if self.cursor is None: self.cursor=(p.x,p.z)
                scale*=self.atlas_zoom
                origin_x+=self.pan_x; origin_z+=self.pan_z
                self.projection=(cx,cy,origin_x,origin_z,scale); self.view_bounds=(pad,lo,size-pad,hi)
        def screen(x,z):
            dx,dy=transform((x-origin_x)*scale,-(z-origin_z)*scale)
            return cx+dx,cy+dy
        element_zoom=self.field_note_zoom(atlas)
        def stroke(n): return max(1,n*element_zoom)
        def dashes(*values): return tuple(max(1,round(v*element_zoom)) for v in values)
        planes=[(-1,0,-pad),(1,0,size-pad),(0,-1,-lo),(0,1,hi)]
        if circle:
            radius=mid-13
            for i in range(32):
                a=math.cos(i*math.tau/32); b=math.sin(i*math.tau/32)
                planes.append((a,b,radius*math.cos(math.pi/32)+mid*(a+b)))
        def inside(q): return all(a*q[0]+b*q[1]<=d for a,b,d in planes)
        def faded(col): return '#'+''.join(f'{round(int(col[i:i+2],16)*.65+base[j]*.35):02x}' for j,i in enumerate((1,3,5)))
        palette={k:(v,faded(v)) for k,v in zip(('higher','level','lower'),colors)}
        reference=floor_reference(self.tracker.cells,p)
        chosen=getattr(self,'floor_band',None) if atlas else None
        if chosen is not None: reference=chosen; mode='all'
        tolerance=self.elevation_tolerance()
        visible=display_layer([c for c in self.tracker.cells if chosen is None or self.survey_band(c.floor)==chosen],p,mode,reference,tolerance,selected_floor=chosen is not None)
        onscreen=[]
        for (x,z),cell in visible.items():
            corners=[screen(x,z),screen(x+TILE,z),screen(x+TILE,z+TILE),screen(x,z+TILE)]
            xs,ys=zip(*corners)
            if max(xs)<pad or min(xs)>size-pad or max(ys)<lo or min(ys)>hi: continue
            clipped=corners if all(inside(q) for q in corners) else clip_polygon(corners,planes)
            if len(clipped)<3: continue
            fill=palette['level' if chosen is not None else elevation(cell,reference,tolerance)][0 if cell.room==p.room else 1]
            c.create_polygon(*[v for q in clipped for v in q],fill=fill,outline='')
            onscreen.append((x,z,cell,corners))
        for x,z,cell,q in onscreen:
            for dx,dz,i,j in [(0,-TILE,0,1),(TILE,0,1,2),(0,TILE,2,3),(-TILE,0,3,0)]:
                other=visible.get((x+dx,z+dz))
                if other is not None and abs(other.floor-cell.floor)<=tolerance: continue
                edge=clip_segment(q[i],q[j],planes)
                if edge is None: continue
                if other is None: c.create_line(*edge,fill=ink if cell.room==p.room else rule,width=stroke(1.5))
                else: c.create_line(*edge,fill=rule,width=stroke(1),dash=dashes(2,3))
            if labels.get('vertical_links',False) and (cell.pit!=255 or cell.sky!=255):
                xx,yy=screen(x+TILE/2,z+TILE/2)
                r=1.6*element_zoom
                if all(inside(q) for q in [(xx-r,yy-r),(xx+r,yy-r),(xx-r,yy+r),(xx+r,yy+r)]): c.create_oval(xx-r,yy-r,xx+r,yy+r,fill=border,outline='',tags=('vertical_link',))
        # Optional hints only for known vertical links in Lara's current room, near and facing her camera.
        if getattr(self,'passage_marks',False):
            for x,z,cell,q in onscreen:
                if cell.room!=p.room or not any(v!=255 and v not in self.tracker.visited for v in (cell.pit,cell.sky)): continue
                if p.camera_yaw is None: continue
                dx,dz=x+TILE/2-p.x,z+TILE/2-p.z; d=math.hypot(dx,dz); hx,hy=heading(p.camera_yaw)
                if not 0<d<2*TILE or (dx*hx-dz*hy)/d<.7: continue
                xx,yy=screen(x+TILE/2,z+TILE/2)
                if inside((xx,yy)): c.create_text(xx,yy,text='?',fill=ink,font=font(max(1,round(max(10,min(16,small))*element_zoom))))
        expedition=getattr(self.tracker,'expedition',None)
        if expedition is not None and getattr(self,'route_mode','off')!='off':
            route=expedition.levels.get(self.tracker.level_key,{}).get('route',[])
            for a,b in route_edges(route,getattr(self,'route_mode','off'),None, floor_filter=(lambda y:self.survey_band(y)==chosen) if chosen is not None else (lambda y:abs(y-reference)<=tolerance) if mode!='all' else None):
                edge=clip_segment(screen(*a[:2]),screen(*b[:2]),planes)
                if edge: c.create_line(*edge,fill='#844b34',width=stroke(1.5),dash=dashes(2,4))
        if getattr(self,'marker_master',False):
            used=[]; rr=max(5,min(12,round(size*.016)))*element_zoom
            player_x,player_y=screen(p.x,p.z)
            for o in sorted(getattr(self.tracker,'markers',[]),key=lambda o: (o.kind!='key',o.index)):
                cat=o.category
                if not self.marker_options.get(cat,False): continue
                if chosen is not None and self.survey_band(o.y)!=chosen: continue
                if mode=='room' and o.room!=p.room: continue
                if mode=='nearby' and o.room!=p.room and abs(o.y-reference)>tolerance: continue
                x,y=screen(o.x,o.z)
                if not all(inside(q) for q in [(x-rr,y-rr),(x+rr,y-rr),(x-rr,y+rr),(x+rr,y+rr)]): continue
                if math.hypot(x-player_x,y-player_y)<rr+10*element_zoom or any(math.hypot(x-a,y-b)<rr*2 for a,b in used): continue
                used.append((x,y)); bg='#'+''.join(f'{v:02x}' for v in base)
                c.create_oval(x-rr,y-rr,x+rr,y+rr,fill=bg,outline=ink,width=stroke(1),tags=('discovered_marker',))
                d=rr*.60; col='#843b27' if cat=='closed' else ink
                if cat=='pickup':
                    c.create_line(x-d,y,x+d,y,fill=col,width=stroke(2)); c.create_line(x,y-d,x,y+d,fill=col,width=stroke(2))
                elif cat=='key':
                    c.create_oval(x-d,y-d,x,y,outline=col,width=stroke(2)); c.create_line(x,y,x+d,y+d,x+d,y,fill=col,width=stroke(2))
                elif cat=='switch':
                    c.create_line(x-d,y+d,x+d,y-d,fill=col,width=stroke(2)); c.create_oval(x+d-2*element_zoom,y-d-2*element_zoom,x+d+2*element_zoom,y-d+2*element_zoom,fill=col,outline='')
                else:
                    c.create_rectangle(x-d,y-d,x+d,y+d,outline=col,width=stroke(2))
                    if cat=='closed': c.create_line(x-d,y,x+d,y,fill=col,width=stroke(2))
                    else: c.create_line(x,y-d,x-d,y+d,fill=col,width=stroke(2))
        if hasattr(self,'notes') and (atlas or getattr(self,'show_field_notes',True)):
            for n in self.notes.get(self.tracker.level_key):
                if chosen is not None and self.survey_band(n['y'])!=chosen: continue
                if mode!='all' and abs(n['y']-reference)>tolerance: continue
                if mode=='room' and not any(cell.room==p.room and cell.x<=n['x']<cell.x+TILE and cell.z<=n['z']<cell.z+TILE and abs(cell.floor-n['y'])<=tolerance for cell in visible.values()): continue
                nx,ny=screen(n['x'],n['z']); nr=self.field_note_radius(size,atlas)
                if not all(inside(q) for q in [(nx-nr,ny-nr),(nx+nr,ny-nr),(nx-nr,ny+nr),(nx+nr,ny+nr)]): continue
                draw_note_symbol(c,nx,ny,nr,note_symbol(n),ink,'#'+''.join(f'{v:02x}' for v in base))
                if atlas:
                    note_zoom=self.field_note_zoom(atlas)
                    gap=2*note_zoom
                    nk=('note',max(1,round(max(11,round(small*.78))*note_zoom)))
                    if nk not in cache: cache[nk]=tkfont.Font(root=self.root,family='Segoe Print',size=-nk[1])
                    nf=cache[nk]; text=n['text'][:40]
                    tx,ty=nx+nr+gap,ny+nr*0.5
                    if lo<=ty-nf.metrics('linespace')/2 and ty+nf.metrics('linespace')/2<=hi:
                        while text and nf.measure(text+('…' if len(text)<len(n['text']) else ''))+2>size-pad-tx: text=text[:-1]
                        if text: c.create_text(tx,ty,text=text+('…' if len(text)<len(n['text']) else ''),anchor='w',font=nf,fill=ink,tags=('field_note_text',))
            if atlas and getattr(self,'editing',False) and self.cursor is not None:
                nx,ny=screen(*self.cursor)
                if inside((nx,ny)):
                    r=10*element_zoom; arm=15*element_zoom
                    if all(inside(q) for q in [(nx-r,ny-r),(nx+r,ny-r),(nx-r,ny+r),(nx+r,ny+r)]):
                        c.create_oval(nx-r,ny-r,nx+r,ny+r,outline='#843b27',width=stroke(2),tags=('map_cursor',))
                    for endpoints in (((nx-arm,ny),(nx+arm,ny)),((nx,ny-arm),(nx,ny+arm))):
                        edge=clip_segment(*endpoints,planes)
                        if edge: c.create_line(*edge,fill=ink,width=stroke(1),tags=('map_cursor',))
                
        cx,cy=screen(p.x,p.z)
        dx,dy=transform(*heading(p.yaw)); px,py=-dy,dx
        marker=min(19,max(10,round(size*.025)))*element_zoom
        halo=marker+4*element_zoom
        if (chosen is None or self.survey_band(floor_reference(self.tracker.cells,p))==chosen) and (not editing or all(inside(q) for q in [(cx-halo,cy-halo),(cx+halo,cy+halo)])):
            c.create_oval(cx-halo,cy-halo,cx+halo,cy+halo,outline=border,width=stroke(1),tags=('player_halo',))
            c.create_polygon(cx+dx*marker,cy+dy*marker,cx-dx*marker*.75+px*marker*.6,cy-dy*marker*.75+py*marker*.6,cx-dx*marker*.35,cy-dy*marker*.35,cx-dx*marker*.75-px*marker*.6,cy-dy*marker*.75-py*marker*.6,fill='#843b27',outline='#fff0c9',width=stroke(1.5),tags=('player_arrow',))
        if labels.get('compass',True):
            # A small inset rose rather than four labels competing with header/footer.
            r=min(max(22,size*.072),(hi-lo)/2-4)
            if r>=18:
                yy=lo+r+3
                xx=size-pad-r-3
                if circle:
                    rr=max(0,mid-r-15); yy=max(yy,mid-rr)
                    xx=mid+math.sqrt(max(0,rr*rr-(yy-mid)**2))
                bg='#'+''.join(f'{v:02x}' for v in base)
                c.create_oval(xx-r,yy-r,xx+r,yy+r,fill=bg,outline=rule,width=1)
                c.create_oval(xx-r+3,yy-r+3,xx+r-3,yy+r-3,outline=inner)
                for label,vx,vy in [('N',0,-1),('E',1,0),('S',0,1),('W',-1,0)]:
                    ax,ay=transform(vx,vy); bx,by=-ay,ax
                    c.create_polygon(xx+ax*r*.42,yy+ay*r*.42,xx+bx*r*.12,yy+by*r*.12,xx,yy,xx-bx*r*.12,yy-by*r*.12,fill=ink if label=='N' else rule,outline='')
                    c.create_text(xx+ax*r*.72,yy+ay*r*.72,text=label,font=font(max(8,min(round(r*.42),round(r*.34*text_scale))),label=='N'),fill=ink)
                c.create_oval(xx-2,yy-2,xx+2,yy+2,fill=border,outline='')
        # Engraved double rules with restrained geometric tomb motifs.
        fancy=getattr(self,'fancy_border',True)
        if circle:
            c.create_oval(3,3,size-4,size-4,outline=border,width=2)
            if fancy:
                c.create_oval(8,8,size-9,size-9,outline=inner)
                for i in range(24):
                    a=i*math.tau/24; vx,vy=math.cos(a),math.sin(a); tx,ty=-vy,vx
                    x,y=mid+vx*(mid-8),mid+vy*(mid-8)
                    d=3 if i%6==0 else 1.7
                    c.create_polygon(x+vx*d,y+vy*d,x+tx*d,y+ty*d,x-vx*d,y-vy*d,x-tx*d,y-ty*d,fill=rule,outline='')
        else:
            c.create_rectangle(3,3,size-4,size-4,outline=border,width=2)
            if atlas:
                c.create_rectangle(13,13,size-14,size-14,outline=rule,width=1,dash=(3,5))
                c.create_rectangle(17,17,size-18,size-18,outline=inner,width=1)
            if fancy:
                c.create_rectangle(8,8,size-9,size-9,outline=inner)
                for x,y,dx,dy in [(10,10,1,1),(size-11,10,-1,1),(10,size-11,1,-1),(size-11,size-11,-1,-1)]:
                    pts=[(0,21),(0,0),(21,0),(21,5),(5,5),(5,16),(10,16),(10,10),(16,10)]
                    c.create_line(*[v for a,b in pts for v in (x+dx*a,y+dy*b)],fill=rule,width=1.3)
                for x,y,dx,dy in [(mid,7,1,0),(mid,size-8,1,0),(7,mid,0,1),(size-8,mid,0,1)]:
                    c.create_polygon(x+dx*6,y+dy*6,x-dy*3,y+dx*3,x-dx*6,y-dy*6,x+dy*3,y-dx*3,fill=rule,outline='')
        if editing and getattr(self,'pad_text',None) is not None:
            self.draw_pad_text(size,base,ink,border,rule,font)
    def draw_pad_text(self,size,base,ink,border,rule,font):
        c=self.canvas; t=self.pad_text; mid=size/2
        scale=getattr(self,"text_scales",{}).get("keyboard",100)/100
        w=min(size*.94,min(size*.92,924)*scale); h=min(size*.94,min(size*.84,638)*scale); x=mid-w/2; y=mid-h/2
        bg='#'+''.join(f'{min(255,round(v*.9+25)):02x}' for v in base)
        c.create_rectangle(x-4,y-4,x+w+4,y+h+4,fill='#433b32',outline='')
        c.create_rectangle(x,y,x+w,y+h,fill=bg,outline=border,width=2)
        c.create_rectangle(x+5,y+5,x+w-5,y+h-5,outline=rule)
        title=font(max(10,round(h*.05)),True)
        px=max(8,round(h*.038))
        while px>8 and (font(px).measure("LB: Case  ·  RB: Space  ·  Y: Save  ·  B: Cancel")>w*.94 or font(px).measure("Space")>w*.90/8-5): px-=1
        normal=font(px)
        c.create_text(mid,y+h*.06,text='Field note',font=title,fill=ink)
        c.create_rectangle(x+w*.05,y+h*.12,x+w*.95,y+h*.27,outline=rule)
        c.create_text(x+w*.07,y+h*.14,text=t.text+'▏',anchor='nw',width=w*.86,font=normal,fill=ink)
        c.create_text(x+w*.93,y+h*.285,text=f'{len(t.text)}/100',anchor='ne',font=normal,fill=ink)
        gx=x+w*.035; gy=y+h*.33; cw=w*.93/8; ch=h*.49/6
        for r,row in enumerate(t.rows):
            for i,_ in enumerate(row):
                xx=gx+i*cw; yy=gy+r*ch; selected=(r,i)==(t.row,t.col)
                c.create_rectangle(xx+2,yy+2,xx+cw-2,yy+ch-2,fill=border if selected else bg,outline=rule)
                char=t.char(r,i); label='Space' if char==' ' else char
                c.create_text(xx+cw/2,yy+ch/2,text=label,font=normal,fill='#fff1d2' if selected else ink)
        c.create_text(mid,y+h*.86,text='D-pad: Select  ·  A: Type  ·  X: Backspace',font=normal,fill=ink)
        c.create_text(mid,y+h*.92,text='LB: Case  ·  RB: Space  ·  Y: Save  ·  B: Cancel',font=normal,fill=ink)
    def tick(self):
        # askstring runs a nested Tk event loop. Do not hide/reposition its
        # parent or release native mouse capture while the dialog owns input.
        if getattr(self,'note_dialog',False):
            try: self.root.after(40,self.tick)
            except self.tk.TclError: pass
            return
        try:
            self.tracker.radius=300000000 if self.atlas else TILE*max(24,math.ceil(self.size*math.sqrt(2)/(2*self.zoom))+4)
            p,status=self.tracker.poll(); h=self.is_game_foreground()
            if h: self.game_hwnd=h
            self.last_player=p
            front=fg(); pid=W.DWORD(); winpid(front,C.byref(pid))
            editor_active=self.editing and (front==self.hwnd or (front and ancestor(front,2)==self.hwnd) or (self.note_dialog and pid.value==os.getpid()))
            if self.editing and p is not None and self.tracker.level_key!=self.edit_level:
                self.end_edit(False); editor_active=False
            if self.editing:
                if editor_active!=getattr(self,'editor_focused',False):
                    self.editor_focused=editor_active; self.pad_neutral=False; self.last_atlas_draw=0
                    if editor_active: self.release_editor_cursor()
                    else: self.left_origin=None; self.finish_drag()
            old_atlas=self.atlas
            if self.field_window is None: self.shortcuts(bool(h),editor_active)
            front=fg()
            editor_active=self.editing and bool(front and (front==self.hwnd or ancestor(front,2)==self.hwnd))
            self.controller(bool(h) and not self.editing and p is not None,editor_active)
            if self.editing and (editor_active or self.is_game_foreground()): h=self.game_hwnd
            # If another app takes focus, hide temporarily without folding the survey.
            if old_atlas!=self.atlas:
                self.tracker.radius=300000000 if self.atlas else TILE*max(24,math.ceil(self.size*math.sqrt(2)/(2*self.zoom))+4)
                p,status=self.tracker.poll()
            name,_=level_info(self.tracker.identity)
            label=(f'TR{self.tracker.identity[0]+1} · {name}' if p is not None and name else status)+(' · Hidden' if not self.enabled else '')
            if self.editing: label+=' · Survey active' if editor_active else ' · Click survey to activate'
            if self.control_status.get()!=label: self.control_status.set(label)
            if self.animation_start is not None:
                progress=min(1.,(time.monotonic()-self.animation_start)/.35)
                eased=progress*progress*(3-2*progress)
                self.root.attributes('-alpha',.25+.73*eased)
                if progress>=1: self.animation_start=None
            photo=False
            if getattr(self,'hide_photo',True) and self.tracker.reader and not self.atlas:
                try: photo=self.tracker.reader.integer(self.tracker.reader.global_at('tomb123.exe',PHOTO_RVA,4))==1
                except ReadError: pass
            if h and not photo and (self.enabled or self.atlas) and p is not None and self.place(h):
                now=time.monotonic()
                if self.transition_pending or not self.atlas or now-self.last_atlas_draw>=.12:
                    self.draw(p,status); self.last_atlas_draw=now
                    if self.transition_pending:
                        self.root.update_idletasks(); self.transition_pending=False
                        if self.atlas and self.animate_map:
                            self.animation_start=time.monotonic(); self.root.attributes('-alpha',.25)
                        else: self.root.attributes('-alpha',.98 if self.atlas else OPACITY)
            else: self.hide()
        except ReadError as e:
            self.hide(); self.shortcuts(False); self.survey_shortcut.reset(); self.control_status.set('Waiting for valid game data'); now=time.monotonic()
            if now-self.last_error>2: logging.warning('%s',e); self.last_error=now
            # Module switching or process restart may invalidate cached bases.
            if self.tracker.reader: self.tracker.reader.modules={}
        except self.tk.TclError:
            return
        except Exception:
            self.hide(); logging.exception('Unexpected overlay failure'); self.stop(); return
        try: self.root.after(40,self.tick)
        except self.tk.TclError: pass
    def run(self): self.tick(); self.root.mainloop()

def main():
    if os.name!='nt' or C.sizeof(C.c_void_p)!=8:
        print('This overlay requires 64-bit Windows Python.'); return 1
    logging.basicConfig(filename=ROOT/'minimap.log',filemode='a',level=logging.ERROR,format='%(asctime)s %(levelname)s %(message)s')
    global SIZE, OPACITY, START_ZOOM, HOTKEYS, START_MODE, START_SHAPE, START_THEME, START_LABELS, START_ROTATION, START_BORDER
    try:
        cfg=json.loads((ROOT/'settings.json').read_text(encoding='utf-8'))
        SIZE=max(MIN_SIZE,min(MAX_SIZE,int(cfg.get('size',SIZE))))
        OPACITY=max(.25,min(1.,float(cfg.get('opacity',OPACITY))))
        START_ZOOM=max(6.,min(40.,float(cfg.get('pixels_per_tile',START_ZOOM))))
        mode=cfg.get('height_mode',START_MODE); START_MODE=mode if mode in MODES else 'nearby'
        START_SHAPE=cfg.get('shape','square'); START_SHAPE=START_SHAPE if START_SHAPE in ('square','circle') else 'square'
        START_THEME=cfg.get('theme','auto'); START_THEME=START_THEME if START_THEME in ('auto',*THEMES) else 'auto'
        raw_labels=cfg.get('labels',{}); START_LABELS={k:raw_labels.get(k,v) if isinstance(raw_labels,dict) and type(raw_labels.get(k)) is bool else v for k,v in START_LABELS.items()}
        START_ROTATION=cfg.get('rotation','fixed'); START_ROTATION=START_ROTATION if START_ROTATION in ('fixed','player') else 'fixed'
        START_BORDER=cfg.get('ornate_border',True) is not False
        HOTKEYS=parse_hotkeys(cfg.get('hotkeys',{}))
    except (OSError,ValueError,TypeError,AttributeError):
        logging.warning('Invalid or missing settings.json; using defaults where possible')
    print('TRR MiniMap: waiting for Tomb Raider',flush=True)
    try:
        try: C.WinDLL('shcore').SetProcessDpiAwareness(2)
        except (OSError,AttributeError): u.SetProcessDPIAware()
        import tkinter as tk
        Overlay(tk).run()
    except Exception:
        logging.exception('Startup error'); raise
    return 0

if __name__=='__main__': sys.exit(main())
