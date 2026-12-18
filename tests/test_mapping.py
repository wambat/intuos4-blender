import sys
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

bpy=MagicMock()
bpy.types.AddonPreferences=object
bpy.props.StringProperty.side_effect=lambda **kw: kw.get('default')
bpy.props.EnumProperty.side_effect=lambda **kw: kw.get('default')
with patch.dict(sys.modules, bpy=bpy):
    from blender_addon import wacom_blender_context as w

class Mapping(unittest.TestCase):
    def setUp(self):
        self.p=SimpleNamespace(**w.WACOM_Preferences.__annotations__)
        self.p.use_file=False
        self.p.center=1
        self.p.cycle=True
        self.p.reverse=False
        self.p.brightness=15

    def test_order(self):
        self.assertEqual(w.mapping(self.p),((2,3,8,9,10,11,12,13),1))
        self.p.center=2
        with self.assertRaises(ValueError): w.mapping(self.p)

    def test_shell_wheel(self):
        with patch.object(w,'run',return_value='xsetwacom set "Pad" "AbsWheelUp" "3" "button +4 -4 "'):
            self.assertEqual(w.read_action('10','AbsWheelUp'),'button +4 -4')

    def test_ring(self):
        for mode in w.PROFILES:
            for slot in range(4):
                t=w.target(self.p,mode,slot)
                self.assertEqual(t[2],tuple(w.PROFILES[mode]))
                self.assertEqual(t[5],'button 0')
        self.assertEqual(w.target(self.p,'SCULPT',1)[6][1],'key bracketright')
        self.p.reverse=True
        self.p.cycle=False
        self.assertEqual(w.target(self.p,'SCULPT',1)[5:7],('key Escape',('key bracketright','key bracketleft')))

    def test_no_oled_on_ring_change(self):
        old=w.target(self.p,'OBJECT',0)
        with patch.object(w,'_snapshot',MagicMock()),patch.object(w,'_last',old), \
             patch.object(w,'OLED',MagicMock()),patch.object(w,'pad_id',return_value='10'), \
             patch.object(w,'encode',side_effect=lambda a,c:a),patch.object(w,'write_action') as run,patch.object(w,'write_oled') as oled:
            w.apply(w.target(self.p,'OBJECT',1))
            oled.assert_not_called()
            self.assertEqual(run.call_count,2)

    def test_extra_wheels_disabled_only_on_capture(self):
        state=w.target(self.p,'SCULPT',1)
        with patch.object(w,'_snapshot',None),patch.object(w,'_last',None), \
             patch.object(w,'capture',return_value=(None,{p:(p[0],) for p in w.WHEEL+w.EXTRA_WHEEL+tuple(('Button',str(n)) for n in (1,*w.BUTTONS))},None,None,MagicMock(),None,{})), \
             patch.object(w,'OLED',MagicMock()),patch.object(w,'pad_id',return_value='10'), \
             patch.object(w,'encode',side_effect=lambda a,c:a),patch.object(w,'write_action') as run,patch.object(w,'write_oled'):
            w.apply(state)
            w.apply(w.target(self.p,'SCULPT',2))
            disabled=[a.args[1] for a in run.call_args_list if a.args[-1]=='button 0' and a.args[1]!='Button']
            self.assertEqual(disabled,['RelWheelUp','RelWheelDown','AbsWheel2Up','AbsWheel2Down'])

    def test_x11_codes(self):
        codes=w.keycodes('26 0x0065 (e) 0x06d5 (Cyrillic_u)\n37 0xffe3 (Control_L)')
        self.assertEqual(w.encode('key e',codes),('1114138','65562'))
        self.assertEqual(w.encode('key +ctrl e -ctrl',codes),('1114149','1114138','65562','65573'))
        self.assertEqual(w.encode('button 9',codes),('1572873','524297'))
        with self.assertRaises(ValueError): w.encode('key missing',codes)
