bl_info = {'name':'Wacom Intuos4 Context Keys','author':'OpenAI','version':(0,3,1),'blender':(3,6,0),'location':'Preferences > Add-ons','category':'Interface'}
import bpy
import atexit, fcntl, os, re, json, subprocess, shlex
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

# Each pair is an OLED label and an xsetwacom action (Blender default keymap).
COMMON = [('UNDO','key +ctrl z -ctrl'),('REDO','key +ctrl +shift z -shift -ctrl')]
PROFILES = {
 'OBJECT': COMMON+[('EDIT','key Tab'),('DUPLICATE','key +shift d -shift'),('MOVE','key g'),('ROTATE','key r'),('SCALE','key s'),('DELETE','key x')],
 'EDIT_MESH': COMMON+[('OBJECT','key Tab'),('EXTRUDE','key e'),('MOVE','key g'),('ROTATE','key r'),('SCALE','key s'),('LOOP CUT','key +ctrl r -ctrl')],
 'SCULPT': COMMON+[('SMOOTH','key +shift'),('INVERT','key +ctrl'),('SIZE','key f'),('STRENGTH','key +shift f -shift'),('FRAME','key KP_Decimal'),('VIEW','key KP_5')],
 'PAINT_TEXTURE': COMMON+[('SAMPLE','key +shift x -shift'),('SIZE','key f'),('STRENGTH','key +shift f -shift'),('BRUSH -','key bracketleft'),('BRUSH +','key bracketright'),('FRAME','key KP_Decimal')],
}
FALLBACK = COMMON+[('FRAME','key KP_Decimal'),('VIEW','key KP_5'),('FRONT','key KP_1'),('SIDE','key KP_3'),('TOP','key KP_7'),('SEARCH','key F3')]
DEFAULT = [('CTRL','key +ctrl'),('SHIFT','key +shift'),('ALT','key +alt'),('UNDO','key +ctrl z -ctrl'),('TAB','key Tab'),('EXTRUDE','key e'),('GRAB','key g'),('ROTATE','key r')]
OLED = Path.home()/'tools/intuos4-oled/intuos4oled.py'
MANAGER = Path.home()/'.config/wacom-manager/profiles.json'
_executor = None
_future = None
_applied = None
_status = 'Waiting for Blender focus'
_snapshot = None
_ring = 0

RINGS = {"Zoom":("button 4","button 5"),"Brush Size":("key bracketright","key bracketleft"),"Timeline":("key Right","key Left"),"Orbit":("key KP_6","key KP_4"),"Vertical Orbit":("key KP_8","key KP_2")}
CAL = Path.home()/".config/wacom-manager/blender-calibration.json"

def run(*args):
    return subprocess.check_output(args, text=True, stderr=subprocess.STDOUT, timeout=8).strip()

def pad_id():
    m = re.search(r'Intuos4.*?id:\s*(\d+)\s+type:\s*PAD',run('xsetwacom','--list','devices'))
    if not m: raise RuntimeError('Intuos4 pad not found')
    return m.group(1)

def focused():
    try:
        wid = re.search(r'0x[0-9a-fA-F]+',run('xprop','-root','_NET_ACTIVE_WINDOW')).group()
        if wid == '0x0': return False
        p = run('xprop','-id',wid,'_NET_WM_PID','WM_CLASS')
        m = re.search(r'_NET_WM_PID\(CARDINAL\)\s*=\s*(\d+)',p)
        return int(m.group(1)) == os.getpid() if m else '"blender"' in p.lower()
    except Exception: return False

def read_action(pad, *args):
    # Shell output preserves actions including modifier press/release sequences.
    s = run('xsetwacom','-s','get',pad,*args)
    for line in s.splitlines():
        parts = shlex.split(line)
        if len(parts)>=5 and parts[0]=='xsetwacom' and parts[1]=='set':
            return parts[-1].strip()
    raise RuntimeError('Cannot snapshot action: '+s)

def write_oled(i,label,brightness):
    run('/usr/bin/python3',str(OLED),'set','-b',str(i),'-t',label,'--font','DejaVu Sans','--lum',str(brightness))

def restore_profile(name):
    if MANAGER.exists():
        data=json.loads(MANAGER.read_text())
        if name in data: return data[name]
        raise ValueError('Unknown restore profile: '+name)
    return {'keys':[[str(n),l,a] for n,(l,a) in zip([2,3,8,9,10,11,12,13],DEFAULT)],'brightness':15,'up':'button 4','down':'button 5'}

BUTTONS = (2,3,8,9,10,11,12,13)
WHEEL = (('AbsWheelUp',), ('AbsWheelDown',))
EXTRA_WHEEL = (('RelWheelUp',), ('RelWheelDown',), ('AbsWheel2Up',), ('AbsWheel2Down',))
_last = None

def mapping(prefs):
    if prefs.use_file and CAL.exists():
        data = json.loads(CAL.read_text())
        nums, center = tuple(data['buttons']), data['center']
    else:
        nums = tuple(map(int,prefs.buttons.split(',')))
        center = prefs.center
    values = nums + (center,)
    if len(values)!=9 or any(type(n)!=int for n in values) or set(values)!=set(BUTTONS+(1,)):
        raise ValueError('Expected X11 buttons 1,2,3,8,9,10,11,12,13 exactly once')
    return nums, center

def target(prefs, mode, slot):
    nums, center = mapping(prefs)
    mode = mode if mode in PROFILES else 'OTHER'
    profile = tuple((getattr(prefs,f'label_{mode}_{i}').strip(),
                     getattr(prefs,f'action_{mode}_{i}').strip()) for i in range(8))
    trigger = 'button 0' if prefs.cycle else prefs.center_action.strip()
    if any(not label for label,_ in profile):
        raise ValueError('Empty OLED label')
    for action in (trigger, *(a for _,a in profile)):
        if not re.fullmatch(r'(?:key|button)(?: [+-]?[A-Za-z0-9_]+)+', action):
            raise ValueError('Invalid xsetwacom action: '+action)
    group = mode if mode!='OTHER' else 'OBJECT'
    pair = RINGS[getattr(prefs,f'ring_{group}_{slot}')]
    # AbsWheelDown is clockwise on the measured PTK-640.
    return (nums,center,profile,prefs.brightness,prefs.restore_name,trigger,
            pair if prefs.reverse else pair[::-1],slot)

# Xorg Xwacom.h action format. Keycodes refer to physical X11 keys.
AC_KEY, AC_BUTTON, PRESS = 0x10000, 0x80000, 0x100000
ALIASES = {'ctrl':'Control_L','shift':'Shift_L','alt':'Alt_L','super':'Super_L'}

def keycodes(table):
    codes = {}
    for line in table.splitlines():
        fields = line.split()
        if not fields or not fields[0].isdigit(): continue
        for symbol in re.findall(r'\((\w+)\)',line):
            codes.setdefault(symbol,int(fields[0]))
    return codes

def encode(action,codes):
    kind,*tokens = action.split()
    values = []
    for token in tokens:
        name = token.lstrip('+-')
        if kind=='key':
            symbol = ALIASES.get(name.lower(),name)
            if symbol not in codes:
                raise ValueError('No X11 keycode for '+symbol)
            value = AC_KEY | codes[symbol]
        elif kind=='button' and name.isdecimal() and int(name)<=255:
            value = AC_BUTTON | int(name)
        else:
            raise ValueError('Invalid Pad action '+action)
        if not token.startswith('-'): values.append(value | PRESS)
        if not token.startswith('+'): values.append(value)
    return tuple(map(str,values))

def actions(pad):
    props = run('xinput','list-props',pad)
    rows = dict(re.findall(r'^\s*(Wacom [^\n]+?) \(\d+\):\s*([^\n]+)',props,re.M))
    buttons = re.findall(r'"([^"]+)"',rows['Wacom Button Actions'])
    wheels = re.findall(r'"([^"]+)"',rows['Wacom Wheel Buttons'])
    names = {('Button',str(n)):buttons[n-1] for n in (1,*BUTTONS)}
    wheel_order = EXTRA_WHEEL[:2]+WHEEL+EXTRA_WHEEL[2:]
    if len(wheels)!=len(wheel_order): raise RuntimeError('Unexpected wheel table')
    names.update(zip(wheel_order,wheels))
    if len(set(names.values()))!=15: raise RuntimeError('Unexpected Pad action table')
    saved = {}
    for param,name in names.items():
        if not re.fullmatch(r'Wacom (button|wheel) action \d+',name):
            raise RuntimeError('Unexpected property '+name)
        saved[param] = (name,tuple(str(int(v)) for v in rows[name].split(',')))
    return saved

def write_action(pad,name,values):
    run('xinput','set-prop','--type=int','--format=32',pad,name,*values)

def capture(pad,name):
    lock = (Path.home()/'.cache/intuos4-pad.lock').open('a')
    try:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        root, = Path('/sys/bus/hid/devices').glob('*056A:00B9*/wacom_led')
        saved = actions(pad)
        codes = keycodes(run('xmodmap','-pk'))
        profile = restore_profile(name)
        labels = [label for _,label,_ in profile['keys']]
        if len(labels)!=8: raise ValueError('Expected eight restore labels')
        led = root/'status_led0_select'
        return lock,saved,labels,int((root/'buttons_luminance').read_text()),led,led.read_text().strip(),codes
    except Exception:
        lock.close()
        raise

def restore():
    global _snapshot,_last
    if _snapshot is None: return
    lock,saved,labels,lum,led,value,_ = _snapshot
    _last = None
    errors = []
    def attempt(fn,*args):
        try: fn(*args)
        except Exception as exc: errors.append(str(exc))
    try:
        pad = pad_id()
        for name,values in saved.values(): attempt(write_action,pad,name,values)
    except Exception as exc: errors.append(str(exc))
    attempt(led.write_text,value)
    for i,label in enumerate(labels): attempt(write_oled,i,label,lum)
    if errors: raise RuntimeError('Restore failed: '+' / '.join(errors))
    _snapshot = None
    lock.close()

def apply(state):
    global _snapshot,_last
    if state is None: return restore()
    nums,center,profile,lum,name,trigger,pair,slot = state
    try:
        pad = pad_id()
        if not OLED.is_file(): raise RuntimeError('Missing '+str(OLED))
        if _snapshot is None:
            _snapshot = capture(pad,name)
        def assign(param,action):
            write_action(pad,_snapshot[1][param][0],encode(action,_snapshot[6]))
        if _last is None:
            for param in EXTRA_WHEEL: assign(param,'button 0')
        if _last is None or state[:6]!=_last[:6]:
            assign(('Button',str(center)),trigger)
            for i,(label,action) in enumerate(profile):
                assign(('Button',str(nums[i])),action)
                if _last is None or lum!=_last[3] or label!=_last[2][i][0]:
                    write_oled(i,label,lum)
        for p,a in zip(WHEEL,pair): assign(p,a)
        if _last is None or trigger!='button 0':
            _snapshot[4].write_text(str(slot))
        _last = state
    except Exception:
        restore()
        raise

PROFILES['OTHER'] = FALLBACK
MODES = [('OBJECT','Object',''),('EDIT_MESH','Edit Mesh',''),('SCULPT','Sculpt',''),
         ('PAINT_TEXTURE','Texture Paint',''),('OTHER','Other','')]

class WACOM_Preferences(bpy.types.AddonPreferences):
    bl_idname=__name__
    enabled: bpy.props.BoolProperty(name='Enable context switching',default=True)
    buttons: bpy.props.StringProperty(name='X11 buttons, top to bottom',default=','.join(map(str,BUTTONS)))
    center: bpy.props.IntProperty(name='Center X11 number',default=1,min=1)
    use_file: bpy.props.BoolProperty(name='Use calibration JSON if present',default=True)
    cycle: bpy.props.BoolProperty(name='Center cycles ring modes',default=True)
    center_action: bpy.props.StringProperty(name='Center action',default='key Escape')
    reverse: bpy.props.BoolProperty(name='Reverse ring direction')
    brightness: bpy.props.IntProperty(name='OLED brightness',default=15,min=0,max=15)
    restore_name: bpy.props.StringProperty(name='Restore OLED profile',default='Blender')
    edit_mode: bpy.props.EnumProperty(name='Edit profile',items=MODES)

    def draw(self,context):
        l=self.layout
        l.label(text=_status[:180])
        for k in ('enabled','brightness','restore_name','use_file'): l.prop(self,k)
        if self.use_file and CAL.exists(): l.label(text=str(CAL))
        else:
            l.prop(self,'buttons')
            l.prop(self,'center')
        l.prop(self,'cycle')
        if not self.cycle: l.prop(self,'center_action')
        l.prop(self,'reverse')
        l.prop(self,'edit_mode')
        mode=self.edit_mode
        l.label(text='OLED label / xsetwacom action (top to bottom)')
        for i in range(8):
            row=l.row()
            row.prop(self,f'label_{mode}_{i}',text=str(i+1))
            row.prop(self,f'action_{mode}_{i}',text='')
        if mode=='OTHER': l.label(text='Uses Object ring settings')
        else:
            for i in range(4): l.prop(self,f'ring_{mode}_{i}',text=f'LED {i+1}')

for mode,items in PROFILES.items():
    props=WACOM_Preferences.__annotations__
    for i,(label,action) in enumerate(items):
        props[f'label_{mode}_{i}']=bpy.props.StringProperty(default=label)
        props[f'action_{mode}_{i}']=bpy.props.StringProperty(default=action)
    if mode!='OTHER':
        defaults = ('Zoom','Brush Size','Orbit','Timeline') if mode in ('SCULPT','PAINT_TEXTURE') else ('Zoom','Orbit','Vertical Orbit','Timeline')
        for i,choice in enumerate(defaults):
            props[f'ring_{mode}_{i}']=bpy.props.EnumProperty(items=[(k,k,'') for k in RINGS],default=choice)

def tick():
    global _future,_applied,_status,_ring
    try:
        if _future is not None:
            if not _future.done(): return .15
            done,_future=_future,None
            done.result()
            _status='Active • LED '+str(_applied[-1]+1) if _applied else 'Inactive'
        prefs=bpy.context.preferences.addons[__name__].preferences
        state=None
        if prefs.enabled and focused():
            if _snapshot:
                led=_snapshot[4]
                if prefs.cycle:
                    _ring=int(led.read_text())
                    if _ring not in range(4): raise ValueError('Invalid LED slot')
                elif int(led.read_text())!=_ring:
                    led.write_text(str(_ring))
            state=target(prefs,bpy.context.mode,_ring)
        if state!=_applied or (state is None and _snapshot is not None):
            _future=_executor.submit(apply,state)
            _applied=state
    except Exception as e:
        _status=str(e)
        print('Wacom:',e)
        _applied=None
        if _snapshot is not None: _future=_executor.submit(restore)
        return 3
    return .15

def register():
    global _executor,_applied,_future,_ring
    bpy.utils.register_class(WACOM_Preferences)
    atexit.register(restore)
    _executor=ThreadPoolExecutor(max_workers=1)
    _applied=_future=None
    _ring=0
    bpy.app.timers.register(tick,first_interval=1,persistent=True)

def unregister():
    global _executor,_future,_applied
    if bpy.app.timers.is_registered(tick): bpy.app.timers.unregister(tick)
    if _executor:
        try: _executor.submit(restore).result()
        except Exception as e: print('Wacom restore:',e)
        _executor.shutdown(wait=True)
        _executor=None
    _future=_applied=None
    if _snapshot is None: atexit.unregister(restore)
    bpy.utils.unregister_class(WACOM_Preferences)
