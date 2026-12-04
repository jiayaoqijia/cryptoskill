#!/usr/bin/env python3
"""Generates assets/logo.svg: a cyber-defense shield wearing a full beard (harden).

Palette: red #CE1141 (primary), black #0E0E10, white #FFFFFF, silver #A7A9AC.
Render to PNG with any SVG renderer, e.g. headless Chrome:
  chrome --headless=new --window-size=512,512 --screenshot=assets/logo.png <html page with the svg>
"""
import math, os

RED, BLACK, WHITE, SILVER = "#CE1141", "#0E0E10", "#FFFFFF", "#A7A9AC"
W = H = 512
cx = 256

# shield: flat top with notched corners, straight sides, curved point
SHIELD = ("M 96 92 L 416 92 L 416 252 C 416 352 352 420 256 468 "
          "C 160 420 96 352 96 252 Z")


CY, RX, RY, TOP = 246, 134, 176, 176   # beard ellipse and sideburn top


def beard():
    """Full beard: sideburns from the shield top, a scalloped (curly) outer edge, and an inner U for the jaw."""
    n, pts = 9, []
    for k in range(n + 1):                      # outer arc from the left side, round the bottom, to the right
        t = math.pi * (1 - k / n)
        pts.append((cx + RX * math.cos(t), CY + RY * math.sin(t)))
    inner = RX - 50
    d = ["M %.1f %d" % (cx - inner, TOP + 24),
         "Q %.1f %d %.1f %d" % (cx - (RX + inner) / 2, TOP - 2, cx - RX + 6, TOP + 30),   # rounded sideburn top
         "L %.1f %.1f" % pts[0]]
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        nx, ny = (mx - cx) / RX, (my - CY) / RY
        L = math.hypot(nx, ny) or 1
        d.append("Q %.1f %.1f %.1f %.1f" % (mx + nx / L * 24, my + ny / L * 24, x2, y2))
    d.append("L %.1f %d Q %.1f %d %.1f %d" % (cx + RX - 6, TOP + 30, cx + (RX + inner) / 2, TOP - 2, cx + inner, TOP + 24))
    d.append("L %.1f %d C %.1f %d %.1f %d %d %d" % (cx + inner, CY, cx + inner, CY + 44, cx + 40, CY + 54, cx, CY + 54))
    d.append("C %.1f %d %.1f %d %.1f %d L %.1f %d Z" % (cx - 40, CY + 54, cx - inner, CY + 44, cx - inner, CY, cx - inner, TOP + 24))
    return " ".join(d)


MY = CY + 58   # mustache line
MUSTACHE = ("M 256 {y0} C 232 {a} 186 {b} 160 {c} C 186 {d} 222 {e} 244 {f} C 250 {g} 254 {g} 256 {h} "
            "C 258 {g} 262 {g} 268 {f} C 290 {e} 326 {d} 352 {c} C 326 {b} 280 {a} 256 {y0} Z").format(
    y0=MY - 6, a=MY - 30, b=MY - 30, c=MY + 4, d=MY + 2, e=MY + 14, f=MY + 18, g=MY + 16, h=MY + 10)
MOUTH = (cx, MY + 36, 26, 10)

STRANDS = []
for dx in (-44, 0, 44):
    STRANDS.append('<path d="M %d %d q %d 22 %d 40"/>' % (cx + dx * 0.9, MY + 66, dx // 8, dx // 5))

# circuit traces in the upper corners ("cyber"), kept clear of the face area so they don't read as features
TRACES = ('<path d="M 118 112 H 160 L 176 128"/><path d="M 394 112 H 352 L 336 128"/>'
          '<circle cx="182" cy="134" r="7"/><circle cx="330" cy="134" r="7"/>')


svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="harden logo: a shield with a beard">
  <rect width="{W}" height="{H}" rx="104" fill="{BLACK}"/>
  <clipPath id="s"><path d="{SHIELD}"/></clipPath>
  <path d="{SHIELD}" fill="{RED}"/>
  <g clip-path="url(#s)">
    <g fill="none" stroke="{WHITE}" stroke-width="7" stroke-linecap="round" stroke-linejoin="round" opacity="0.55">{TRACES}</g>
    <path d="{beard()}" fill="{BLACK}"/>
    <g fill="none" stroke="{SILVER}" stroke-width="6" stroke-linecap="round" opacity="0.55">{"".join(STRANDS)}</g>
    <ellipse cx="{MOUTH[0]}" cy="{MOUTH[1]}" rx="{MOUTH[2]}" ry="{MOUTH[3]}" fill="{RED}"/>
    <path d="{MUSTACHE}" fill="{BLACK}" stroke="{SILVER}" stroke-width="5" stroke-linejoin="round"/>
  </g>
  <path d="{SHIELD}" fill="none" stroke="{WHITE}" stroke-width="16" stroke-linejoin="round"/>
</svg>
'''
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "logo.svg"), "w").write(svg)
