"""Run on a desktop or with xvfb-run; exercises the real Tk canvas."""
import itertools, tkinter as tk, argparse
from types import SimpleNamespace
import minimap as m

if __name__ == '__main__':
    parser=argparse.ArgumentParser(); parser.add_argument("--quick",action="store_true"); args=parser.parse_args()
    scales=(1,) if args.quick else (1,2,3)
    sizes=(300,500,1000) if args.quick else (300,360,500,700,1000)
    root=tk.Tk(); root.withdraw(); o=m.Overlay.__new__(m.Overlay); o.tk=tk; o.root=root; o.paper=None; o.paper_size=None; o.zoom=20; o.mode='nearby'; o.canvas=tk.Canvas(root); o.tracker=SimpleNamespace(cells=[m.Cell(x*1024,z*1024,(-768 if z>0 else 768 if z<0 else 0),-2048,255,255,1) for x in range(-4,5) for z in range(-3,4)],visited={1,2,3},room_total=89,identity=(0,1,123,89))
    tests=0
    for shape in ('square','circle'):
        o.shape=shape
        for scale in scales:
            root.tk.call('tk','scaling',scale)
            for size in sizes:
                o.size=size
                for flags in itertools.product((False,True),repeat=5):
                    o.labels=dict(zip(m.START_LABELS,flags))
                    o.rotation='player' if tests%2 else 'fixed'
                    o.draw(m.Player(100,0,100,8192 if tests%2 else 0,1),'TR1  |  LEVEL 06  |  ROOM 1234'); root.update_idletasks()
                    boxes=[(o.canvas.itemcget(i,'text'),o.canvas.bbox(i)) for i in o.canvas.find_all() if o.canvas.type(i)=='text']
                    assert len(boxes)==2*flags[0]+3*flags[1]+flags[2]+4*flags[4],(flags,boxes)
                    for i,(name,a) in enumerate(boxes):
                        assert 0<=a[0]<a[2]<=size and 0<=a[1]<a[3]<=size,(size,scale,name,a)
                        if shape=='circle':
                            assert all((x-size/2)**2+(y-size/2)**2 <= (size/2-2)**2 for x in (a[0],a[2]) for y in (a[1],a[3])),(size,name,a)
                        for name2,b in boxes[i+1:]:
                            assert a[2]<=b[0] or b[2]<=a[0] or a[3]<=b[1] or b[3]<=a[1],(size,scale,flags,name,a,name2,b)
                    tests+=1
    print(f'{tests} real Tk canvas layouts passed at {len(scales)} scaling factor(s)')
    root.destroy()
