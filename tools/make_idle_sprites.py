"""Build the extra idle motions from the Windows pet's own sprite artwork."""

import numpy as np
from PIL import Image, ImageDraw

from make_sleep_sprite import (
    FUR, HEIGHT, ROOT, SS, STANDING, WIDTH, blend, closed_face, curve,
    original_face, place_head, shape, smooth, stroke,
)


def warp(sprite, displacement):
    """Sample a smooth deformation mesh in the original sprite coordinates."""
    mesh = []
    for y in range(0, HEIGHT, 4):
        for x in range(0, WIDTH, 4):
            quad = []
            for px, py in ((x, y), (x, y + 4), (x + 4, y + 4), (x + 4, y)):
                dx, dy = displacement(px, py)
                quad.extend((px + dx, py + dy))
            mesh.append(((x, y, x + 4, y + 4), tuple(quad)))
    return sprite.transform(sprite.size, Image.Transform.MESH, mesh,
                            resample=Image.Resampling.BICUBIC)


def twitch(sprite, left, right):
    if not (left or right):
        return sprite

    def move(x, y):
        ear_height = 1 - smooth(y, 22, 65)
        left_tip = 1 - smooth(abs(x - 65), 9, 32)
        right_tip = 1 - smooth(abs(x - 124), 9, 32)
        return (ear_height * (left * left_tip - right * right_tip),
                -ear_height * (abs(left) * left_tip + abs(right) * right_tip) * 0.35)

    return warp(sprite, move)


def sniff(sprite, lift, lean):
    if not (lift or lean):
        return sprite

    def move(x, y):
        head = 1 - smooth(y, 126, 163)
        nose = (1 - smooth(abs(x - 96), 1, 18)) * (1 - smooth(abs(y - 113), 1, 14))
        return -lean * head, head * (lift + 0.45 * lean * (x - 96) / 60) + lift * 0.34 * nose

    return warp(sprite, move)


def wash(sprite, amount, sweep):
    if not amount:
        return sprite

    face = closed_face(sprite, 0.98 * smooth(amount, 0.35, 0.89))
    face = warp(face, lambda x, y: (amount * -2.5 * (1 - smooth(y, 124, 169)),
                                  amount * -3.3 * (1 - smooth(y, 124, 169))))
    pixels = np.asarray(face).copy()
    # Replace the standing foreleg so the raised paw belongs to the same arm.
    xs = np.arange(WIDTH)[None, :]
    ys = np.arange(HEIGHT)[:, None]
    cut = np.interp(ys[:, 0], [133, 140, 147, 158, 164, 168],
                    [34, 53, 65, 68, 61, 47])[:, None]
    covered = np.clip(cut - xs, 0, 1) * (ys >= 136) * (ys < 169)
    pixels[..., 3] = np.rint(pixels[..., 3] * (1 - covered)).astype(np.uint8)
    base = Image.fromarray(pixels).resize((WIDTH * SS, HEIGHT * SS), Image.Resampling.BICUBIC)

    tip_x = blend(59, 76 + sweep, amount)
    tip_y = blend(151, 104 + 0.35 * sweep, amount)
    paw = curve((66, 150), (57 - 4 * amount, 149 - 7 * amount,
                            tip_x - 5, tip_y + 7, tip_x, tip_y))
    draw = ImageDraw.Draw(base)
    stroke(draw, paw, 24)
    stroke(draw, paw, 16, FUR)
    return base.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)


STRETCHED = (
    (37, 179),
    (44, 169, 56, 161, 73, 154),
    (99, 147, 125, 123, 146, 131),
    (163, 132, 172, 147, 165, 159),
    (162, 171, 169, 184, 159, 191),
    (150, 194, 139, 191, 138, 184),
    (136, 173, 131, 171, 123, 178),
    (113, 185, 91, 185, 78, 185),
    (65, 185, 64, 192, 54, 192),
    (43, 193, 31, 188, 37, 179),
)


def stretch(sprite, face, amount):
    if not amount:
        return sprite

    canvas = Image.new("RGBA", (WIDTH * SS, HEIGHT * SS))
    draw = ImageDraw.Draw(canvas)
    excursion = smooth(amount, 0.28, 0.88)
    if excursion > 0:
        tail = curve((151, 150), (163, 144, 173, 136, 173, 115))
        tail = [(blend(147, x, excursion), blend(149, y, excursion)) for x, y in tail]
        stroke(draw, tail, 19 * excursion)
        stroke(draw, tail, 11 * excursion, FUR)

    body = curve(*(tuple(blend(a, b, amount) for a, b in zip(start, end))
                   for start, end in zip(STANDING, STRETCHED)))
    shape(draw, body)
    if amount > 0.35:
        paw_amount = smooth(amount, 0.35, 0.83)
        paw = curve((68, 180), (73, 173, 83, 178, 88, 182),
                    (91, 188, 83, 193, 76, 192), (70, 192, 64, 187, 68, 180))
        shape(draw, [(blend(81, x, paw_amount), blend(182, y, paw_amount)) for x, y in paw],
              4.5 * paw_amount)

    eyes = closed_face(face, smooth(amount, 0.08, 0.61))
    canvas.alpha_composite(place_head(eyes, blend(96, 67, amount), blend(83, 132, amount),
                                     -12 * amount, blend(1, 0.78, amount)))
    return canvas.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)


def save_strip(name, frames):
    strip = Image.new("RGBA", (WIDTH * len(frames), HEIGHT))
    for i, frame in enumerate(frames):
        strip.paste(frame, (i * WIDTH, 0))
    strip.save(ROOT / "assets" / (name + ".png"), optimize=True)


def main():
    with Image.open(ROOT / "assets" / "just-cat-v2.png") as atlas:
        idle = atlas.crop((0, 0, WIDTH, HEIGHT)).convert("RGBA")
    face = original_face(idle)

    save_strip("idle-ear-twitch", [twitch(idle, left, right) for left, right in
               ((0, 0), (3, 0), (11, 1), (4, 0), (-2, -1), (0, 0), (1, 6),
                (0, 11), (0, 4), (0, -2), (0, 0))])
    save_strip("idle-sniff", [sniff(idle, lift, lean) for lift, lean in
               ((0, 0), (1.5, 1.8), (4, 4.2), (7, 5.1), (3, 5.5), (4.5, 6), (8.5, 6.3),
                (4, 5.5), (2.3, 3.1), (0.8, 1.5), (0, 0))])
    save_strip("idle-wash", [wash(idle, lift, sweep) for lift, sweep in
               ((0, 0), (0.18, -9), (0.45, -12), (0.77, -9), (0.96, 4), (1, 12),
                (0.91, 3), (0.89, -6), (0.98, 6), (1, 12), (0.84, 3), (0.62, -9),
                (0.29, -11), (0.12, -4), (0, 0))])
    save_strip("idle-stretch", [stretch(idle, face, amount) for amount in
               (0, 0.08, 0.20, 0.36, 0.53, 0.68, 0.83, 0.94, 1, 1, 0.97, 0.91,
                0.79, 0.63, 0.45, 0.27, 0.13, 0.06, 0)])


if __name__ == "__main__":
    main()
