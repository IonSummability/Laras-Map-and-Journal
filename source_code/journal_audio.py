"""Local-only original game cue and procedural physical sounds."""
import io, wave, struct, hashlib, random, math, time, threading, logging
from pathlib import Path
VOICE_HASH='8655f1605e5c9e12e66d81cafdf451071081273b62d656aeebdbe24664bd108c'
DEFAULT={'physical':True,'voice':True,'physical_volume':12,'voice_volume':18,'game_path':'','voice_note_chance':20,'voice_open_chance':5,'voice_cooldown':300}
def samples(path):
    b=Path(path).read_bytes(); i=b.find(b'RIFF')
    while i>=0 and i+12<=len(b) and b[i:i+4]==b'RIFF' and b[i+8:i+12]==b'WAVE':
        n=8+struct.unpack_from('<I',b,i+4)[0]
        if n<44 or i+n>len(b): break
        yield b[i:i+n]; i+=n+(n%2)
def voice_sample(root):
    for rel in ('2/data/MAIN.SFX','2/SFX/MAIN.SFX','TR2_MAIN.SFX','TR2_MAIN.SFX.SFX'):
        p=Path(root)/rel
        if p.is_file():
            for s in samples(p):
                if hashlib.sha256(s).hexdigest()==VOICE_HASH: return s
    return None
def pack(values,rate=22050):
    out=io.BytesIO()
    with wave.open(out,'wb') as w:
        w.setparams((1,2,rate,0,'NONE','not compressed')); w.writeframes(struct.pack('<%dh'%len(values),*values))
    return out.getvalue()
def physical(event,volume,rng=random):
    n=int(22050*{'open':.48,'close':.36,'write':.32,'erase':.28}[event]); old=0; vals=[]
    for i in range(n):
        t=i/n; white=rng.uniform(-1,1); old=.82*old+.18*white
        env=math.sin(math.pi*t)**1.5*(.55+.45*math.sin(math.pi*t*(3 if event in ('open','close') else 7))**2)
        signal=old*.8+(white-old)*(.17 if event in ('open','close') else .32)
        vals.append(int(32767*volume/100*env*signal*.7))
    return pack(vals)
def attenuate(raw,volume):
    out=io.BytesIO()
    with wave.open(io.BytesIO(raw)) as r:
        if r.getsampwidth()!=2: raise ValueError('unsupported sample width')
        data=r.readframes(r.getnframes()); vals=struct.unpack('<%dh'%(len(data)//2),data)
        with wave.open(out,'wb') as w:
            w.setparams(r.getparams()); w.writeframes(struct.pack('<%dh'%len(vals),*(int(x*volume/100) for x in vals)))
    return out.getvalue()
def bounded(value, default, maximum):
    try: return max(0,min(maximum,round(float(value))))
    except (ValueError,TypeError,OverflowError): return default

def voice_chance(event,cfg=None):
    cfg=cfg or DEFAULT
    k={'open':'voice_open_chance','write':'voice_note_chance'}.get(event)
    return bounded(cfg.get(k,DEFAULT.get(k,0)),DEFAULT.get(k,0),100)/100 if k else 0

class Audio:
    def __init__(self,cfg=None):
        cfg=cfg or {}; self.cfg=DEFAULT.copy(); self.cfg.update({k:v for k,v in cfg.items() if k in DEFAULT})
        if 'voice_frequency' in cfg:
            scale=bounded(cfg['voice_frequency'],100,400)/100
            for k,base in [('voice_note_chance',5),('voice_open_chance',2)]:
                if k not in cfg: self.cfg[k]=round(base*scale)
        for k,maximum in [('voice_note_chance',100),('voice_open_chance',100),('voice_cooldown',300),('physical_volume',100),('voice_volume',100)]:
            self.cfg[k]=bounded(self.cfg[k],DEFAULT[k],maximum)
        self.last_voice=-1e9; self.lock=threading.Lock(); self.cache={}
    def event(self,event,root=None):
        cfg=self.cfg.copy(); now=time.monotonic()
        chance=voice_chance(event,cfg)
        voice=bool(cfg['voice_volume'] and (cfg['voice'] and chance and now-self.last_voice>=cfg['voice_cooldown'] and random.random()<chance))
        sound=cfg['physical'] and cfg['physical_volume']
        if not (voice or sound): return
        if not self.lock.acquire(False): return
        def run():
            try:
                import winsound
                if sound:
                    winsound.PlaySound(physical(event,int(cfg['physical_volume'])),winsound.SND_MEMORY|winsound.SND_NODEFAULT)
                if voice:
                    path=cfg['game_path'] or root
                    if path:
                        if path not in self.cache:
                            raw=voice_sample(path)
                            if raw: self.cache[path]=raw
                        raw=self.cache.get(path)
                        if raw:
                            winsound.PlaySound(attenuate(raw,int(cfg['voice_volume'])),winsound.SND_MEMORY|winsound.SND_NODEFAULT)
                            self.last_voice=time.monotonic()
                        else: logging.warning('Original Lara cue not found in %s',path)
                    else: logging.warning('No game archive location for Lara voice')
            except Exception: logging.exception('Journal audio unavailable')
            finally: self.lock.release()
        threading.Thread(target=run,daemon=True).start()
