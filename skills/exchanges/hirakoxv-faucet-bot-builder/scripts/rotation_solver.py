#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Rotation-captcha solver (circular cut-out matching).

Standalone, no dependency on a specific site. Requires Pillow + numpy.

Usage as a module:

    from rotation_solver import solve_rotation
    angle, mse = solve_rotation(base_image_bytes, patch_image_bytes,
                                {"x": 0.44, "y": 0.49, "radius": 0.075})
    # send `angle` (degrees, int) to the site's verify endpoint

The base image is the full reference picture; the patch is a circular chunk of
that picture rotated by an unknown angle. We brute-force the angle with
normalized-contrast MSE inside a circular mask, then refine.

Credit: @hirakox (from the limefaucet build).
"""

import io
import sys

import numpy as np
from PIL import Image


def _to_gray(img):
    return img.convert("L")


def solve_rotation(base_img, patch_img, crop, margin=2, coarse=3.0, fine=(1.0, 0.25),
                   mask_ratio=0.86):
    """Return (best_angle_degrees, mse).

    base_img / patch_img : PIL.Image or raw bytes
    crop                 : {"x":0..1, "y":0..1, "radius":0..1} relative to base width
    """
    if isinstance(base_img, (bytes, bytearray)):
        base_img = Image.open(io.BytesIO(base_img))
    if isinstance(patch_img, (bytes, bytearray)):
        patch_img = Image.open(io.BytesIO(patch_img))
    base_img = base_img.convert("RGB")
    patch_img = patch_img.convert("RGB")

    W, H = base_img.size
    cx = float(crop.get("x") or 0) * W
    cy = float(crop.get("y") or 0) * H
    rad = float(crop.get("radius") or 0) * W
    if rad < 6:
        raise ValueError("crop radius too small / invalid")

    A = int(round(rad)) + margin
    size = 2 * A
    box = (int(round(cx)) - A, int(round(cy)) - A,
           int(round(cx)) + A, int(round(cy)) + A)

    target = _to_gray(base_img.crop(box).resize((size, size), Image.LANCZOS))
    patch = _to_gray(patch_img.resize((size, size), Image.LANCZOS))

    yy, xx = np.mgrid[0:size, 0:size]
    mask = ((xx - A) ** 2 + (yy - A) ** 2) <= (A * mask_ratio) ** 2
    if not mask.any():
        raise ValueError("empty mask")

    tgt = np.asarray(target, dtype=np.float32)[mask]
    tgt = (tgt - tgt.mean()) / (tgt.std() + 1e-6)

    cache = {}

    def score(angle):
        key = round(angle, 1)
        if key in cache:
            return cache[key]
        rotated = patch.rotate(-angle, resample=Image.BILINEAR)
        arr = np.asarray(rotated, dtype=np.float32)[mask]
        arr = (arr - arr.mean()) / (arr.std() + 1e-6)
        val = float(np.mean((arr - tgt) ** 2))
        cache[key] = val
        return val

    best = (float("inf"), 0.0)
    step = coarse
    a = 0.0
    while a < 360:
        v = score(a)
        if v < best[0]:
            best = (v, a)
        a += step

    for step in fine:
        center = best[1]
        for i in range(-6, 7):
            ang = (center + i * step) % 360
            v = score(ang)
            if v < best[0]:
                best = (v, ang)

    return best[1] % 360, best[0]


def selftest():
    """Sanity check on a synthetic textured image. Returns True if all pass."""
    import numpy as np
    from PIL import ImageFilter

    rng = np.random.default_rng(7)
    arr = rng.integers(0, 255, (1024, 1024, 3), dtype=np.uint8)
    base = Image.fromarray(arr).filter(ImageFilter.GaussianBlur(1.5))
    W, H = base.size
    cx, cy, rad = 0.44 * W, 0.49 * H, 0.075 * W
    A = int(rad) + 2
    patch = base.crop((int(cx) - A, int(cy) - A, int(cx) + A, int(cy) + A))

    ok = True
    for truth in (35, 120, 281, 7):
        probe = patch.rotate(truth, resample=Image.BILINEAR)
        ang, mse = solve_rotation(base, probe, {"x": 0.44, "y": 0.49, "radius": 0.075})
        diff = min(abs(ang - truth), 360 - abs(ang - truth))
        good = diff <= 2.0
        ok = ok and good
        print(f"truth={truth:3d} solved={ang:6.2f} diff={diff:5.2f} "
              f"mse={mse:.2f} {'OK' if good else 'FAIL'}")
    return ok


def main(argv):
    if len(argv) == 2 and argv[1] == "--selftest":
        return 0 if selftest() else 1
    if len(argv) < 5:
        print("usage: rotation_solver.py BASE.(jpg|png) PATCH.(jpg|png) X Y RADIUS")
        print("  X, Y, RADIUS are the crop values (0..1) from the challenge JSON")
        print("  rotation_solver.py --selftest   # verify the solver itself")
        return 2
    base = open(argv[1], "rb").read()
    patch = open(argv[2], "rb").read()
    crop = {"x": float(argv[3]), "y": float(argv[4]), "radius": float(argv[5])}
    angle, mse = solve_rotation(base, patch, crop)
    print(f"angle={angle:.2f} mse={mse:.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
