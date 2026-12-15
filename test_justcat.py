"""Offscreen regression tests. Run with python -m unittest -v test_justcat."""
import math
import os
os.environ["QT_QPA_PLATFORM"]="offscreen"
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication
from justcat import load_atlas
from desktop_pet import Pet
from behaviour import Reactions, Surprises
from menu import build_menu
from motion import LABELS, LENGTH, pose_for
from monitor import Monitor
from verify import MemorySettings, simulated, render, all_actions

APP=QApplication.instance() or QApplication([])
QFontDatabase.addApplicationFont(os.path.join(os.getenv("WINDIR","C:/Windows"),"Fonts","msyh.ttc"))
ATLAS=load_atlas()


class Desktop(unittest.TestCase):
    def setUp(self):
        self.t=100.
        self.mon=simulated()
        self.mon.network_active=(False, False)
        self.mon.network_rates=(0.,0.)
        self.cfg=MemorySettings()
        self.pet=Pet(ATLAS,self.mon,cfg=self.cfg,clock=lambda:self.t,timers=False)
        self.pet.home=QPoint(390,470)
        self.pet.place(self.pet.home)
        self.pet.next_action=self.pet.next_gesture=1000.
        self.head=self.pet.head_screen_pos()
        self.far=QPoint(-2000,-2000)
        self.pet.last_mouse=QPoint(self.far)

    def tearDown(self):
        self.pet.close()
        self.pet.deleteLater()
        APP.processEvents()

    def tick(self,dt,where=None):
        self.t+=dt
        self.pet.advance(self.t,self.far if where is None else where)

    def ev(self,point):
        return SimpleNamespace(button=lambda:Qt.LeftButton,globalPosition=lambda:QPointF(point))

    def click(self):
        e=self.ev(self.head)
        self.pet.mousePressEvent(e)
        self.pet.mouseReleaseEvent(e)

    def test_menu_actions_and_renders(self):
        m=build_menu(self.pet)
        seen=set()
        for a in all_actions(m):
            a.trigger()
            name=a.data()
            self.assertEqual(self.pet.state,name)
            seen.add(name)
            self.assertTrue(self.pet.manual)
            i=render(self.pet,self.t+.4)
            self.assertTrue(any(bytes(i.constBits())[3::4]))
        self.assertEqual(seen,set(LABELS))

    def test_hover_cannot_swallow_click(self):
        self.tick(.04,self.head)
        self.tick(.43,self.head)
        self.assertEqual(self.pet.state,"wave")
        self.click()
        self.assertEqual(self.pet.state,"jump")
        self.tick(.70,self.head)
        self.assertEqual(self.pet.state,"idle")

    def test_no_truncation(self):
        for name in ("idle-wash","idle-stretch","writing","music","knead","box"):
            self.pet.start_action(name)
            for j in range(6):
                self.tick(.06,self.head+QPoint(150+j*3,0))
                self.assertEqual(self.pet.state,name)

    def test_drag_drop_and_persistence(self):
        p=self.pet
        p.start_action("jump")
        p.mousePressEvent(self.ev(self.head))
        self.t+=.13
        p.mouseMoveEvent(self.ev(self.head+QPoint(72,-40)))
        self.assertEqual(p.state,"drag")
        self.assertGreater(p.swing,0.)
        for j in range(40):
            self.tick(.033,self.head+QPoint(72,-40))
        self.assertLess(abs(p.swing),.18)
        p.mouseReleaseEvent(self.ev(self.head+QPoint(72,-40)))
        self.assertEqual(p.state,"land")
        self.tick(.4)
        self.assertEqual(p.state,"idle")
        self.assertEqual(self.cfg["feet_v2"],p.home)
        self.assertEqual(p.base,p.home)

    def test_mouse_rub(self):
        for x in (-25,23,-24,25):
            self.tick(.12,self.head+QPoint(x,-18))
        self.assertEqual(self.pet.state,"rub")

    def test_deliberate_play_and_cooldown(self):
        for x in (75,132,75,138):
            self.tick(.1,self.head+QPoint(x,-15))
        self.assertEqual(self.pet.state,"pounce")
        old=self.pet.home
        self.tick(LENGTH["pounce"]+.02)
        self.assertEqual(self.pet.state,"idle")
        self.assertGreater(self.pet.home.x(),old.x())
        self.assertEqual(self.pet.base,self.pet.home)
        self.assertGreater(self.pet.next_play,self.t)

    def test_little_jitter_is_not_play(self):
        for j in range(100):
            self.tick(.04,self.head+QPoint(96+j%7,10))
        self.assertEqual(self.pet.state,"look")
        self.pet.set_flag("play",False)
        for x in (75,132,75,138):
            self.tick(.1,self.head+QPoint(x,-15))
        self.assertNotEqual(self.pet.state,"pounce")

    def test_sleep_and_caught(self):
        p=self.pet
        p.idle_for=51
        p.reactions.low_since=self.t-47
        p.last_mouse=self.far
        self.tick(.1)
        self.assertEqual(p.state,"doze")
        self.tick(LENGTH["doze"]+.03)
        self.assertEqual(p.state,"sleep")
        self.tick(2.6)
        self.tick(.1,self.head+QPoint(180,0))
        self.assertEqual(p.state,"caught")
        self.tick(4.6)
        self.assertEqual(p.state,"idle")
        self.assertGreater(p.next_sleep,self.t+80)

    def test_click_wakes_and_stretches(self):
        self.pet.start_action("sleep",manual=True)
        self.t+=4
        self.click()
        self.assertEqual(self.pet.state,"wake")
        self.assertEqual(self.pet.pose(self.t+4.)[0].row,"idle-stretch")
        self.tick(6.)
        self.assertEqual(self.pet.state,"idle")

    def test_new_power_edge_not_startup(self):
        r=self.pet.reactions
        r.sample(101.,self.mon,10.,15.,50.,True)
        self.assertIsNone(r.next(101.))
        self.mon.plugged=False
        r.sample(102.,self.mon,10.,15.,50.,True)
        self.mon.plugged=True
        r.sample(103.,self.mon,10.,15.,50.,True)
        self.tick(3.)
        self.assertEqual(self.pet.state,"charge")
        self.assertIsNone(r.next(108.))

    def test_audio_and_high_gpu(self):
        self.mon.audio_seconds=6.
        self.pet.pull_stats()
        self.tick(5.)
        self.assertEqual(self.pet.state,"music")
        self.pet.set_flag("audio",False)
        self.assertFalse(self.mon.audio_enabled)
        self.mon.audio_seconds=0.
        self.mon.gpu=96.
        for _ in range(32):
            self.pet.pull_stats()
            self.tick(1.)
            if self.pet.state=="fan":
                break
        self.assertEqual(self.pet.state,"fan")

    def test_two_way_network(self):
        m=self.mon
        m.network_rates=(9*1024**2,1024**2)
        m.network_active=(True,True)
        r=self.pet.reactions
        for j in range(1,12):
            r.sample(self.t+j,m,11,10,30,True)
            r.wave(.1,m)
        self.assertEqual(r.opacity,[1.,1.])
        self.assertGreater(r.velocity[0],r.velocity[1])
        self.assertEqual(r.next(111),"receive")
        r.record("receive",111)
        self.assertIsNone(r.next(115))
        self.assertEqual(r.next(132),"send")
        m.network_active=(False,True)
        for j in range(6):
            r.wave(.1,m)
        self.assertEqual(r.opacity,[0.,1.])

    def test_peek_retreat(self):
        p=self.pet
        origin=QPoint(p.home)
        p.start_action("peek",manual=True)
        self.tick(2.52)
        self.assertNotEqual(p.base,p.home)
        self.tick(.1,p.base-QPoint(0,70))
        self.assertIsNotNone(p.peek_end)
        self.tick(1.3)
        self.assertEqual(p.base,origin)
        self.assertEqual(p.state,"idle")

    def test_small_medium_large(self):
        p=self.pet
        p.show_info="always"
        p.reactions.opacity=[1.,1.]
        for scale in (.5,.7,1.):
            p.set_scale(scale)
            self.assertEqual(p.base,p.home)
            for name in ("jump","writing","send","receive","box","fan","music","lift"):
                p.start_action(name)
                for k in (.2,.5,.7):
                    pic=render(p,self.t+LENGTH[name]*k)
                    a=np.frombuffer(pic.constBits(),dtype=np.uint8).reshape(pic.height(),pic.width(),4)[:,:,3]
                    self.assertFalse(a[0].any() or a[-1].any(),(name,k,scale))
                    self.assertFalse(a[:,0].any() or a[:,-1].any(),(name,k,scale))

    def test_rare_quota(self):
        s=self.pet.surprises
        s.limit=2
        s.due=self.t
        for i in range(2):
            self.assertIsNotNone(s.choose(self.t+6000*i,True))
        self.assertIsNone(s.choose(self.t+12000,True))
        self.assertEqual(Surprises(self.t,self.cfg).count,2)

    def test_blink(self):
        self.pet.next_blink=self.t+.05
        self.tick(.1)
        self.assertEqual(self.pet.pose(self.t)[0].i,2)
        self.tick(.20)
        self.assertNotEqual(self.pet.pose(self.t)[0].i,2)

    def test_right_left_masks(self):
        for j in range(8):
            a=ATLAS.frame("running-right",j)
            b=ATLAS.frame("running-left",j)
            self.assertTrue(np.array_equal(a.alpha,b.alpha[:,::-1]))
            self.assertLess(b.ear_tips[0][0],b.ear_tips[1][0])

    def test_valid_frame_indices(self):
        for action,length in LENGTH.items():
            for i in range(math.ceil(length*60)):
                frame=pose_for(action,i/60)
                self.assertLess(frame.i,len(ATLAS.rows[frame.row]),action)
                self.assertGreaterEqual(frame.i,0,action)


class Network(unittest.TestCase):
    def test_hysteresis_and_counter_reset(self):
        m=Monitor()
        def traffic(rx,tx):
            return {"Ethernet":SimpleNamespace(bytes_recv=rx,bytes_sent=tx,packets_recv=0,packets_sent=0)}
        values=[traffic(0,0),traffic(300000,800000),traffic(450000,810000),traffic(10,0)]
        with patch("monitor.psutil.net_io_counters",side_effect=values),patch(
                "monitor.time.monotonic",side_effect=[1,2,3,4]),patch("monitor.psutil.net_if_addrs",return_value={}):
            for target in ((False,False),(True,True),(True,False),(False,False)):
                m._sample_network()
                self.assertEqual(m.network_active,target)


if __name__=="__main__":
    unittest.main()
