import gi
gi.require_version('Gtk','3.0')
from gi.repository import Gtk,GLib
win=Gtk.Window(title='Intuos4 focus check')
win.set_default_size(460,120)
win.set_deletable(False)
win.add(Gtk.Label(label='Проверяю возврат назначений. Окно закроется само.'))
win.show_all()
win.present()
GLib.timeout_add_seconds(12,Gtk.main_quit)
Gtk.main()
