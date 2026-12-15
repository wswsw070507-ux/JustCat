"""Limits and hysteresis for automatic reactions. Times are monotonic seconds."""
from __future__ import annotations

import math
import random
from datetime import date

from motion import GESTURES


class Reactions:
    # Cooldowns between two matching reactions. Never queue stale system events.
    LIMITS = {"charge": 30, "fan": 150, "music": 180, "receive": 240, "send": 240,
              "busy": 55, "dizzy": 140}

    def __init__(self, now, mon):
        self.since = {}
        self.cooldown = {}
        self.earliest = now + 4
        self.plugged = mon.plugged
        self.charge_by = 0.
        self.amount = [0., 0.]
        self.last_sample = now
        self.low_since = None
        self.last_large = ""
        self.small = []
        self.last_small = ""
        self.cycles = [0., .3]
        self.opacity = [0., 0.]
        self.velocity = [.72, .72]

    def sample(self, now, mon, cpu, gpu, mem, music_allowed):
        dt = min(2., max(0., now-self.last_sample))
        self.last_sample = now
        if cpu < 20 and gpu < 15 and not (music_allowed and mon.audio_seconds >= 3):
            if self.low_since is None:
                self.low_since = now
        else:
            self.low_since = None
        if mon.plugged is True and self.plugged is False:
            self.charge_by = now+18
        if mon.plugged is not None:
            self.plugged = mon.plugged
        if mon.plugged is False:
            self.charge_by = 0
        flags = {"fan": gpu>=80, "busy": cpu>=80, "dizzy": mem>=90,
                 "music": music_allowed and mon.audio_seconds>=5}
        for i, action in enumerate(("receive","send")):
            active = bool(mon.network_active[i])
            flags[action] = active
            self.amount[i] = self.amount[i]+dt*mon.network_rates[i] if active else 0
        for name, active in flags.items():
            if active:
                self.since.setdefault(name, now)
            else:
                self.since.pop(name, None)

    def next(self, now):
        if self.charge_by > now and now >= self.cooldown.get("charge", 0):
            return "charge"
        if now < self.earliest:
            return None
        for name, wait in (("fan",8), ("receive",7), ("send",7), ("music",0),
                           ("dizzy",6), ("busy",7)):
            if (name in self.since and now-self.since[name]>=wait
                    and now>=self.cooldown.get(name,0)):
                if name in ("receive","send"):
                    i = int(name=="send")
                    if self.amount[i]<6*1024**2:
                        continue
                return name
        return None

    def record(self, name, now):
        if name in self.LIMITS:
            self.cooldown[name] = now+self.LIMITS[name]
            self.earliest = now+18
        if name == "charge":
            self.charge_by = 0

    def wave(self, dt, mon):
        """Smooth changes in speed without resetting phase or reversing an ear."""
        for i,(rate,active) in enumerate(zip(mon.network_rates,mon.network_active)):
            self.opacity[i] = (min(1., self.opacity[i]+dt/.26) if active else
                               max(0., self.opacity[i]-dt/.46))
            target = min(2.05, .47+.205*math.log2(1+max(0.,rate)/262144))
            self.velocity[i] += (target-self.velocity[i]) * (1-math.exp(-dt*3.6))
            self.cycles[i] = (self.cycles[i]+self.velocity[i]*dt)%1.

    def gesture(self):
        if not self.small:
            self.small = list(GESTURES)
            random.shuffle(self.small)
            if self.small[-1] == self.last_small:
                self.small[0],self.small[-1] = self.small[-1],self.small[0]
        self.last_small = self.small.pop()
        return self.last_small

    def ordinary(self, roam):
        actions=["review","writing","waiting","knead","doze","jump","wave","knead"]
        if roam:
            actions.extend(["walk","walk"])
        self.last_large=random.choice([a for a in actions if a!=self.last_large])
        return self.last_large


class Surprises:
    """One or two spontaneous surprises per local day. Manual previews are free."""
    def __init__(self, now, cfg):
        self.cfg=cfg
        self.day=""
        self.refresh(now)

    def refresh(self, now):
        day=date.today().isoformat()
        if day == self.day:
            return
        self.day=day
        if self.cfg.value("surprise_day") != day:
            self.cfg.setValue("surprise_day",day)
            self.cfg.setValue("surprise_count",0)
            self.cfg.setValue("surprise_limit",random.randint(1,2))
        self.count=int(self.cfg.value("surprise_count",0))
        self.limit=int(self.cfg.value("surprise_limit",1))
        self.due=now+random.uniform(360,1320)

    def choose(self,now,roam):
        self.refresh(now)
        if now<self.due or self.count>=self.limit:
            return None
        last=self.cfg.value("surprise_last","")
        options=["box","fish"]+(["peek"] if roam else [])
        action=random.choice([item for item in options if item!=last])
        self.count+=1
        self.cfg.setValue("surprise_count",self.count)
        self.cfg.setValue("surprise_last",action)
        self.due=now+random.uniform(2700,5400)
        return action
