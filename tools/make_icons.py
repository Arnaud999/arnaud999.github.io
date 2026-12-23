#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""스토리 스튜디오 PNG 아이콘 생성 (PIL만 사용, 외부 이미지 없음)."""
import math
import os

from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ICON_DIR = os.path.join(os.path.dirname(HERE), "icons")
os.makedirs(ICON_DIR, exist_ok=True)

TOP = (22, 23, 28)
BOTTOM = (33, 40, 62)
MOON = (242, 238, 228)
ACCENT = (143, 168, 255)
ACCENT2 = (170, 150, 255)


def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def make_icon(size, maskable=False):
    img = Image.new("RGB", (size * 2, size * 2), TOP)
    px = img.load()
    w = size * 2
    for y in range(w):
        t = y / (w - 1)
        col = lerp(TOP, BOTTOM, t ** 1.15)
        for x in range(w):
            px[x, y] = col

    # 우상단 은은한 빛무리
    glow = Image.new("RGB", (w, w), (0, 0, 0))
    gd = ImageDraw.Draw(glow)
    cx, cy = int(w * 0.72), int(w * 0.22)
    for r in range(int(w * 0.55), 0, -6):
        a = int(70 * (1 - r / (w * 0.55)) ** 2)
        gd.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(int(ACCENT[0] * a / 90), int(ACCENT[1] * a / 90), int(ACCENT[2] * a / 90)))
    glow = glow.filter(ImageFilter.GaussianBlur(w * 0.06))
    img = Image.eval(img, lambda v: v)
    img = Image.composite(Image.new("RGB", (w, w), (255, 255, 255)), img, Image.new("L", (w, w), 0)) if False else img
    base = img.convert("RGB")
    base = Image.blend(base, Image.new("RGB", (w, w), (0, 0, 0)), 0.0)
    # 스크린 블렌드 대신 가산
    bp = base.load()
    gp = glow.load()
    for y in range(w):
        for x in range(w):
            r0, g0, b0 = bp[x, y]
            r1, g1, b1 = gp[x, y]
            bp[x, y] = (min(255, r0 + r1), min(255, g0 + g1), min(255, b0 + b1))

    layer = Image.new("RGBA", (w, w), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    scale = 0.72 if maskable else 0.82
    cx, cy = w * 0.5, w * 0.5
    R = w * 0.27 * scale
    # 초승달 (달 원에서 살짝 어긋난 원을 마스크로 뺀다)
    mcx = cx + R * 0.12
    mcy = cy - R * 0.02
    cut_r = R * 0.86
    cut_cx = mcx + R * 0.42
    cut_cy = mcy - R * 0.22
    # 배경색으로 뚫지 않고 알파 마스크로 뺀다
    mask = Image.new("L", (w, w), 0)
    md = ImageDraw.Draw(mask)
    md.ellipse((mcx - R, mcy - R, mcx + R, mcy + R), fill=255)
    md.ellipse((cut_cx - cut_r, cut_cy - cut_r, cut_cx + cut_r, cut_cy + cut_r), fill=0)
    moon = Image.new("RGBA", (w, w), MOON + (255,))
    layer.paste(moon, (0, 0), mask)

    # 별(반짝임) 3개
    def sparkle(sx, sy, sr, color):
        pts = []
        for i in range(8):
            ang = math.pi / 4 * i - math.pi / 2
            rad = sr if i % 2 == 0 else sr * 0.28
            pts.append((sx + math.cos(ang) * rad, sy + math.sin(ang) * rad))
        d.polygon(pts, fill=color)

    sparkle(cx + R * 1.05, cy - R * 0.95, w * 0.035 * scale, ACCENT + (255,))
    sparkle(cx + R * 1.45, cy - R * 0.25, w * 0.022 * scale, ACCENT2 + (255,))
    sparkle(cx - R * 0.65, cy + R * 1.05, w * 0.026 * scale, MOON + (230,))

    # 옅은 책장 모양 밑줄 (펼친 책)
    bw = w * 0.34 * scale
    bh = w * 0.10 * scale
    bx = cx - bw / 2
    by = cy + R * 1.28
    d.line([(bx, by), (cx, by + bh * 0.35), (bx + bw, by)], fill=ACCENT + (210,), width=max(2, int(w * 0.012)))
    d.line([(cx, by + bh * 0.35), (cx, by + bh * 0.95)], fill=ACCENT + (160,), width=max(2, int(w * 0.010)))

    img = Image.alpha_composite(base.convert("RGBA"), layer)

    if not maskable:
        # 둥근 사각형 마스크 (iOS는 자체 마스크하지만 미리보기용)
        pass

    img = img.resize((size, size), Image.LANCZOS).convert("RGB")
    return img


def main():
    make_icon(180).save(os.path.join(ICON_DIR, "apple-touch-icon.png"), "PNG")
    make_icon(192).save(os.path.join(ICON_DIR, "icon-192.png"), "PNG")
    make_icon(512).save(os.path.join(ICON_DIR, "icon-512.png"), "PNG")
    make_icon(512, maskable=True).save(os.path.join(ICON_DIR, "icon-maskable-512.png"), "PNG")
    print("icons written to", ICON_DIR)


if __name__ == "__main__":
    main()
