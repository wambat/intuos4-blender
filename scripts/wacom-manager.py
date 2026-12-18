#!/usr/bin/env python3
import json, re, subprocess as sp
from pathlib import Path
import gi
gi.require_version('Gtk','3.0')
from gi.repository import Gtk, GLib
HOME=Path.home(); DIR=HOME/'.config/wacom-manager'; FILE=DIR/'profiles.json'; OLED=HOME/'tools/intuos4-oled/intuos4oled.py'
DEFAULT={'monitor':'DVI-D-0','ratio':True,'brightness':15,'keys':[[str(n),l,a] for n,l,a in zip([1,2,3,8,9,10,11,12],['CTRL','SHIFT','ALT','UNDO','TAB','EXTRUDE','GRAB','ROTATE'],['key +ctrl','key +shift','key +alt','key ctrl z','key Tab','key e','key g','key r'])],'up':'button 4','down':'button 5'}
def run(*args): return sp.check_output(args,text=True,stderr=sp.STDOUT).strip()
def monitors():
 return {m[0]:m[1] for m in re.findall(r'\d+:\s+\S+\s+(\d+/\d+x\d+/\d+\+\d+\+\d+)\s+(\S+)', '')} if False else {m.group(2):re.sub(r'/\d+','',m.group(1)) for m in re.finditer(r'\d+:\s+\S+\s+(\d+/\d+x\d+/\d+[+-]\d+[+-]\d+)\s+(\S+)',run('xrandr','--listmonitors'))}
def devices():
 return {m.group(2):m.group(1) for m in re.finditer(r'Intuos4.*?id:\s*(\d+)\s+type:\s*(\w+)',run('xsetwacom','--list','devices'))}
def apply(p, oled=True):
 import fcntl
 lock=(HOME/".cache/intuos4-pad.lock").open("a")
 try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 except BlockingIOError: return ["Intuos4 is busy in Blender or calibration"]
 d=devices(); geo=monitors()[p['monitor']]; w,h=map(int,re.match(r'(\d+)x(\d+)',geo).groups()); errors=[]
 def attempt(*a):
  try: run(*a)
  except Exception as e: errors.append(str(e)+(' '+e.output if hasattr(e,'output') else ''))
 for t in ('STYLUS','ERASER','CURSOR'):
  if t not in d: continue
  i=d[t]; attempt('xsetwacom','set',i,'ResetArea')
  if p['ratio']:
   x,y=44704,27940; nw=min(x,round(y*w/h)); nh=min(y,round(x*h/w)); a=(x-nw)//2;b=(y-nh)//2
   attempt('xsetwacom','set',i,'Area',*map(str,(a,b,a+nw,b+nh)))
  attempt('xsetwacom','set',i,'MapToOutput',geo)
 if 'PAD' not in d: raise RuntimeError('Pad not found')
 for j,(n,label,action) in enumerate(p['keys']):
  attempt('xsetwacom','set',d['PAD'],'Button',n,action)
  if oled: attempt('/usr/bin/python3',str(OLED),'set','-b',str(j),'-t',label,'--font','DejaVu Sans','--lum',str(p['brightness']))
 for k in ('up','down'): attempt('xsetwacom','set',d['PAD'],'AbsWheel'+k.title(),p[k])
 return errors
class App(Gtk.Window):
 def __init__(self):
  super().__init__(title='Wacom Profile Manager — PTK-640'); self.set_default_size(650,520); self.set_border_width(14)
  self.profiles=json.loads(FILE.read_text()) if FILE.exists() else {'Blender':DEFAULT}; self.current=next(iter(self.profiles)); self.loading=False
  box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=9); self.add(box)
  def row(label,widget):
   r=Gtk.Box(spacing=8); r.pack_start(Gtk.Label(label=label,xalign=0),False,False,0);r.pack_start(widget,True,True,0);box.pack_start(r,False,False,0)
  self.profile=Gtk.ComboBoxText(); [self.profile.append_text(n) for n in self.profiles]; row('Profile',self.profile)
  self.name=Gtk.Entry(); row('Save as',self.name)
  self.monitor=Gtk.ComboBoxText(); self.ms=list(monitors()); [self.monitor.append_text(n) for n in self.ms];row('Monitor',self.monitor)
  self.ratio=Gtk.CheckButton(label='Preserve aspect ratio');box.pack_start(self.ratio,False,False,0)
  self.brightness=Gtk.SpinButton.new_with_range(0,15,1);row('OLED brightness',self.brightness)
  grid=Gtk.Grid(column_spacing=8,row_spacing=5);box.pack_start(grid,True,True,0)
  for c,l in enumerate(['OLED','X11 button','Label','Action']):grid.attach(Gtk.Label(label=l),c,0,1,1)
  self.entries=[]
  for j in range(8):
   grid.attach(Gtk.Label(label=str(j)),0,j+1,1,1); es=[Gtk.Entry() for _ in range(3)];es[0].set_width_chars(4);es[1].set_width_chars(12);es[2].set_hexpand(True)
   for c,e in enumerate(es):grid.attach(e,c+1,j+1,1,1)
   self.entries.append(es)
  self.up=Gtk.Entry();self.down=Gtk.Entry();row('Ring up',self.up);row('Ring down',self.down)
  self.oled=Gtk.CheckButton(label='Update OLED labels');self.oled.set_active(True);box.pack_start(self.oled,False,False,0)
  r=Gtk.Box(spacing=8);box.pack_start(r,False,False,0)
  for label,cb in [('Save profile',self.save),('Apply',self.go)]:
   b=Gtk.Button(label=label);b.connect('clicked',cb);r.pack_start(b,True,True,0)
  self.status=Gtk.Label(label='');self.status.set_line_wrap(True);box.pack_start(self.status,False,False,0)
  self.profile.connect('changed',self.load);self.profile.set_active(0)
 def load(self,*_):
  n=self.profile.get_active_text();p=self.profiles[n];self.name.set_text(n);self.monitor.set_active(self.ms.index(p['monitor']) if p['monitor'] in self.ms else 0);self.ratio.set_active(p['ratio']);self.brightness.set_value(p['brightness']);self.up.set_text(p['up']);self.down.set_text(p['down'])
  for es,vs in zip(self.entries,p['keys']):
   for e,v in zip(es,vs):e.set_text(v)
 def data(self):return dict(monitor=self.monitor.get_active_text(),ratio=self.ratio.get_active(),brightness=self.brightness.get_value_as_int(),keys=[[e.get_text() for e in es] for es in self.entries],up=self.up.get_text(),down=self.down.get_text())
 def save(self,*_):
  n=self.name.get_text().strip();
  if not n:return
  if n not in self.profiles:self.profile.append_text(n)
  self.profiles[n]=self.data();DIR.mkdir(parents=True,exist_ok=True);FILE.write_text(json.dumps(self.profiles,indent=2));self.status.set_text('Saved '+n)
 def go(self,*_):
  try:
   errors=apply(self.data(),self.oled.get_active());self.status.set_text('\n'.join(errors) if errors else 'Applied successfully')
  except Exception as e:self.status.set_text(str(e))
if __name__=='__main__':
 import sys
 if len(sys.argv)>1 and sys.argv[1]=='--apply':
  p=json.loads(FILE.read_text())[sys.argv[2]]; errors=apply(p,False);print('\n'.join(errors));sys.exit(bool(errors))
 app=App();app.connect('destroy',Gtk.main_quit);app.show_all();Gtk.main()
