"""Bounded X11 calibration. Only change the pad, never pen geometry."""
import json
import shlex
import subprocess
from pathlib import Path
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk, GLib

import fcntl
lock = (Path.home()/".cache/intuos4-pad.lock").open("a")
fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
pad = 'Wacom Intuos4 6x9 Pad pad'
numbers = [1,2,3,8,9,10,11,12,13]
params = [('Button',str(n)) for n in numbers]+[('AbsWheelUp',),('AbsWheelDown',)]
root, = Path('/sys/bus/hid/devices').glob('*056A:00B9*/wacom_led')
led = root/'status_led0_select'
lum = root/'buttons_luminance'
helper = Path.home()/'tools/intuos4-oled/intuos4oled.py'
profile = json.loads((Path.home()/'.config/wacom-manager/profiles.json').read_text())['Blender']

def run(*a):
    return subprocess.check_output(a, text=True, timeout=5).strip()

def read(p):
    return shlex.split(run('xsetwacom','-s','get',pad,*p))[-1].strip()

def oled(i, label, brightness):
    run('/usr/bin/python3',helper,'set','-b',str(i),'-t',label,'--font','DejaVu Sans','--lum',brightness)

saved = {p:read(p) for p in params}
old_led, old_lum = led.read_text().strip(), lum.read_text().strip()
keys = ['Pause']+list('abcdefgh')+['Up','Down']
seen = []
wheel = []
win = Gtk.Window(title='Intuos4 • Калибровка')
win.set_position(Gtk.WindowPosition.CENTER)
label = Gtk.Label()
label.set_margin_top(40)
label.set_margin_bottom(40)
win.set_default_size(600,180)
win.add(label)
win.connect('destroy', lambda *_: Gtk.main_quit())

def prompt():
    n = len(seen)
    label.set_text(('Нажмите боковую кнопку № %d сверху' % (n+1) if n<8 else
                    'Нажмите круглую кнопку в центре' if n==8 else
                    'Поверните кольцо по часовой стрелке')+'\n\nEsc — выход')

def event(_, e):
    key = Gdk.keyval_name(e.keyval)
    if key=='Escape':
        Gtk.main_quit()
    if key not in keys:
        return
    idx = keys.index(key)
    if idx<9 and len(seen)<9 and numbers[idx] not in seen:
        seen.append(numbers[idx])
        print('buttons',seen,flush=True)
        prompt()
    elif idx>=9 and len(seen)==9 and not wheel:
        wheel.append(key)
        print('clockwise',key,flush=True)
        label.set_text('Готово. Запомните номера OLED сверху вниз.')
        GLib.timeout_add_seconds(4,Gtk.main_quit)

win.connect('key-release-event', event)
try:
    for p,key in zip(params,keys):
        run('xsetwacom','set',pad,*p,'key '+key)
        print(p,read(p),flush=True)
    for i in range(8):
        oled(i,'OLED '+str(i),'15')
    for i in range(4):
        led.write_text(str(i))
        assert led.read_text().strip()==str(i)
    prompt()
    win.show_all()
    win.present()
    GLib.timeout_add_seconds(120,Gtk.main_quit)
    Gtk.main()
finally:
    errors = []
    for p,a in saved.items():
        try:
            run('xsetwacom','set',pad,*p,a)
            if read(p)!=a: errors.append((p,read(p),a))
        except Exception as exc: errors.append(str(exc))
    led.write_text(old_led)
    for i,(_,name,_) in enumerate(profile['keys']):
        try: oled(i,name,old_lum)
        except Exception as exc: errors.append(str(exc))
    lum.write_text(old_lum)
    print('restore errors',errors,flush=True)
