"""Hand-drawn overlays in the original 192 x 208 coordinate system."""
from __future__ import annotations

from math import atan2, degrees, pi, sin
from PySide6.QtCore import QPointF as Pt, QRectF as Rect, Qt
from PySide6.QtGui import QColor, QPainterPath as Path, QPen

from motion import arc, ease, gate, key, phase
from sprites import tone

INK = "#111115"
PAPER = "#fff9e9"
BLUE = "#92c9ea"
NAVY = "#344969"
PEACH = "#ffaaa3"


def color(c):
    return c if isinstance(c, QColor) else QColor(c)


def pen(c=INK, width=3.4):
    return QPen(color(c), width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)


def line(p, points, ink=INK, w=3):
    p.setPen(pen(ink, w))
    p.setBrush(Qt.NoBrush)
    p.drawPolyline([Pt(*pt) for pt in points])


def shape(p, points, fill, ink=INK, w=3):
    p.setBrush(color(fill))
    p.setPen(pen(ink, w) if ink and w else Qt.NoPen)
    p.drawPolygon([Pt(*pt) for pt in points])


def oval(p, x, y, rx, ry, fill, ink=INK, w=3):
    p.setBrush(color(fill))
    p.setPen(pen(ink,w) if ink and w else Qt.NoPen)
    p.drawEllipse(Pt(x,y),rx,ry)


def rect(p, x,y,w,h,r,fill,ink=INK,stroke=3):
    p.setBrush(color(fill))
    p.setPen(pen(ink,stroke) if ink and stroke else Qt.NoPen)
    p.drawRoundedRect(Rect(x,y,w,h),r,r)


def fur(mem):
    factor,lift=tone(mem)
    return QColor(*(round(c*factor+(235-c)*lift) for c in (154,152,151)))


def paw(p,x,y,coat,r=10):
    oval(p,x,y,r,r*.92,coat,INK,3.8)


def attention(p,x,y,a,sign=1):
    if a<=.01:
        return
    p.save()
    p.setOpacity(a)
    p.translate(x,y)
    p.scale(sign,1)
    for u,v in ((3,-13),(11,-8),(12,3)):
        pts=[(.55*u,.55*v),(u*(1.45-.24*a),v*(1.45-.24*a))]
        line(p,pts,PAPER,5.7)
        line(p,pts,NAVY,3.1)
    p.restore()


def _mouth(p,t):
    k=gate(t,2.13,2.51,2.89,3.28)
    if k>.12:
        oval(p,95,122,8*k,9*k,"#4b2938",INK,2.2)
        oval(p,95,122+4*k,5.3*k,2.7*k,PEACH,None)


def _head_clip():
    outline=Path(Pt(0,0))
    outline.lineTo(192,0)
    outline.lineTo(192,135)
    outline.lineTo(141,135)
    outline.cubicTo(124,144,68,144,49,135)
    outline.lineTo(0,135)
    outline.closeSubpath()
    return outline


HEAD = _head_clip()


def _body(p,coat,t,pose):
    # Separate forelimbs keep the contact point fixed as the head moves.
    rig=pose.rig
    if rig=="lift":
        p.save()
        p.translate(96,110+pose.y)
        p.rotate(pose.tilt)
        p.translate(-96,-110)
        for side in (-1,1):
            x=96+side*22
            tip=Pt(x+side*7+3*sin(5.5*t),172+side*3*sin(t*6))
            for stroke,w in ((INK,20),(coat,12)):
                p.setPen(pen(stroke,w))
                p.drawLine(Pt(x,137),tip)
        for side in (-1,1):
            x=96+side*12
            toe_x=x+side*3+5*sin(t*5.5+side)
            line(p,[(x,163),(toe_x,192+side*3*sin(t*4))],INK,25)
            line(p,[(x,163),(toe_x,192+side*3*sin(t*4))],coat,17)
        rect(p,74,110,44,69,20,coat,INK,4)
        rect(p,76,144,40,32,15,coat,None)
        p.restore()
        return
    if rig=="knead":
        k=gate(t,0,.42,4.93,5.45)
        rect(p,65-5*k,119,61+10*k,68,21,coat,INK,4)
        for side in (-1,1):
            oval(p,96+side*(17+12*k),181,13,10,coat,INK,4)
        rect(p,70,149,52,32,10,coat,None)
        return
    path=Path(Pt(67,118))
    path.lineTo(125,118)
    path.lineTo(125,174)
    path.cubicTo(125,190,121,191,109,191)
    path.cubicTo(98,191,100,181,95,181)
    path.cubicTo(90,181,92,191,82,191)
    path.cubicTo(68,191,66,187,66,174)
    path.closeSubpath()
    p.fillPath(path,coat)
    p.strokePath(path,pen(INK,4.2))
    for side in (-1,1):
        if rig in ("hug","snack") or (rig=="fan" and side>0):
            continue
        x=96+side*22
        pts=[(x,139),(x+side*12,151)]
        line(p,pts,INK,20)
        line(p,pts,coat,12.5)


def _knead(p,coat,t):
    k=gate(t,0,.42,4.93,5.45)
    for side in (-1,1):
        u=(1+side*sin(6.4*t))/2
        x=96+side*(35-21*k)
        y=152+k*(32-13*u)
        arm=[(96+side*20,145),(x,y-3)]
        line(p,arm,INK,23)
        line(p,arm,coat,15)
        oval(p,x,y,10.6+2.3*k*(1-u),9.1-1.6*k*(1-u),coat,INK,3.8)


def _phones(p,t):
    k=gate(t,.02,.47,7.03,7.56)
    if k<=.005:
        return
    p.save()
    p.setOpacity(k)
    p.translate(0,-14*(1-k))
    bow=Path(Pt(28,96))
    bow.cubicTo(21,-7,170,-7,163,96)
    for shade,w in ((INK,12),("#566782",6)):
        p.strokePath(bow,pen(shade,w))
    for side in (-1,1):
        p.save()
        p.translate(96+side*66,98)
        p.rotate(-side*9)
        rect(p,-10,-23,20,45,8,"#414559",INK,3.8)
        rect(p,side*7-5,-15,10,29,4,BLUE,NAVY,2.5)
        line(p,[(side*7,-6),(side*7,1)],PAPER,2.5)
        p.restore()
    p.restore()


def _notes(p,t):
    for offset,side in ((0,1),(.87,-1)):
        if t<.55+offset:
            continue
        u=((t-.55-offset)/1.93)%1
        p.save()
        p.setOpacity(sin(pi*u)*gate(t,.55,.7,6.8,7.3))
        p.translate(96+side*(85+10*sin(pi*u)),91-u*69)
        p.rotate(side*12*sin(4*u))
        for c,w in ((PAPER,6),(NAVY,3.1)):
            line(p,[(0,0),(0,-16),(10,-13)],c,w)
        oval(p,-4,0,6,4,NAVY,PAPER,1.5)
        p.restore()


def _fan(p,t,coat):
    k=gate(t,0,.45,5,5.4)
    p.save()
    p.translate(128+12*k,151+4*sin(11*t)*k)
    p.rotate(85*(1-k)+k*(13+25*sin(11*t)))
    if k>.02:
        p.save()
        p.setOpacity(k)
        line(p,[(0,4),(0,-35)],INK,8)
        line(p,[(0,4),(0,-35)],"#cc9467",3)
        oval(p,0,-45,24,25,"#b5e2e4",INK,3.3)
        for dx in (-13,0,13):
            line(p,[(0,-24),(dx,-53)],"#5e9ca5",1.9)
        p.restore()
    p.restore()
    line(p,[(119,147),(128+12*k,151+4*sin(11*t)*k)],INK,19)
    line(p,[(119,147),(128+12*k,151+4*sin(11*t)*k)],coat,12)
    paw(p,128+12*k,151+4*sin(11*t)*k,coat)
    if k>.7:
        s=(t*1.73)%1
        p.save()
        p.setOpacity(sin(s*pi)*.85)
        p.translate(3-20*s,-3*s)
        for y in (79,88):
            streak=Path(Pt(161,y))
            streak.quadTo(151,y+3,141,y-3)
            p.strokePath(streak,pen("#e5faff",2.8))
        p.restore()


def _charge(p,t,coat):
    u=gate(t,.04,.48,3.22,3.76)
    p.save()
    p.translate(96,158+12*(1-u)-3*sin(4*t)*u)
    p.rotate(-4*sin(2*t)*u)
    if u>.01:
        p.save()
        p.setOpacity(u)
        rect(p,26,-6,8,13,3,NAVY,INK,2.8)
        rect(p,-31,-17,60,34,6,"#faf9ea",INK,3.4)
        rect(p,-26,-12,4+46*ease(t,.47,2.43),24,3,"#65cb9b",None)
        shape(p,[(2,-13),(-8,1),(-1,1),(-3,13),(9,-2),(2,-2)],PAPER,"#366b52",1.75)
        p.restore()
    for side in (-1,1):
        paw(p,side*(33-6*u),-2,coat,10.2)
    p.restore()
    attention(p,137,129,arc(t,2.3,2.96))


def _fish(p,t,coat):
    k=gate(t,.10,.56,3.03,3.56)
    bite=gate(t,.63,1.47,2.93,3.45)
    p.save()
    p.translate(96+6*sin(3*t)*bite,158-28*bite+2*sin(t*14))
    p.rotate(12*sin(t*5)*k)
    if k>.03:
        p.save()
        p.setOpacity(k)
        p.scale(k,k)
        shape(p,[(13,0),(33,-14),(29,1),(33,14)],"#e78e48",INK,2.7)
        oval(p,-3,0,24,12,"#ffbb74",INK,3)
        oval(p,-16,-2,2.6,2.6,INK,None)
        for x in (-3,6):
            line(p,[(x+2,-6),(x-1,0),(x+2,6)],"#b56d47",2.2)
        p.restore()
    for side in (-1,1):
        paw(p,side*(33-12*k),4,coat)
    p.restore()
    lick=gate(t,3.48,3.76,3.92,4.19)
    if lick:
        oval(p,99,120+3*lick,4.3*lick,5.4*lick,PEACH,INK,1.5)
    for j in range(4):
        u=phase(t,1.8+j*.36,2.4+j*.36)
        if 0<u<1:
            oval(p,96+(-1)**j*(17+19*u),126+40*u*u,2.5,2.6,"#fab261",INK,1.1)


def _carton(p,t,front):
    k=gate(t,0,.52,5.97,6.56)
    if k < .001:
        return
    p.save()
    p.translate(96,193)
    p.scale(.74+.26*k,k)
    p.translate(-96,-193)
    if front:
        shape(p,[(24,123),(168,123),(161,192),(31,192)],"#d9a673",INK,4)
        shape(p,[(25,124),(167,124),(179,145),(14,145)],"#f3ca96",INK,3.6)
        rect(p,84,147,23,43,1,"#e9c08f",None)
        rect(p,122,157,23,18,2,PAPER,"#73502e",1.4)
        line(p,[(126,163),(141,163)],"#73502e",2)
        line(p,[(126,169),(135,169)],"#73502e",2)
        line(p,[(45,177),(45,159),(40,165),(45,159),(50,165)],"#795235",2.4)
    else:
        shape(p,[(24,124),(38,98),(154,98),(168,124)],"#956645",INK,3.6)
        shape(p,[(38,98),(23,124),(1,109),(16,88)],"#e9bb8d",INK,3.4)
        shape(p,[(154,98),(169,124),(191,109),(176,88)],"#e9bb8d",INK,3.4)
    p.restore()


def _heart(p,x,y,u):
    if not 0<u<1:
        return
    p.save()
    p.translate(x+5*sin(u*4),y-29*u)
    p.setOpacity(sin(pi*u))
    h=Path(Pt(0,7))
    h.cubicTo(-20,-4,-7,-16,0,-6)
    h.cubicTo(7,-16,20,-4,0,7)
    p.fillPath(h,QColor(PEACH))
    p.strokePath(h,pen("#713c49",2.1))
    p.restore()


def _envelope(p,t):
    if not .89<t<2.57:
        return
    d=phase(t,.89,1.87)
    u=ease(t,2.06,2.51)
    x=(-65+96*d)*(1-u)+95*u
    y=(-11+142*d*d)*(1-u)+148*u-11*sin(pi*u)
    s=(.32+.68*ease(d))*(1-ease(t,2.43,2.57))
    p.save()
    p.translate(x,y)
    p.rotate(-11+16*sin(2*pi*d))
    p.scale(s,s)
    rect(p,-20,-14,40,28,3,"#e9f6ff",NAVY,2.8)
    line(p,[(-18,-11),(0,2),(18,-11)],NAVY,2.4)
    oval(p,0,2,3.4,3.4,"#559bde",None)
    p.restore()
    attention(p,6,136,arc(t,1.86,2.13),-1)


def _plane(p,t):
    if not 1.15<=t<3.67:
        return
    u=phase(t,1.99,3.67)
    def point(q):
        return Pt(143+157*q,111-103*q-21*sin(2.6*pi*q)-35*q*q)
    if t<1.99:
        x=key(t,(1.15,96),(1.71,105),(1.89,108),(1.99,143))
        y=key(t,(1.15,157),(1.63,154),(1.89,169),(1.99,111))
        angle=-17-27*ease(t,1.84,1.99)
    else:
        here=point(u)
        x,y=here.x(),here.y()
        direction=point(u+.005)-here
        angle=degrees(atan2(direction.y(),direction.x()))
        p.save()
        p.setOpacity(.8*(1-ease(u,.66,1)))
        q=max(0,u-.44)
        while q<u-.12:
            p.setPen(pen("#68a4d6",2))
            p.drawLine(point(q),point(q+.027))
            q+=.055
        p.restore()
    s=(.76+.24*ease(t,1.15,1.39))*(1-.41*u)
    p.save()
    p.translate(x,y)
    p.rotate(angle)
    p.scale(s,s)
    p.setOpacity(1-ease(u,.81,.99))
    shape(p,[(-25,-16),(30,0),(-24,15),(-16,2)],"#eef8ff",NAVY,2.4)
    shape(p,[(-16,2),(30,0),(-10,8),(-14,15)],BLUE,NAVY,1.9)
    p.restore()


def _zzz(p,t,a):
    for delay in (0.,.53):
        if t<delay:
            continue
        k=((t-delay)%3.8)/2
        if k>=1:
            continue
        p.save()
        p.setOpacity(sin(pi*k)*a)
        p.translate(108+27*k,85-35*k)
        p.rotate(-9-4*sin(k*pi))
        p.scale(.87+k*.42,.87+k*.42)
        points=[(0,0),(9,0),(0,10),(9,10)]
        line(p,points,PAPER,4.9)
        line(p,points,NAVY,2.3)
        p.restore()


def ripples(p, tips, opacity, cycles):
    if not tips:
        return
    for ear, ((x,y),amount) in enumerate(zip(tips,opacity)):
        if amount<.01:
            continue
        p.save()
        p.translate(x,y)
        p.rotate(-135 if ear==0 else -45)
        for i in range(3):
            progress=(cycles[ear]+i/3)%1
            q=1-progress if ear==0 else progress
            d=17+21*q
            h=5.8+1.6*q
            fade=min(1.,progress*6,(1-progress)*6)
            path=Path(Pt(d,-h))
            path.quadTo(d+5,0,d,h)
            p.strokePath(path,pen(QColor(138,158,183,round(150*amount*fade)),1.85))
        p.restore()


def paint(p, frame, pose, name, t, memory, tips, opacity, cycles):
    """Layer limbs, head and props; use the same transform for ears and waves."""
    coat=fur(memory)
    if name=="box":
        _carton(p,t,False)
    if pose.rig:
        _body(p,coat,t,pose)
    if name=="pounce":
        x=pose.x+96
        oval(p,x,192,40-12*arc(t,.75,1.27),3.8,QColor(50,57,80,40),None)
    p.save()
    if name=="box" and .93<t<5.85:
        p.setClipRect(Rect(-82,-78,362,206),Qt.IntersectClip)
    if pose.rig=="lift":
        p.translate(96,30+pose.y)
        p.rotate(pose.tilt*.27)
        p.translate(-96,-30)
    else:
        p.translate(pose.x,pose.y)
        if pose.tilt:
            p.translate(96,131)
            p.rotate(pose.tilt)
            p.translate(-96,-131)
    p.save()
    if pose.rig:
        p.setClipPath(HEAD,Qt.IntersectClip)
    p.drawPixmap(0,0,frame)
    p.restore()
    if name=="music":
        _phones(p,t)
    if name=="wake":
        _mouth(p,t)
    ripples(p,tips,opacity,cycles)
    p.restore()
    if name=="box":
        _carton(p,t,True)
        if 1.22<t<5.5:
            for x in (53,139):
                paw(p,x,125+2*sin(4*t+x),coat,9)
    elif name=="fan":
        _fan(p,t,coat)
    elif name=="music":
        _notes(p,t)
    elif name=="fish":
        _fish(p,t,coat)
    elif name=="charge":
        _charge(p,t,coat)
    elif name=="knead":
        _knead(p,coat,t)
    elif name=="rub":
        _heart(p,158,54,phase(t,.24,1.41))
        _heart(p,43,49,phase(t,1.02,2.38))
    elif name=="receive":
        _envelope(p,t)
    elif name=="send":
        _plane(p,t)
    elif name=="caught":
        _zzz(p,t+.3,1-ease(t,.97,1.16))
        attention(p,157,32,arc(t,1.56,2.14))
    elif name=="sleep":
        _zzz(p,t-2.25,1)
    elif name=="doze":
        attention(p,157,35,max(arc(t,.94,1.32),arc(t,2.76,3.14)))
    elif name=="pounce":
        for sign in (-1,1):
            attention(p,pose.x+96+sign*49,169,arc(t,1.27,1.58),sign)
