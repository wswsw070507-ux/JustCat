"""Run JustCat-2.0.exe --self-test without creating a tray icon or writing user preferences."""
from __future__ import annotations

import time
import sys
from types import SimpleNamespace

from PySide6.QtCore import QPoint
from PySide6.QtGui import QImage, QPainter
from desktop_pet import Pet
from menu import build_menu
from motion import LABELS
from monitor import Monitor


class MemorySettings(dict):
    def value(self,name,default=None):
        return self.get(name,default)

    def setValue(self,name,value):
        self[name]=value


def simulated():
    return SimpleNamespace(cpu=15.,gpu=4.,mem=52.,gpu_source="test",plugged=True,
                           audio_peak=.1,audio_seconds=0.,audio_enabled=True,
                           network_rates=(1e6,0.),network_active=(True,False))


def render(pet,when):
    image=QImage(pet.size(),QImage.Format_ARGB32_Premultiplied)
    image.fill(0)
    p=QPainter(image)
    try:
        pet.draw(p,when)
    finally:
        p.end()
    return image


def all_actions(menu):
    for item in menu.actions():
        if item.menu() is not None:
            yield from all_actions(item.menu())
        elif item.data() is not None:
            yield item


def smoke(atlas):
    pet=Pet(atlas,simulated(),cfg=MemorySettings(),clock=lambda:100.,timers=False)
    menu=build_menu(pet)
    pet.reactions.opacity=[.9,.75]
    seen=set()
    for action in all_actions(menu):
        name=action.data()
        action.trigger()
        if pet.state!=name:
            raise AssertionError(f"Menu failed to start {name}")
        seen.add(name)
        duration=pet.deadline-pet.state_since
        for fraction in (0.,.24,.51,.74,.96):
            t=100.+fraction*duration
            image=render(pet,t)
            if image.isNull() or not any(bytes(image.constBits())[3::4]):
                raise AssertionError(f"Empty pose: {name} {fraction}")
    if seen!=set(LABELS):
        raise AssertionError(f"Missing menu entries: {set(LABELS)-seen}")
    pet.idle(100.)
    pet.set_scale(.5)
    pet.advance(100.1,QPoint(-1000,-1000))
    pet.set_scale(1.)
    render(pet,100.2)
    mon=Monitor()
    mon.start()
    time.sleep(1.45)
    mon.shutdown.set()
    mon.join(1.)
    if mon.is_alive() or mon._network_sampled_at==0.:
        raise AssertionError("Monitor did not complete sampling")
    if sys.stdout is not None:
        print(f"Self-test OK: {len(seen)} menu actions, {len(seen)*5} rendered frames, {mon.gpu_source}")
    return 0
