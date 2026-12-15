"""Timeline poses for Just Cat. Times are seconds, positions are atlas pixels."""
from __future__ import annotations

from dataclasses import dataclass
from math import pi, sin

# Each action starts and ends on an existing pose or has its own landing.
GESTURES = {
    "idle-head-tilt": ("歪头", .110, 9),
    "idle-tail-flick": ("甩尾", .085, 9),
    "idle-ear-twitch": ("抖耳朵", .065, 11),
    "idle-sniff": ("嗅一嗅", .082, 11),
    "idle-wash": ("洗脸", .091, 15),
    "idle-stretch": ("伸懒腰", .106, 19),
}
LABELS = {
    "rub": "摸摸头", "pounce": "扑空装酷", "caught": "摸鱼被抓",
    "receive": "左耳收信", "send": "放纸飞机", "knead": "踩奶",
    "doze": "打瞌睡", "wake": "睡醒伸腰", "box": "钻纸箱",
    "fish": "偷吃小鱼", "charge": "抱电池", "music": "戴耳机听歌",
    "fan": "扇风散热", "peek": "屏幕边缘偷看", "lift": "被拎起来",
    "wave": "挥爪", "jump": "跳跃", "walk": "跑一段", "review": "看文件",
    "writing": "羽毛笔写字", "waiting": "等待", "busy": "埋头干活",
    "dizzy": "晕乎乎", "sleep": "睡一会",
    **{key: item[0] for key, item in GESTURES.items()},
}
CLIPS = {
    "wave": ("waving", .133, 4, 2),
    "review": ("review", .22, 6, 2),
    "waiting": ("waiting", .20, 6, 2),
    "busy": ("running", .16, 6, 3),
    "dizzy": ("failed", .17, 8, 1),
    **{key: (key, tick, length, 1) for key, (_, tick, length) in GESTURES.items()},
}
LENGTH = {
    **{key: tick*n*repeats for key, (_, tick, n, repeats) in CLIPS.items()},
    "jump": .68, "land": .34, "lift": 3.3, "doze": 3.65, "wake": 5.42,
    "pounce": 4.22, "rub": 2.7, "caught": 4.65, "receive": 4.8,
    "send": 4.5, "knead": 5.45, "box": 6.6, "fish": 4.74,
    "charge": 3.82, "music": 7.6, "fan": 5.4, "peek": 5.5,
    "writing": 6.2,
}


def phase(t, start, end):
    return max(0., min(1., (t-start)/(end-start)))


def ease(t, start=0., end=1.):
    u = phase(t, start, end)
    return u*u*(3-2*u)


def gate(t, a, b, c, d):
    return ease(t, a, b) * (1-ease(t, c, d))


def key(t, *points):
    for (ta, a), (tb, b) in zip(points, points[1:]):
        if t <= tb:
            return a+(b-a)*ease(t, ta, tb)
    return points[-1][1]


def arc(t, start, end):
    u = phase(t, start, end)
    return 4*u*(1-u)


@dataclass(slots=True)
class Pose:
    row: str = "idle"
    i: int = 0
    x: float = 0.
    y: float = 0.
    tilt: float = 0.
    # For independently animated paws and head.
    rig: str = ""

    @property
    def frame(self):
        return self.row, self.i


def gaze(i, direction=1, x=0.):
    return Pose("look", round(i*direction) % 16, x)


def sleep_pose(t):
    if t < 1.8:
        return Pose("sleep", round(23*phase(t, 0, 1.8)))
    return Pose("sleep", 24+int(((t-1.8)/3.6 % 1)*16))


def pounce(t, side, distance):
    x = side*distance*phase(t, .75, 1.27)
    if t < .51:
        return gaze(key(t, (0, 5), (.23, 3), (.48, 4)), side)
    if t < .75:
        return Pose("jumping", 1)
    if t < 1.27:
        return Pose("jumping", 2 if t < 1.05 else 3, x, -32*arc(t, .75, 1.27))
    if t < 1.45:
        return Pose("jumping", 1, x)
    if t < 1.82:
        return gaze(3, side, x)
    if t < 2.1:
        return Pose("waiting", 1, x)
    if t < 2.48:
        return gaze(key(t, (2.1, 8), (2.29, 12)), side, x)
    if t < 4.02:
        return Pose("idle-wash", min(14, int((t-2.48)/.10)), x)
    return Pose(x=x)


def caught(t):
    if t < 1.18:
        return Pose("sleep", 24+int(t*10)%16)
    if t < 1.66:
        return Pose("sleep", round(23*(1-ease(t, 1.18, 1.66))))
    if t < 2.08:
        return Pose("waiting", 1, y=-13*arc(t, 1.66, 1.94))
    if t < 2.23:
        return Pose("waiting", 0)
    if t < 3.4:
        return Pose("running", (0,1,3,1,2,0)[min(5, int((t-2.23)/.195))])
    if t < 3.9:
        return Pose("review", 0)
    return Pose("running", 3 if t < 4.06 else 2)


def letter(t):
    if t < .74:
        return Pose("idle-ear-twitch", min(10, int(t/.067)))
    if t < 1.64:
        return gaze(key(t, (.74, 10), (.95, 13), (1.32, 14), (1.64, 12)))
    if t < 2.25:
        return Pose("waving", int((t-1.64)/.16)%4)
    if t < 2.52:
        return Pose("waiting", 0)
    if t < 3.84:
        return Pose("running", (0,1,2,3,0,1,0)[min(6, int((t-2.52)/.19))])
    return Pose("idle-head-tilt", min(8, int((t-3.84)/.105)))


def airplane(t):
    if t < 1.15:
        return Pose("running", (0,1,2,1,3,2)[min(5, int(t/.195))])
    if t < 1.73:
        return Pose("waiting", 0)
    if t < 1.89:
        return Pose("jumping", 1)
    if t < 2.34:
        return Pose("jumping", 2 if t < 2.14 else 3, y=-12*arc(t, 1.89, 2.34))
    if t < 2.48:
        return Pose("jumping", 1)
    if t < 4.2:
        return gaze(key(t, (2.48, 5), (2.69, 4), (3.02, 3), (3.44, 2), (3.9, 2), (4.2, 7)))
    return Pose()


def pose_for(state, t, *, side=1, distance=78., sway=0., look=8, blink=False,
             sound=0., follow=0., fall_asleep=False):
    t = max(0., t)
    if state == "idle":
        resting = (0,1,3,4,5,4,3,1)
        return Pose("idle", 2 if blink else resting[int(t/.46)%len(resting)])
    if state == "look":
        return gaze(look)
    if state in CLIPS:
        row, tick, n, _ = CLIPS[state]
        return Pose(row, int(t/tick)%n)
    if state == "walk":
        return Pose("running-right" if side > 0 else "running-left", int(t/.091)%8)
    if state == "jump":
        i = 0 if t < .045 else 1 if t < .17 else 2 if t < .39 else 3 if t < .53 else 1 if t < .61 else 4
        return Pose("jumping", i, y=-28*arc(t, .17, .53))
    if state == "land":
        return Pose("jumping", 1 if t < .115 else 4, y=-4*arc(t, .115, .315))
    if state in ("lift", "drag"):
        if state == "lift" and t > 2.98:
            return pose_for("land", t-2.98)
        angle = sway if state == "drag" else 16*sin(6.2*t)*gate(t, 0, .25, 1.94, 2.95)
        lift = 1 if state == "drag" else gate(t, 0, .3, 2.61, 2.98)
        return Pose("idle", 2 if 1.8 < t%4.1 < 1.96 else 0,
                    y=-15*lift, tilt=angle, rig="lift")
    if state == "rub":
        w = gate(t, 0,.28,2.28,2.7)
        lean = (.6*follow+.4*sin(4.8*t)) if follow else sin(4.8*t)
        return Pose("idle", 2 if .12<t<2.49 else 0, 7*w*lean, -3*w, -10*w*lean, "head")
    if state == "pounce":
        return pounce(t, side, distance)
    if state == "sleep":
        return sleep_pose(t)
    if state == "doze":
        nod = key(t,(0,0),(.92,.77),(1.07,.09),(1.45,0),(2.62,1),
                  (2.74,1),(2.93,.12),(3.16,0),(3.65,.33 if fall_asleep else 0))
        return Pose("idle", 2 if nod>.4 else 0, -4*nod, 16*nod, -9*nod, "head")
    if state == "wake":
        if t < .97:
            return Pose("sleep", round(23*(1-ease(t,0,.97))))
        if t < 2.07:
            return Pose("idle-wash", min(14, int((t-.97)/.074)))
        if t < 3.34:
            u = gate(t, 2.07,2.47,2.9,3.34)
            return Pose("idle", 2 if u>.28 else 0, y=-6*u, tilt=5*u, rig="head")
        return Pose("idle-stretch", min(18, int((t-3.34)/.11)))
    if state == "caught":
        return caught(t)
    if state == "receive":
        return letter(t)
    if state == "send":
        return airplane(t)
    if state == "knead":
        k = gate(t, 0,.42,4.93,5.45)
        return Pose("idle", 2 if .74<t<4.95 else 0, 2.3*k*sin(6.4*t),
                    k*(12+2*sin(12.8*t)), k*3.5*sin(6.4*t), "knead")
    if state == "music":
        k = gate(t, 0,.48,7.02,7.59)
        beat = sin(2*pi*1.86*t)
        amp = k*(.73+.55*min(1., sound*3))
        return Pose("idle", 2 if .9<t<6.9 and not 3.4<t<3.81 else 0,
                    3.3*amp*sin(pi*1.86*t), (4.1*beat+1)*amp, 6*amp*sin(pi*1.86*t), "head")
    if state == "box":
        y = key(t,(0,0),(.5,0),(.77,-25),(1.19,75),(1.51,55),
                (2.23,55),(2.66,103),(3.21,96),(3.68,14),(4.9,14),
                (5.24,99),(5.8,-21),(6.17,0),(6.6,0))
        if 1.51<t<5.24:
            direction=key(t,(1.51,8),(1.91,12),(2.4,12),(3.5,6),(3.94,4),(4.5,4),(5.2,8))
            return Pose("look",round(direction),y=y)
        if .54<t<1.06 or 5.59<t<6.17:
            return Pose("jumping",2 if y<0 else 3,y=y)
        return Pose(y=y)
    if state == "fish":
        return Pose("idle",2 if 2.0<t<3.76 else 0,y=3.5*sin(t*14)*gate(t,1.4,1.7,3.2,3.45),rig="snack")
    if state == "charge":
        return Pose("idle",2 if 1.4<t<2.9 else 0, tilt=4*gate(t,.6,1.2,2.6,3.3),rig="hug")
    if state == "fan":
        return Pose("idle",2 if .9<t<2.08 or 3.22<t<4.05 else 0,
                    tilt=4*sin(t*3)*gate(t,0,.5,4.85,5.4),rig="fan")
    if state == "peek":
        return gaze(key(t,(0,5),(1,4),(2.2,4),(2.57,6),(3.4,6),(3.81,3),(4.91,3),(5.5,5)),side)
    return Pose()


class Strokes:
    """Recognise deliberate horizontal reversals in one zone, without global hooks."""
    def __init__(self):
        self.reset()

    def reset(self):
        self.zone = ""
        self.extreme = 0
        self.sign = 0
        self.turns = 0
        self.last = self.start = -1e9

    def feed(self, zone, x, now, span):
        if not zone:
            self.reset()
            return False
        if self.zone != zone or now-self.last>.55 or now-self.start>1.8:
            self.reset()
            self.zone, self.extreme, self.last, self.start = zone, x, now, now
            return False
        dx = x-self.extreme
        self.last = now
        if self.sign*dx > 0:
            self.extreme = x
        elif abs(dx) >= span:
            if self.sign:
                self.turns += 1
            self.sign = 1 if dx > 0 else -1
            self.extreme = x
        if self.turns >= 2 and now-self.start >= .15:
            self.reset()
            return True
        return False
