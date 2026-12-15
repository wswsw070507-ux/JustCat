"""Transparent Windows pet and its interaction controller."""
from __future__ import annotations

import math
import random
import time
from collections import OrderedDict

from PySide6.QtCore import QPoint, QRect, QRectF, QSettings, Qt, QTimer
from PySide6.QtGui import QColor, QCursor, QFont, QImage, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QApplication, QWidget

import art
import quill
from behaviour import Reactions, Surprises
from motion import GESTURES, LENGTH, Pose, Strokes, ease, pose_for
from sprites import recolor
from system_state import seconds_idle

PASSIVE = ("idle","look")
CONF = {
    "roam": ("自动走动和探头", True),
    "auto": ("自动小动作和彩蛋", True),
    "sleep": ("低负载时打盹", True),
    "react": ("电脑状态联动", True),
    "audio": ("持续有声音时戴耳机", True),
    "play": ("摸头和逗猫", True),
}
LENGTH["writing"] = quill.DURATION


def _bounded(value, low, high):
    return max(low,min(high,value)) if high>=low else (low+high)/2


class Pet(QWidget):
    def __init__(self,atlas,mon,*,cfg=None,clock=time.monotonic,timers=True):
        super().__init__(None,Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint|Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setWindowTitle("Just 猫 · 2.0")
        self.atlas,self.mon,self.clock=atlas,mon,clock
        self.cfg=cfg if cfg is not None else QSettings("JustCat","JustCat")
        self.scale=float(self.cfg.value("scale",.7))
        if self.scale not in (.5,.7,1.):
            self.scale=.7
        self.show_info=self.cfg.value("show_info","hover")
        self.flags={k:str(self.cfg.value(k,default)).lower() not in ("false","0","no")
                    for k,(_,default) in CONF.items()}
        self.sync_audio()
        self.cpu,self.mem,self.gpu=mon.cpu,mon.mem,mon.gpu
        self._cache=OrderedDict()
        self._paint_stats=None
        self._resize()
        self.home=self.initial_position()
        self.place(self.home)
        now=clock()
        self.state="idle"
        self.state_since=self.last_t=now
        self.deadline=math.inf
        self.manual=False
        self.side=1
        self.distance=0.
        self.walk_x=float(self.home.x())
        self.look_i=self.look_target=8
        self.look_step=0.
        self.strokes=Strokes()
        self.last_mouse=QCursor.pos()
        self.last_mouse_move=-1e9
        self.hovering=False
        self.hover_since=now
        self.wave_due=now
        self.wave_sent=False
        self.next_play=now
        self.follow=0.
        self.last_rub=-1e9
        self.pressing=self.dragged=False
        self.press_pos=self.grab_offset=QPoint()
        self.swing=self.swing_rate=0.
        self.drag_last=now
        self.next_action=now+random.uniform(8,16)
        self.next_gesture=now+random.uniform(4,7)
        self.next_blink=now+random.uniform(1.8,4.2)
        self.blink_until=0.
        self.rest_frame=-1
        self.double_pending=False
        self.next_sleep=now
        self.sleep_pending=False
        self.away=False
        self.idle_for=0.
        self.peek_screen=None
        self.peek_end=None
        self.peek_x=0.
        self.reactions=Reactions(now,mon)
        self.surprises=Surprises(now,self.cfg)
        self.timer=QTimer(self)
        self.timer.setInterval(33)
        self.timer.timeout.connect(self.tick)
        self.stats_timer=QTimer(self)
        self.stats_timer.setInterval(1000)
        self.stats_timer.timeout.connect(self.pull_stats)
        if timers:
            self.timer.start()
            self.stats_timer.start()

    def sync_audio(self):
        self.mon.audio_enabled=self.flags["audio"] and self.flags["react"]

    def set_flag(self,name,enabled):
        self.flags[name]=bool(enabled)
        self.cfg.setValue(name,self.flags[name])
        self.sync_audio()
        if not enabled and name=="play":
            self.strokes.reset()
        if not enabled and name=="sleep":
            self.sleep_pending=False
            if self.state=="sleep" and not self.manual:
                self.wake_up()

    def _resize(self):
        # Transparent overscan for the plane, foot bounce, ear waves and pounce.
        self.center_x=max(119,round(229*self.scale))
        self.feet_y=round(272*self.scale)+15
        self.setFixedSize(2*self.center_x,self.feet_y+round(18*self.scale))
        self.zero=QPoint(self.center_x,self.feet_y)

    def set_scale(self,value):
        if value not in (.5,.7,1.):
            return
        self.scale=value
        self.cfg.setValue("scale",value)
        self._resize()
        self.home=self.clamp(self.home)
        if self.state in ("pounce","peek","walk"):
            self.idle(self.clock())
        self.place(self.home)
        self.save_position()
        self.update()

    def geometry_at(self,point):
        screen=QApplication.screenAt(point) or QApplication.primaryScreen()
        return screen.availableGeometry()

    def clamp(self,pt,geom=None):
        g=geom if geom is not None else self.geometry_at(pt)
        pad=round(82*self.scale)
        return QPoint(round(_bounded(pt.x(),g.left()+pad,g.right()-pad)),
                      round(_bounded(pt.y(),g.top()+244*self.scale+7,g.bottom()-4)))

    def initial_position(self):
        pos=self.cfg.value("feet_v2")
        if not isinstance(pos,QPoint):
            legacy=self.cfg.value("pos")
            if isinstance(legacy,QPoint):
                pos=legacy+QPoint(max(98,round(96*self.scale)),26+round(193*self.scale))
        if isinstance(pos,QPoint) and QApplication.screenAt(pos):
            return self.clamp(pos)
        return self.corner()

    def corner(self):
        g=QApplication.primaryScreen().availableGeometry()
        return self.clamp(QPoint(g.right()-150,g.bottom()-9),g)

    def restore(self):
        self.pressing=self.dragged=False
        self.home=self.corner()
        self.idle(self.clock())
        self.place(self.home)
        self.save_position()

    def screen_changed(self,*_):
        if QApplication.screenAt(self.home) is None:
            self.restore()
        else:
            self.home=self.clamp(self.home)
            self.place(self.home)

    def place(self,point):
        self.base=QPoint(point)
        self.move(point-self.zero)

    def save_position(self):
        self.cfg.setValue("feet_v2",self.home)

    def head_screen_pos(self):
        dx=self.side*self.distance*self.scale if self.state=="pounce" else 0
        return self.base+QPoint(round(dx),-round(105*self.scale))

    def pull_stats(self):
        now=self.clock()
        for name in ("cpu","mem","gpu"):
            old=getattr(self,name)
            setattr(self,name,old+.45*(getattr(self.mon,name)-old))
        self.reactions.sample(now,self.mon,self.cpu,self.gpu,self.mem,self.mon.audio_enabled)
        self.idle_for=seconds_idle()
        if self.idle_for is None:
            self.idle_for=now-max(self.last_mouse_move,self.state_since)
        if self.state=="sleep" and self.idle_for>43:
            self.away=True
        self.update()

    def _state(self,name,now,seconds=math.inf,manual=False):
        if self.state=="peek" and name!="peek":
            self.place(self.home)
            self.peek_screen=None
        if self.state in ("sleep","wake","caught") and name not in ("sleep","doze"):
            self.next_sleep=now+90
        if self.state=="walk" and name!="walk":
            self.save_position()
        self.state=name
        self.state_since=now
        self.deadline=now+seconds
        self.manual=manual
        if name not in PASSIVE:
            self.strokes.reset()
        self.update()

    def idle(self,now):
        previous=self.state
        self._state("idle",now)
        self.next_gesture=max(self.next_gesture,now+random.uniform(2.7,5.8))
        if previous not in PASSIVE:
            self.next_action=max(self.next_action,now+random.uniform(5,10))
        if previous in ("wake","caught","sleep"):
            self.next_action=now+random.uniform(9,17)
            self.reactions.earliest=max(self.reactions.earliest,now+6)
        self.sleep_pending=False

    def start_action(self,name,*,manual=False,now=None,side=None,offset=0.,to_sleep=False):
        if self.state=="drag" or (name not in LENGTH and name not in ("sleep","walk")):
            return False
        now=self.clock() if now is None else now
        self.sleep_pending=to_sleep
        self.side=1 if side is None else side
        g=self.geometry_at(self.home)
        left=self.home.x()-g.left()-82*self.scale
        right=g.right()-self.home.x()-82*self.scale
        length=LENGTH.get(name,0.)
        if name=="walk":
            self.side=(-1 if right<130*self.scale else 1 if left<130*self.scale
                       else random.choice((-1,1)))
            self.walk_x=float(self.home.x())
            length=random.uniform(1.9,3.9)
        elif name=="sleep":
            length=random.uniform(52,116)
            self.away=self.idle_for>43
        elif name=="pounce":
            if side is None:
                self.side=1 if right>left else -1
            available=right if self.side==1 else left
            self.distance=min(83.,max(0.,available/self.scale))
        elif name=="peek":
            self.peek_screen=g
            self.side=1 if left<right else -1
            self.peek_end=None
        elif name=="rub":
            self.follow=0.
            self.last_rub=now
        elif name in ("wake","caught"):
            self.next_sleep=now+90
        self._state(name,now-offset,length,manual)
        self.reactions.record(name,now)
        if name in ("rub","pounce"):
            self.next_play=now+(3.35 if name=="rub" else 8.5)
        if not manual and name not in GESTURES:
            self.next_action=now+length+random.uniform(12,24)
        if manual:
            self.wave_due=now+max(6,length+1)
        return True

    def wake_up(self,caught=False):
        if self.state!="sleep":
            return
        now=self.clock()
        # Reverse only the part of the settling sequence that has played.
        if caught and now-self.state_since>2:
            self.start_action("caught",now=now,offset=.94)
        else:
            self.start_action("wake",now=now,offset=.97*(1-phase01((now-self.state_since)/1.8)))

    def _finish(self,now):
        if self.state=="sleep":
            self.wake_up()
            return
        if self.state=="doze" and self.sleep_pending and self.flags["sleep"]:
            self.start_action("sleep",now=now)
            return
        if self.state=="pounce":
            self.home=self.clamp(self.home+QPoint(round(self.side*self.distance*self.scale),0))
            self.place(self.home)
            self.save_position()
        self.idle(now)

    def _track_pointer(self,now,mouse,dt):
        moved=(mouse-self.last_mouse).manhattanLength()>2
        if moved:
            self.last_mouse=mouse
            self.last_mouse_move=now
        h=self.head_screen_pos()
        dx,dy=(mouse.x()-h.x())/self.scale,(mouse.y()-h.y())/self.scale
        over=((dx/71)**2+(dy/72)**2<=1.07 or (abs(dx)<51 and 38<dy<108))
        if self.state=="sleep":
            over=abs(dx)<88 and 0<dy<110
        if over!=self.hovering:
            self.hovering=over
            self.hover_since=now
            self.wave_sent=False
            self.update()
        if self.state=="sleep":
            if self.away and (moved or self.idle_for<1.5) and now-self.state_since>2.2:
                self.wake_up(caught=True)
            elif self.cpu>40 or self.gpu>35 or (self.mon.audio_enabled and self.mon.audio_seconds>4):
                if not self.manual or now-self.state_since>=3.5:
                    self.wake_up()
            return
        if self.sleep_pending and (over or self.reactions.low_since is None or moved):
            self.sleep_pending=False
            self.next_sleep=now+18
        if self.state=="rub":
            self.follow+=(_bounded(dx/52,-1,1)-self.follow)*min(1.,dt*12)
            if moved and abs(dx)<65 and -74<dy<20 and now-self.state_since<5.3:
                self.last_rub=now
                self.deadline=max(self.deadline,now+.72)
            return
        if self.pressing:
            return
        if moved and self.flags["play"] and now>=self.next_play and not self.manual and (
                self.state in PASSIVE or self.state=="wave"):
            on_head=abs(dx)<=65 and -73<=dy<=21
            nearby=86<abs(dx)<283 and -100<dy<90
            zone="rub" if on_head else ("right" if dx>0 else "left") if nearby else ""
            if self.strokes.feed(zone,mouse.x(),now,max(8,self.scale*(20 if on_head else 36))):
                self.start_action("rub" if on_head else "pounce",side=1 if dx>=0 else -1,now=now)
                return
        if self.state not in PASSIVE:
            return
        if over and not self.wave_sent and now-self.hover_since>.42:
            self.wave_sent=True
            if now>=self.wave_due and self.flags["auto"]:
                self.wave_due=now+16
                self.start_action("wave",now=now)
                return
        recent=now-self.last_mouse_move<2.2
        active=recent and not over and math.hypot(dx,dy)*self.scale<900
        if active:
            self.look_target=round(math.degrees(math.atan2(dx,-dy))/22.5)%16
            if self.state!="look":
                self.look_i=8
                self._state("look",now)
        elif self.state=="look":
            self.look_target=8
            if self.look_i==8:
                self.idle(now)
                self.next_action=max(self.next_action,now+2.6)
        if self.state=="look" and now>=self.look_step and self.look_i!=self.look_target:
            self.look_step=now+.042
            delta=(self.look_target-self.look_i)%16
            self.look_i=(self.look_i+(1 if delta<=8 else -1))%16
            self.update()

    def _automatic(self,now):
        if self.pressing or self.hovering:
            return
        if self.flags["react"] and now-self.last_mouse_move>.38:
            event=self.reactions.next(now)
            if event:
                self.start_action(event,now=now)
                return
        if self.state!="idle":
            return
        low=self.reactions.low_since
        if (self.flags["sleep"] and low is not None and now-low>=45 and
                now>=self.next_sleep and now-self.last_mouse_move>=5):
            self.start_action("doze",now=now,to_sleep=True)
            return
        if not self.flags["auto"]:
            return
        if now>=self.next_action:
            surprise=self.surprises.choose(now,self.flags["roam"])
            self.start_action(surprise or self.reactions.ordinary(self.flags["roam"]),now=now)
        elif now>=self.next_gesture:
            self.start_action(self.reactions.gesture(),now=now)
            self.next_gesture=now+random.uniform(10,19)

    def _peek(self,now,mouse):
        t=now-self.state_since
        g=self.peek_screen
        border=g.left() if self.side>0 else g.right()
        delta=self.side
        initial=border+delta*round(75*self.scale)
        far=border-delta*round(84*self.scale)
        near=border-delta*round(4*self.scale)
        if self.peek_end is None:
            f=ease(t,0,.86)
            x=self.home.x()*(1-f)+initial*f
            x+=(far-initial)*ease(t,.86,1.25)
            x+=(near-far)*ease(t,1.64,2.39)
            x+=delta*round(4*self.scale)*math.sin(t*3.7)*ease(t,2.39,2.7)
            if (t>2.18 and (mouse-QPoint(round(x),self.home.y()-round(100*self.scale))).manhattanLength()
                    <165*self.scale and now-self.last_mouse_move<.53) or t>=4.34:
                self.peek_end=now
                self.peek_x=x
                self.deadline=now+1.24
        if self.peek_end is not None:
            s=now-self.peek_end
            x=self.peek_x+(far-self.peek_x)*ease(s,0,.23)
            x+=(self.home.x()-far)*ease(s,.38,1.24)
        self.place(QPoint(round(x),self.home.y()))

    def tick(self):
        self.advance(self.clock(),QCursor.pos())

    def advance(self,now,mouse):
        dt=min(.105,max(0.,now-self.last_t))
        self.last_t=now
        waves=any(self.mon.network_active) or any(self.reactions.opacity)
        if waves:
            self.reactions.wave(dt,self.mon)
            self.update()
        if self.state=="drag":
            # A damped pendulum under the pickup point.
            if now-self.drag_last>.055:
                self.swing_rate+=(-105*self.swing-11*self.swing_rate)*dt
                self.swing=_bounded(self.swing+dt*self.swing_rate,-21,21)
            self.last_mouse=mouse
            self.update()
            return
        self._track_pointer(now,mouse,dt)
        if now>=self.deadline:
            self._finish(now)
        if self.state in PASSIVE:
            self._automatic(now)
        if self.state=="idle":
            resting=int((now-self.state_since)/.46)
            if self.rest_frame!=resting:
                self.rest_frame=resting
                self.update()
            if now>=self.next_blink:
                self.blink_until=now+random.uniform(.095,.154)
                if not self.double_pending and random.random()<.135:
                    self.double_pending=True
                    self.next_blink=now+.29
                else:
                    self.double_pending=False
                    self.next_blink=now+random.uniform(2.85,7.7)
                self.update()
            if self.blink_until and now>=self.blink_until:
                self.blink_until=0.
                self.update()
            return
        if self.state=="look":
            return
        if self.state=="walk":
            stride=min(1.,(now-self.state_since)*5.5,(self.deadline-now)*5.5)
            self.walk_x+=self.side*dt*self.scale*112*max(.1,stride)
            new=self.clamp(QPoint(round(self.walk_x),self.home.y()),self.geometry_at(self.home))
            self.home=new
            self.place(new)
            if abs(new.x()-self.walk_x)>1.1:
                self.idle(now)
        if self.state=="peek":
            self._peek(now,mouse)
        self.update()

    def pose(self,now):
        age=max(0.,now-self.state_since)
        if self.state=="writing":
            return Pose(*quill.cat_frame(age)), age
        if self.state=="peek":
            if age<.86:
                return pose_for("walk",age,side=-self.side),age
            if self.peek_end is not None and now-self.peek_end>.37:
                return pose_for("walk",age,side=self.side),age
        if self.state=="rub" and self.deadline-self.state_since>LENGTH["rub"]:
            if self.deadline-now<.45:
                age=2.7-(self.deadline-now)
            elif age>=2.15:
                age=.85+(age-2.15)%1.31
        return pose_for(self.state,age,side=self.side,distance=self.distance,
                        sway=self.swing,look=self.look_i,blink=now<self.blink_until,
                        sound=self.mon.audio_peak or 0.,follow=self.follow,
                        fall_asleep=self.sleep_pending),age

    def frame_pixmap(self,frame):
        levels=tuple(round(getattr(self,k)/2)*2 for k in ("mem","cpu","gpu"))
        if self._paint_stats!=levels:
            self._cache.clear()
            self._paint_stats=levels
        if frame not in self._cache:
            arr=recolor(self.atlas.frame(*frame),*levels)
            img=QImage(arr.data,self.atlas.cw,self.atlas.ch,arr.strides[0],QImage.Format_RGBA8888)
            self._cache[frame]=QPixmap.fromImage(img.copy())
            if len(self._cache)>36:
                self._cache.popitem(last=False)
        return self._cache[frame]

    def draw(self,p,now):
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        pose,t=self.pose(now)
        frame=self.frame_pixmap(pose.frame)
        tips=self.atlas.frame(*pose.frame).ear_tips
        op=list(self.reactions.opacity)
        cycles=list(self.reactions.cycles)
        if self.state in ("receive","send"):
            i=int(self.state=="send")
            end=1.62 if not i else 3.42
            op[i]=max(op[i],ease(t,0,.22)*(1-ease(t,end-.5,end)))
        p.save()
        if self.state=="peek" and self.peek_screen is not None:
            p.setClipRect(self.peek_screen.translated(self.zero-self.base))
        p.translate(self.center_x-96*self.scale,self.feet_y-193*self.scale)
        p.scale(self.scale,self.scale)
        if self.state=="writing":
            rect=quill.paint(p,QRectF(0,0,192,208),frame,t,self._paint_stats[0])
            p.translate(rect.topLeft())
            art.ripples(p,tips,op,cycles)
        else:
            art.paint(p,frame,pose,self.state,t,self._paint_stats[0],tips,op,cycles)
        p.restore()
        if (self.show_info=="always" or self.show_info=="hover" and self.hovering):
            self.draw_stats(p,pose)

    def draw_stats(self,p,pose):
        msg=f"CPU {self.cpu:.0f}%   GPU {self.gpu:.0f}%   内存 {self.mem:.0f}%"
        font=QFont("Microsoft YaHei UI")
        font.setPixelSize(11)
        p.setFont(font)
        while font.pixelSize()>8 and p.fontMetrics().horizontalAdvance(msg)+22>self.width():
            font.setPixelSize(font.pixelSize()-1)
            p.setFont(font)
        w=min(self.width()-4,p.fontMetrics().horizontalAdvance(msg)+18)
        g=self.peek_screen if self.peek_screen is not None else self.geometry_at(self.base)
        gx=self.base.x()-self.center_x
        cx=self.center_x+round(pose.x*self.scale)
        left=max(1,g.left()-gx+1)
        right=min(self.width()-w-1,g.right()-gx-w-1)
        x=round(_bounded(cx-w/2,left,right))
        y=max(1,round(self.feet_y-211*self.scale-25))
        if self.state in ("jump","pounce","music","send","receive","lift","drag","box"):
            y=max(1,round(self.feet_y-241*self.scale-26))
        box=QRect(x,y,w,21)
        path=QPainterPath()
        path.addRoundedRect(box,8,8)
        p.fillPath(path,QColor(30,30,31,215))
        p.setPen(QColor(245,245,245))
        p.drawText(box,Qt.AlignCenter,msg)

    def paintEvent(self,event):
        p=QPainter(self)
        try:
            self.draw(p,self.clock())
        finally:
            p.end()

    def mousePressEvent(self,e):
        if e.button()!=Qt.LeftButton:
            return
        self.pressing=True
        self.dragged=False
        self.press_pos=e.globalPosition().toPoint()
        pose,_=self.pose(self.clock())
        self.grab_offset=self.press_pos-self.base-QPoint(round(pose.x*self.scale),round(pose.y*self.scale))
        self.swing=self.swing_rate=0.
        self.strokes.reset()

    def mouseMoveEvent(self,e):
        if not self.pressing:
            return
        gp=e.globalPosition().toPoint()
        now=self.clock()
        if not self.dragged and (gp-self.press_pos).manhattanLength()>5:
            self.dragged=True
            self._state("drag",now)
            self.drag_last=now-.02
        if self.dragged:
            pt=self.clamp(gp-self.grab_offset+QPoint(0,round(15*self.scale)),self.geometry_at(gp))
            dt=max(.012,now-self.drag_last)
            dx=pt.x()-self.base.x()
            target=_bounded(dx/dt*.016,-19.,19.)
            self.swing+=.35*(target-self.swing)
            self.swing_rate=0.
            self.drag_last=now
            self.home=pt
            self.place(pt)
            self.update()

    def mouseReleaseEvent(self,e):
        if e.button()!=Qt.LeftButton or not self.pressing:
            return
        now=self.clock()
        self.pressing=False
        self.wave_sent=True
        self.wave_due=now+12
        self.next_play=now+1.
        if self.dragged:
            self.dragged=False
            self._state("land",now,LENGTH["land"])
            self.save_position()
        elif self.state=="sleep":
            self.wake_up()
        else:
            self.start_action("jump",now=now)
        self.next_action=now+random.uniform(7,12)

    def contextMenuEvent(self,e):
        from menu import build_menu
        menu=build_menu(self)
        menu.exec(e.globalPos())
        menu.deleteLater()


def phase01(x):
    return min(1.,max(0.,x))
