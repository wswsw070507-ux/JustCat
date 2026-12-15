"""从图集第一帧生成程序图标 assets/icon.ico。"""
import os

from PIL import Image

here = os.path.dirname(os.path.abspath(__file__))
atlas = Image.open(os.path.join(here, "assets", "just-cat-v2.png")).convert("RGBA")
cell = atlas.crop((0, 0, 192, 208))
cell = cell.crop(cell.getbbox())
side = max(cell.size)
sq = Image.new("RGBA", (side, side), (0, 0, 0, 0))
sq.paste(cell, ((side - cell.width) // 2, (side - cell.height) // 2))
sq.resize((256, 256), Image.LANCZOS).save(
    os.path.join(here, "assets", "icon.ico"),
    sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("icon ok")
