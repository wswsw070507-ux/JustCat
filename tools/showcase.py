"""Optional. Render four short scenes with the desktop painter and FFmpeg."""
from __future__ import annotations

import os
import sys
from pathlib import Path
import subprocess
import math

os.environ["QT_QPA_PLATFORM"]="offscreen"
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

from PySide6.QtCore import Qt, QRectF, QRect, QPoint, QPointF
from PySide6.QtGui import QFontDatabase,QImage,QPainter,QColor,QFont,QPen,QPainterPath
from PySide6.QtWidgets import QApplication

from art import shape
from justcat import load_atlas, Pet
from motion import key,gate,ease,LENGTH,LABELS
from verify import simulated, MemorySettings

W,H,FPS=1280,848,30
SCENES=[
    ("小剧场",5.3,("pounce","caught","receive","send")),
    ("和它玩",5.9,("rub","lift","doze","wake")),
    ("陪你工作",8.0,("music","fan","charge","writing")),
    ("偷偷摸摸",7.0,("box","fish","knead","peek")),
]
TINTS=("#e4efed","#f5eadf","#e8ebf5","#eee8f1")
INK="#242729"


def label(p,x,y,text,size,color=INK,heavy=False):
    family="Segoe UI" if text.isascii() else "Microsoft YaHei UI"
    font=QFont(family)
    font.setPixelSize(size)
    if heavy:
        font.setWeight(QFont.DemiBold)
    p.setFont(font)
    p.setPen(QColor(color))
    p.drawText(QPointF(x,y),text)


def cursor(p,label,t):
    p.save()
    if label=="pounce":
        a=gate(t,0,.13,1.78,2.08)
        x=key(t,(0,184),(.15,92),(.37,181),(.52,123),(.79,126),(1.23,210))
        y=key(t,(0,-154),(.35,-96),(.56,-125),(.8,-120),(1.25,-204))
    elif label=="caught":
        a=gate(t,.65,.92,2.45,2.92)
        x=key(t,(.59,230),(1.18,92),(1.55,113),(2.28,114),(3.,221))
        y=key(t,(.65,-210),(1.2,-83),(1.5,-111),(2.,-113),(3.,-162))
    elif label=="rub":
        a=gate(t,0,.24,2.2,2.72)
        x=36*math.sin(4.8*t)
        y=-148
    elif label=="lift":
        a=gate(t,0,.25,2.8,3.28)
        x=-2
        y=-162-15*gate(t,0,.3,2.61,2.98)
    else:
        p.restore()
        return
    p.setOpacity(a)
    p.translate(x,y)
    p.rotate(-13)
    shape(p,[(0,0),(2,26),(8,20),(13,31),(19,28),(14,18),(23,18)],"#377cc2","#ffffff",2.2)
    p.restore()


def demo(destination):
    app=QApplication.instance() or QApplication([])
    for file in ("msyh.ttc","msyhbd.ttc","segoeui.ttf","seguisb.ttf"):
        QFontDatabase.addApplicationFont(os.path.join(os.environ.get("WINDIR","C:/Windows"),"Fonts",file))
    atlas=load_atlas()
    cats=[]
    for i in range(4):
        m=simulated()
        m.mem=50
        m.cpu,m.gpu=43,49
        pet=Pet(atlas,m,cfg=MemorySettings(scale=1.,show_info="never"),clock=lambda:100.,timers=False)
        pet.home=QPoint(485,519)
        pet.place(pet.home)
        cats.append(pet)
    ff=subprocess.Popen(["ffmpeg","-hide_banner","-loglevel","error","-nostdin","-y",
                "-f","rawvideo","-pixel_format","bgra","-video_size",f"{W}x{H}",
                "-framerate",str(FPS),"-i","-","-pix_fmt","yuv420p","-c:v","libx264",
                "-threads","4","-crf","16","-preset","veryfast","-movflags","+faststart",str(destination)],stdin=subprocess.PIPE)
    frame=QImage(W,H,QImage.Format_ARGB32_Premultiplied)
    span=sum(a[1] for a in SCENES)
    done=0.
    try:
        for idx,(subtitle,length,actions) in enumerate(SCENES):
            for j,(name,pet) in enumerate(zip(actions,cats)):
                pet.idle(100.)
                pet.gpu=90. if name=="fan" else 49.
                pet.start_action(name,manual=True,now=100.,side=1)
                if name=="peek":
                    pet.peek_screen=QRect(0,0,775,800)
                    pet.side=-1
            for n in range(round(length*FPS)):
                t=n/FPS
                frame.fill(QColor("#f8f8f5"))
                p=QPainter(frame)
                p.setRenderHint(QPainter.Antialiasing)
                label(p,46,73,"Just Cat",47,heavy=True)
                label(p,238,72,"2.0",24,"#63716f",True)
                label(p,W-278,66,f"{idx+1:02} / 04",21,"#66736f")
                label(p,W-175,66,subtitle,24,INK,True)
                for j,(name,pet) in enumerate(zip(actions,cats)):
                    x=44+(j%2)*605
                    y=111+(j//2)*340
                    card=QRectF(x,y,587,320)
                    bg=QPainterPath()
                    bg.addRoundedRect(card,25,25)
                    p.fillPath(bg,QColor(TINTS[j]))
                    p.save()
                    p.setClipPath(bg)
                    label(p,x+25,y+43,LABELS[name],22,INK,True)
                    cx=x+294
                    cy=y+286
                    if name=="pounce":
                        cx-=40
                    elif name=="send":
                        cx-=32
                    elif name=="receive":
                        cx+=15
                    if name=="peek" and t<5.5:
                        pet._peek(100.+t,QPoint(0,0))
                    if t>=LENGTH[name] and pet.state!= "idle":
                        pet._finish(100.+t)
                    if name in ("peek","pounce"):
                        cx+=pet.base.x()-485
                    if name=="lift":
                        cx+=17*math.sin(6.2*t)*gate(t,.15,.61,2.2,2.95)
                    pet.reactions.cycles=[(t*.82)%1,(t*.94)%1]
                    pet.mon.audio_peak=.12+.1*math.sin(11*t)
                    p.save()
                    p.translate(cx,cy)
                    p.scale(1.06,1.06)
                    p.save()
                    p.translate(-pet.center_x,-pet.feet_y)
                    pet.draw(p,100.+t)
                    p.restore()
                    cursor(p,name,t)
                    p.restore()
                    p.restore()
                p.fillRect(QRectF(44,H-24,W-88,3),QColor("#e5e7e4"))
                p.fillRect(QRectF(44,H-24,(W-88)*(done+t)/span,3),QColor("#587d79"))
                p.end()
                ff.stdin.write(frame.constBits())
            done+=length
            print("Rendered",subtitle,flush=True)
    finally:
        ff.stdin.close()
        if ff.wait():
            raise RuntimeError("FFmpeg export failed")
    for pet in cats:
        pet.close()


if __name__=="__main__":
    demo(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/"JustCat-2.0-preview.mp4")
