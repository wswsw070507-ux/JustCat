"""Right-click and tray menus share the same action handlers."""
from __future__ import annotations

from functools import partial
import sys
import os
from PySide6.QtCore import QSettings
from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import QApplication, QMenu

from desktop_pet import CONF
from motion import LABELS, GESTURES

RUN_KEY = r"HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Run"
GROUPS = {
    "和它玩": ("rub","pounce","lift","wave","jump","walk"),
    "小剧场": ("caught","box","fish","peek","knead","doze","wake","sleep"),
    "电脑联动": ("receive","send","music","charge","fan","busy","dizzy"),
    "办公桌": ("writing","review","waiting"),
    "待机小动作": tuple(GESTURES),
}


def autostart_here():
    stored=QSettings(RUN_KEY,QSettings.NativeFormat).value("JustCat","")
    return os.path.normcase(str(stored).strip('"'))==os.path.normcase(sys.executable)


def set_autostart(enabled):
    cfg=QSettings(RUN_KEY,QSettings.NativeFormat)
    if enabled:
        cfg.setValue("JustCat",f'"{sys.executable}"')
    else:
        cfg.remove("JustCat")
    cfg.sync()


def _action(menu,label,callback,checked=None):
    a=QAction(label,menu)
    if checked is not None:
        a.setCheckable(True)
        a.setChecked(checked)
        a.triggered.connect(callback)
    else:
        a.triggered.connect(lambda _checked=False:callback())
    menu.addAction(a)
    return a


def _radio(menu,options,current,callback):
    group=QActionGroup(menu)
    for label,value in options:
        def choose(checked,v=value):
            if checked:
                callback(v)
        group.addAction(_action(menu,label,choose,current==value))


def _speed(rate):
    return (f"{rate/1048576:.1f} MiB/s" if rate>=1048576
            else f"{rate/1024:.0f} KiB/s")


def build_menu(pet,menu=None):
    m=QMenu() if menu is None else menu
    m.clear()
    m.addAction(f"Just 猫  2.0     CPU {pet.cpu:.0f}%    GPU {pet.gpu:.0f}%    内存 {pet.mem:.0f}%").setEnabled(False)
    down,up=pet.mon.network_rates
    m.addAction(f"↓ {_speed(down)}     ↑ {_speed(up)}").setEnabled(False)
    m.addSeparator()
    actions=m.addMenu("做个动作")
    for title,names in GROUPS.items():
        group=actions.addMenu(title)
        for name in names:
            a=_action(group,LABELS[name],partial(pet.start_action,name,manual=True))
            a.setData(name)
    opt=m.addMenu("互动设置")
    for name,(label,_) in CONF.items():
        _action(opt,label,partial(pet.set_flag,name),pet.flags[name])
    opt.addSeparator()
    opt.addAction(f"GPU 数据源  {pet.mon.gpu_source}").setEnabled(False)
    audio=("已关闭" if not pet.mon.audio_enabled else "暂不可用" if pet.mon.audio_peak is None
           else "已连接")
    opt.addAction("播放音量  "+audio).setEnabled(False)
    def show_info(value):
        pet.show_info=value
        pet.cfg.setValue("show_info",value)
        pet.update()
    _radio(m.addMenu("显示数值"),[("鼠标悬停时","hover"),("一直显示","always"),("不显示","never")],
           pet.show_info,show_info)
    _radio(m.addMenu("大小"),[("小",.5),("中",.7),("大",1.)],pet.scale,pet.set_scale)
    _action(m,"回到主屏右下角",pet.restore)
    if getattr(sys,"frozen",False):
        _action(m,"开机启动此版本",set_autostart,autostart_here())
    m.addSeparator()
    _action(m,"退出",QApplication.quit)
    return m
