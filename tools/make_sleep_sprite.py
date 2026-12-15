"""Generate Just Cat's settle and breathing frames from its original idle face."""

from math import cos, pi, radians, sin
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
WIDTH, HEIGHT = 192, 208
SS = 4
SETTLE = 24
BREATH = 16
INK = (8, 8, 8, 255)
FUR = (154, 152, 151, 255)

# The same outline runs from the left wrist, around the back and down to the feet.
STANDING = (
    (52, 146),
    (55, 141, 61, 138, 65, 133),
    (83, 130, 111, 130, 125, 133),
    (130, 138, 137, 143, 139, 150),
    (142, 158, 133, 160, 125, 156),
    (125, 171, 125, 191, 117, 191),
    (109, 193, 102, 193, 98, 184),
    (96, 180, 94, 180, 91, 185),
    (88, 193, 77, 193, 71, 190),
    (65, 186, 65, 168, 65, 155),
    (59, 160, 45, 157, 52, 146),
)
CURLED = (
    (44, 169),
    (46, 155, 56, 151, 71, 149),
    (88, 142, 102, 130, 123, 128),
    (145, 125, 163, 136, 172, 151),
    (181, 166, 177, 180, 164, 186),
    (152, 192, 135, 191, 119, 191),
    (106, 191, 100, 191, 90, 191),
    (86, 191, 82, 191, 77, 191),
    (66, 191, 58, 190, 53, 187),
    (48, 184, 45, 178, 45, 174),
    (43, 173, 43, 171, 44, 169),
)
TAIL = (
    (157, 143),
    (176, 146, 184, 161, 180, 173),
    (175, 189, 146, 193, 116, 185),
    (116, 184, 117, 181, 113, 179),
)
PAW = (
    (71, 172),
    (72, 167, 81, 168, 89, 171),
    (98, 172, 102, 183, 97, 187),
    (93, 192, 80, 192, 70, 190),
    (59, 189, 58, 183, 61, 179),
    (63, 175, 67, 173, 71, 172),
)


def smooth(t, start, end):
    t = max(0, min(1, (t - start) / (end - start)))
    return t * t * (3 - 2 * t)


def blend(a, b, t):
    return a + (b - a) * t


def curve(start, *segments):
    """Sample the cubic segments for Pillow's antialiased working canvas."""
    points = [start]
    for x1, y1, x2, y2, x3, y3 in segments:
        x0, y0 = points[-1]
        for n in range(1, 19):
            t = n / 18
            u = 1 - t
            points.append((u**3 * x0 + 3 * t * u**2 * x1 + 3 * t**2 * u * x2 + t**3 * x3,
                           u**3 * y0 + 3 * t * u**2 * y1 + 3 * t**2 * u * y2 + t**3 * y3))
    return points


def stroke(draw, points, width, color=INK):
    points = [(round(x * SS), round(y * SS)) for x, y in points]
    draw.line(points, fill=color, width=round(width * SS), joint="curve")
    radius = width * SS / 2
    for x, y in (points[0], points[-1]):
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=color)


def shape(draw, points, width=4.5):
    draw.polygon([(round(x * SS), round(y * SS)) for x, y in points], fill=FUR)
    stroke(draw, points, width)


def original_face(idle):
    source = np.asarray(idle).copy()
    # Keep the original jaw line and remove the torso under it.
    jaw = np.interp(np.arange(WIDTH),
                    [0, 41, 50, 58, 70, 82, 95, 108, 120, 132, 145, 192],
                    [134, 134, 135.2, 137.2, 139.7, 141.1, 141.5, 141.1, 139.4, 136.9, 134, 134])
    source[..., 3] = np.minimum(
        source[..., 3], (255 * np.clip(jaw - np.arange(HEIGHT)[:, None] + 0.5, 0, 1)).astype(np.uint8))
    return Image.fromarray(source)


EYES = ((49, 84, 84, 114), (106, 83, 141, 114))


def closed_face(face, amount):
    if amount == 0:
        return face
    new = face.copy()
    for left, top, right, bottom in EYES:
        patch = Image.new("RGBA", (right - left + 10, bottom - top + 16), FUR)
        patch_draw = ImageDraw.Draw(patch)
        if amount < 0.84:
            eye = face.crop((left, top, right, bottom))
            lum = np.asarray(eye.convert("L"), dtype=np.float32)
            mask = Image.fromarray((255 * np.clip((128 - lum) / 110, 0, 1)).astype(np.uint8))
            height = max(3, round((bottom - top) * (1 - amount)))
            mask = mask.resize((right - left, height), Image.Resampling.LANCZOS)
            patch.paste(INK, (5, 5 + round(amount * 13), 5 + right - left,
                              5 + round(amount * 13) + height), mask)
        else:
            cx = patch.width / 2
            cy = 16 + 1.5 * smooth(amount, 0.84, 1)
            points = [(cx + x, cy + 3.6 * (1 - (x / 11) ** 2)) for x in range(-11, 12)]
            patch_draw.line(points, fill=INK, width=4, joint="curve")
            for x, y in (points[0], points[-1]):
                patch_draw.ellipse((x - 1.7, y - 1.7, x + 1.7, y + 1.7), fill=INK)
        mask = Image.new("L", patch.size)
        ImageDraw.Draw(mask).rectangle((3, 3, patch.width - 4, patch.height - 4), fill=255)
        new.paste(patch, (left - 5, top - 5), mask.filter(ImageFilter.GaussianBlur(1.25)))
    return new


def place_head(face, x, y, tilt, scale):
    # Reverse affine transform about the centre of the original head.
    c, s = cos(radians(tilt)) / scale, sin(radians(tilt)) / scale
    return face.transform((WIDTH * SS, HEIGHT * SS), Image.Transform.AFFINE,
                          (c / SS, s / SS, 96 - c * x - s * y,
                           -s / SS, c / SS, 83 + s * x - c * y),
                          resample=Image.Resampling.BICUBIC)


def pose(face, progress, breath=0):
    curl = smooth(progress, 0.23, 1)
    tuck = smooth(progress, 0.57, 1)
    canvas = Image.new("RGBA", (WIDTH * SS, HEIGHT * SS))
    draw = ImageDraw.Draw(canvas)

    tail_width = 12 * smooth(progress, 0.57, 0.97)
    if tail_width >= 1:
        tail = curve(*(tuple(blend(v, (137, 171)[i % 2], 1 - tuck)
                             for i, v in enumerate(segment)) for segment in TAIL))
        tail_layer = Image.new("RGBA", canvas.size)
        tail_draw = ImageDraw.Draw(tail_layer)
        stroke(tail_draw, tail, tail_width + 6 * tuck)
        stroke(tail_draw, tail, tail_width, FUR)
        canvas.alpha_composite(tail_layer)

    body = curve(*(tuple(blend(a, b, curl) for a, b in zip(start, end))
                   for start, end in zip(STANDING, CURLED)))
    body = [(x, y - breath * smooth(x, 79, 145) * (1 - smooth(y, 139, 185))) for x, y in body]
    shape(draw, body)

    if tail_width >= 1:
        # Draw the lower part of the same tail over the feet.
        front_y = round(tail[14][1] * SS)
        canvas.alpha_composite(tail_layer, (0, front_y),
                               (0, front_y, canvas.width, canvas.height))

    if tuck > 0.24:
        paw = [(blend(71, x, tuck), blend(170, y, tuck)) for x, y in curve(*PAW)]
        shape(draw, paw, 4 * tuck)

    eyes = smooth(progress, 0.04, 0.50)
    canvas.alpha_composite(place_head(closed_face(face, eyes),
                                     blend(96, 70, curl), blend(83, 137, curl),
                                     -16 * curl, blend(1, 0.86, curl)))
    return canvas.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)


def main():
    atlas = Image.open(ROOT / "assets" / "just-cat-v2.png").convert("RGBA")
    idle = atlas.crop((0, 0, WIDTH, HEIGHT))
    face = original_face(idle)
    frames = [idle] + [pose(face, i / (SETTLE - 1)) for i in range(1, SETTLE)]
    frames.extend(pose(face, 1, 2.8 * (1 - cos(2 * pi * i / BREATH)) / 2)
                  for i in range(BREATH))
    strip = Image.new("RGBA", (WIDTH * len(frames), HEIGHT))
    for i, frame in enumerate(frames):
        strip.paste(frame, (i * WIDTH, 0))
    strip.save(ROOT / "assets" / "sleep-pose.png", optimize=True)


if __name__ == "__main__":
    main()

