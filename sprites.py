"""图集加载、身体/耳朵遮罩 (mask) 计算与按占用率重新着色 (recolor)。"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from functools import lru_cache

# Pixel operations here do not use BLAS. Avoid its worker pools and buffers.
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import numpy as np
from PIL import Image


@dataclass
class Frame:
    rgb: np.ndarray        # H×W×3 float32，原始颜色
    alpha: np.ndarray      # H×W uint8
    body: np.ndarray       # H×W float32，0..1，身体灰色权重（不含耳朵）
    ear_l: np.ndarray      # H×W float32，屏幕左侧耳朵权重
    ear_r: np.ndarray      # H×W float32，屏幕右侧耳朵权重
    head: tuple[float, float]  # 头部中心（格内像素坐标），用于视线跟随
    ear_tips: tuple[tuple[int, int], tuple[int, int]] | None  # 格内坐标，左耳、右耳


def _smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def _gray_weight(rgb: np.ndarray) -> np.ndarray:
    """原图身体灰色约为 152。黑色描边/眼睛→0，白色纸张→0。"""
    lum = rgb.mean(axis=2)
    sat = rgb.max(axis=2) - rgb.min(axis=2)
    w = _smooth(lum, 60, 120) * (1 - _smooth(lum, 176, 192))
    w *= 1 - _smooth(sat, 30, 60)
    return w.astype(np.float32)


def _ear_masks(alpha: np.ndarray, gray: np.ndarray):
    """根据剪影顶部轮廓 (silhouette top profile) 找到两个耳尖和中间凹陷 (dip)。"""
    h, w = alpha.shape
    sil = alpha > 128
    has = sil.any(axis=0)
    top = np.where(has, sil.argmax(axis=0), h).astype(np.int32)
    y0 = int(top.min())
    zone = has & (top < y0 + 55)    # 只看头顶附近的剪影列
    xs = np.nonzero(zone)[0]
    if xs.size < 10:
        empty = np.zeros_like(gray)
        return empty, empty.copy(), (w / 2, h * 0.4), None

    xa = int(xs[np.argmin(top[xs])])                 # 最高的耳尖
    far = xs[np.abs(xs - xa) > 22]
    if far.size:
        xb = int(far[np.argmin(top[far])])           # 另一只耳尖
    else:
        xb = xa
    left_tip, right_tip = sorted((xa, xb))
    if right_tip - left_tip > 8:
        seg = top[left_tip:right_tip + 1]
        x_dip = left_tip + int(np.argmax(seg))
        y_dip = int(seg.max())
    else:                                           # 侧脸只看到一只耳朵
        x_dip = int(xs.mean())
        y_dip = y0 + 30
    # 耳朵分界：沿头顶的弧线 (arc)，中间在两耳凹陷下方，向两侧下垂
    y_mid = min(y_dip + 4, y0 + 44)
    row = sil[min(h - 1, y_mid + 22)]
    cols = np.nonzero(row)[0]
    if cols.size:
        hw = max(20.0, (cols.max() - cols.min()) / 2)
        cx = (cols.max() + cols.min()) / 2
    else:
        hw, cx = 45.0, float(x_dip)
    drop = 0.38 * hw
    yy = np.arange(h, dtype=np.float32)[:, None]
    xx = np.arange(w, dtype=np.float32)[None, :]
    arc = y_mid + drop * ((xx - cx) / hw) ** 2          # 抛物线弧 (parabolic arc)
    soft = 7.0                                            # 渐变宽度的一半（像素）
    vert = 1 - _smooth(yy, arc - soft, arc + soft)
    split = _smooth(xx, x_dip - 6, x_dip + 6)             # 左右耳之间也渐变
    left = gray * vert * (1 - split)
    right = gray * vert * split
    rows = np.nonzero(sil.any(axis=1))[0]
    y1 = int(rows.max()) if rows.size else h
    head = (float(x_dip), float(y0 + (y1 - y0) * 0.33))
    tips = ((left_tip, int(top[left_tip])), (right_tip, int(top[right_tip])))
    return left.astype(np.float32), right.astype(np.float32), head, tips


def _fur_color(rgb: np.ndarray, alpha: np.ndarray, gray: np.ndarray) -> np.ndarray | None:
    fur = rgb[(alpha >= 250) & (gray >= 0.98)]
    return np.median(fur, axis=0) if fur.size else None


def make_frame(cell: np.ndarray, fur_reference: np.ndarray | None = None) -> Frame:
    rgb = cell[..., :3].astype(np.float32)
    alpha = cell[..., 3].copy()
    g = _gray_weight(rgb) * (alpha > 0)
    if fur_reference is not None:
        source_fur = _fur_color(rgb, alpha, g)
        if source_fur is not None:
            # Adjust fur only. Keep the shading, ink and transparency of the pose.
            rgb += (fur_reference - source_fur) * g[..., None]
    el, er, head, tips = _ear_masks(alpha, g)
    body = np.clip(g - el - er, 0, 1)
    return Frame(rgb, alpha, body, el, er, head, tips)


class Atlas:
    def _make_frame(self, row: str, index: int) -> Frame:
        reference = self._idle_fur if row == "look" else None
        return make_frame(self.rows[row][index], reference)

    def add_strip(self, state: str, png_path: str):
        with Image.open(png_path) as source:
            if source.height != self.ch or source.width % self.cw:
                raise ValueError(f"Invalid sprite strip dimensions: {png_path}")
            pixels = np.asarray(source.convert("RGBA"))
        self.rows[state] = [pixels[:, x:x + self.cw]
                            for x in range(0, pixels.shape[1], self.cw)]
        self.frame.cache_clear()

    def __init__(self, png_path: str, json_path: str):
        with open(json_path, encoding="utf-8") as f:
            meta = json.load(f)
        a = meta["atlas"]
        self.cw, self.ch = a["cell_width"], a["cell_height"]
        img = np.asarray(Image.open(png_path).convert("RGBA"))
        self.rows: dict[str, list[np.ndarray]] = {"look": []}  # 16 个方向，0°=上，顺时针
        self.frame = lru_cache(maxsize=28)(self._make_frame)
        for r in meta["rows"]:
            frames = []
            for c in range(r["frames"]):
                cell = img[r["row"] * self.ch:(r["row"] + 1) * self.ch,
                           c * self.cw:(c + 1) * self.cw]
                frames.append(cell)
            if r["state"].startswith("look-row"):
                self.rows["look"].extend(frames)
            else:
                self.rows[r["state"]] = frames
        # Build both directions from one gait, before calculating left/right masks.
        self.rows["running-left"] = [frame[:, ::-1] for frame in self.rows["running-right"]]
        idle = self.rows["idle"][0]
        idle_rgb = idle[..., :3].astype(np.float32)
        self._idle_fur = _fur_color(idle_rgb, idle[..., 3], _gray_weight(idle_rgb))


def tone(u: float):
    """占用率→(乘数, 提亮量)。50% 保持原色；越高越深；低于 50% 稍浅。"""
    u = max(0.0, min(100.0, u))
    if u >= 50:
        t = (u - 50) / 50
        return 1 - 0.68 * t ** 0.9, 0.0
    t = (50 - u) / 50
    return 1.0, 0.42 * t


def recolor(fr: Frame, mem: float, cpu: float, gpu: float) -> np.ndarray:
    """返回 H×W×4 uint8 (RGBA)。"""
    rgb = fr.rgb
    out = rgb.copy()
    for mask, u in ((fr.body, mem), (fr.ear_l, cpu), (fr.ear_r, gpu)):
        k, lift = tone(u)
        target = rgb * k + (235 - rgb) * lift
        m = mask[..., None]
        out += (target - rgb) * m
    res = np.empty(rgb.shape[:2] + (4,), np.uint8)
    res[..., :3] = np.clip(out, 0, 255)
    res[..., 3] = fr.alpha
    return res
