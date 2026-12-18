"""Interactive factory Blender test. Accept only predefined test stages."""
import time,sys,bpy,addon_utils,traceback
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/'blender_addon'))
w=addon_utils.enable('wacom_blender_context',default_set=True)
assert Path(w.__file__).resolve().parent==Path.cwd()/'blender_addon'
pad=w.pad_id()
raw_initial=w.actions(pad)
initial={p:w.read_action(pad,*p) for p in [('Button',str(n)) for n in (1,*w.BUTTONS)]+list(w.WHEEL+w.EXTRA_WHEEL)}
led,=Path('/sys/bus/hid/devices').glob('*056A:00B9*/wacom_led/status_led0_select')
old=led.read_text()
ctl=Path('tests/.stage')
print('BASELINE',initial,old,flush=True)
deadline=time.monotonic()+900
last=None
def finish():
    addon_utils.disable(w.__name__,default_set=True)
    print('RAW RESTORED',raw_initial==w.actions(pad),flush=True)
    print('RESTORED',old==led.read_text(),all(w.read_action(pad,*p)==a for p,a in initial.items()),flush=True)
    bpy.ops.wm.quit_blender()
def tick():
    global last
    try:
        c=bpy.context
        stage=''
        if ctl.exists() and not c.window.modal_operators:
            stage=ctl.read_text().strip()
            ctl.unlink()
        if stage=='stop' or time.monotonic()>deadline:
            finish()
            return
        if stage in ('SCULPT','TEXTURE_PAINT','OBJECT'):
            bpy.ops.object.mode_set(mode='OBJECT')
            obj=bpy.data.objects['Cube']
            c.view_layer.objects.active=obj
            obj.select_set(True)
            if stage=='SCULPT':
                mod=obj.modifiers.new('Detail','SUBSURF')
                mod.levels=5
                bpy.ops.object.modifier_apply(modifier=mod.name)
            if stage=='TEXTURE_PAINT':
                mat=obj.active_material
                if not mat.use_nodes: mat.use_nodes=True
                nodes=mat.node_tree.nodes
                tex=nodes.new('ShaderNodeTexImage')
                tex.image=bpy.data.images.new('Test',512,512)
                nodes.active=tex
                mat.node_tree.links.new(tex.outputs[0],nodes.get('Principled BSDF').inputs[0])
            bpy.ops.object.mode_set(mode=stage)
        obj=c.active_object
        area=next(a for a in c.screen.areas if a.type=='VIEW_3D')
        view=area.spaces.active.region_3d
        data=[c.mode,w._status,w._ring,len(c.scene.objects),view.view_perspective,round(view.view_distance,2),c.scene.frame_current]
        if obj:
            data.extend([obj.name,tuple(round(x,2) for v in (obj.location,obj.rotation_euler,obj.scale) for x in v)])
        if c.mode=='EDIT_MESH':
            import bmesh
            data.append(len(bmesh.from_edit_mesh(obj.data).verts))
        if c.mode in ('SCULPT','PAINT_TEXTURE'):
            paint=c.tool_settings.sculpt if c.mode=='SCULPT' else c.tool_settings.image_paint
            for b in (paint.brush,getattr(paint,'unified_paint_settings',None),getattr(c.tool_settings,'unified_paint_settings',None)):
                if b: data.append((getattr(b,'name','unified'),getattr(b,'size',None),round(getattr(b,'strength',0),3)))
        data.append([o.bl_idname for o in getattr(c.window,'modal_operators',())])
        data.append([o.bl_idname for o in list(c.window_manager.operators)[-2:]])
        if data!=last:
            print(*data,flush=True)
            last=data
        return .15
    except Exception:
        traceback.print_exc()
        finish()
bpy.app.timers.register(tick,first_interval=1)
