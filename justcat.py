"""Just 猫 · 2.0 — Windows desktop companion."""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

from PySide6.QtCore import QLockFile
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMessageBox, QMenu, QSystemTrayIcon

from desktop_pet import Pet
from menu import build_menu
from monitor import Monitor
from motion import GESTURES
from sprites import Atlas

ASSETS = Path(getattr(sys,"_MEIPASS",Path(__file__).resolve().parent))/"assets"


def load_atlas():
    atlas=Atlas(str(ASSETS/"just-cat-v2.png"),str(ASSETS/"pet_request.json"))
    atlas.add_strip("sleep",str(ASSETS/"sleep-pose.png"))
    for name in GESTURES:
        atlas.add_strip(name,str(ASSETS/(name+".png")))
    return atlas


def main():
    check="--self-test" in sys.argv
    if check:
        os.environ["QT_QPA_PLATFORM"]="offscreen"
    app=QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    if check:
        from verify import smoke
        return smoke(load_atlas())
    lock=QLockFile(os.path.join(os.environ.get("TEMP") or tempfile.gettempdir(),"justcat.lock"))
    if not lock.tryLock(150):
        QMessageBox.information(None,"Just 猫 2.0","已有一只 Just 猫在运行。请在它的右键菜单中选择「退出」，再打开新版。")
        return 0
    atlas=load_atlas()
    mon=Monitor()
    pet=Pet(atlas,mon)
    icon=QIcon(str(ASSETS/"icon.ico"))
    app.setWindowIcon(icon)
    tray=QSystemTrayIcon(icon)
    tray.setToolTip("Just 猫 2.0 · 右键打开菜单")
    tray_menu=QMenu()
    tray_menu.aboutToShow.connect(lambda:build_menu(pet,tray_menu))
    build_menu(pet,tray_menu)
    tray.setContextMenu(tray_menu)
    app.screenRemoved.connect(pet.screen_changed)
    app.screenAdded.connect(pet.screen_changed)
    tray.show()
    mon.start()
    pet.show()
    try:
        return app.exec()
    finally:
        pet.save_position()
        pet.cfg.sync()
        mon.shutdown.set()
        mon.join(1.)
        tray.hide()
        lock.unlock()


if __name__=="__main__":
    sys.exit(main())
