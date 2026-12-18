"""Run from project root in a disposable Blender --factory-startup session."""
import sys, time, bpy, addon_utils
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/'blender_addon'))
w=addon_utils.enable('wacom_blender_context',default_set=True)
assert w and Path(w.__file__).resolve().parent==Path.cwd()/'blender_addon'
prefs=bpy.context.preferences.addons[w.__name__].preferences
pad=w.pad_id()
raw_initial=w.actions(pad)
initial={p:w.read_action(pad,*p) for p in [('Button',str(n)) for n in (1,*w.BUTTONS)]+list(w.WHEEL+w.EXTRA_WHEEL)}
led,=Path('/sys/bus/hid/devices').glob('*056A:00B9*/wacom_led/status_led0_select')
old_led=led.read_text()
phases=iter([None] if '--focus' in sys.argv else ['OBJECT','EDIT','SCULPT','TEXTURE_PAINT','OBJECT',None])
deadline=time.monotonic()+80
stage='OBJECT'
def check():
    global stage
    try:
        if time.monotonic()>deadline: raise RuntimeError('timeout '+w._status)
        if not w.focused() and stage:
            print('waiting for focus',flush=True)
            return 1
        if stage is None:
            if w._snapshot or w._future:
                print('restoring',w.focused(),w._status,flush=True)
                return .3
            assert not w.focused() and led.read_text()==old_led
            assert all(w.read_action(pad,*p)==a for p,a in initial.items())
            assert raw_initial==w.actions(pad)
            print('PASS restored',flush=True)
            finish()
            return
        assert bpy.context.mode=={"EDIT":"EDIT_MESH","TEXTURE_PAINT":"PAINT_TEXTURE"}.get(stage,stage)
        expected=w.target(prefs,bpy.context.mode,w._ring)
        if w._last!=expected or w._future:
            print('waiting',bpy.context.mode,w._status,flush=True)
            return .6
        assert int(led.read_text())==w._ring
        assert w.read_action(pad,'Button','1')=='button +0 -0'
        assert w.read_action(pad,'Button','8')=={'SCULPT':'key +Shift_L','PAINT_TEXTURE':'key +Shift_L +x -x -Shift_L'}.get(bpy.context.mode,'key +Tab -Tab')
        print('READY',bpy.context.mode,w._ring,w.read_action(pad,'Button','1'),w.read_action(pad,'Button','8'),w.read_action(pad,'AbsWheelDown'),w._snapshot[4].read_text().strip(),flush=True)
        if '--physical' in sys.argv and w._ring==0 and stage=='OBJECT' and not getattr(check,'pressed',False):
            return 1
        check.pressed=True
        stage=next(phases)
        if stage is None:
            import subprocess
            subprocess.Popen(['/usr/bin/python3','tests/focus_window.py'])
        else:
            bpy.ops.object.mode_set(mode=stage)
            w._snapshot[4].write_text(str((w._ring+1)%4))
        return .6
    except Exception:
        import traceback
        traceback.print_exc()
        finish()
def finish():
    addon_utils.disable(w.__name__,default_set=True)
    bpy.ops.wm.quit_blender()
bpy.app.timers.register(check,first_interval=2)
