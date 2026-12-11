#!/usr/bin/env python3
"""One Image: The Fridge at 3 A.M.

A deterministic, pure-stdlib program that paints one 1024x1024 PNG:
inside a glowing fridge at 3 a.m., a milk carton and a cheese wedge
interrogate a cake with a fresh bite taken out of it. The cake sweats.
The milk has frosting on its chin.

No third-party packages, no randomness, no timestamps: the same bytes
come out on every run. The scene is rasterised at 2x and box-downscaled
for clean edges, then encoded as a PNG with zlib.
"""

import hashlib
import math
import os
import struct
import sys
import zlib

W = H = 1024
SS = 2  # supersampling factor


def C(hexstr):
    h = hexstr.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def mix(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    """A tiny scanline rasteriser over an RGB bytearray (coords in 1024-space)."""

    def __init__(self, w, h, ss):
        self.w, self.h, self.ss = w * ss, h * ss, ss
        self.px = bytearray(self.w * self.h * 3)

    def _span(self, y, x0, x1, col):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w - 1, x1)
        if x1 < x0:
            return
        i = (y * self.w + x0) * 3
        n = x1 - x0 + 1
        self.px[i:i + n * 3] = bytes(col) * n

    def rect(self, x, y, w, h, col):
        s = self.ss
        for yy in range(int(y * s), int((y + h) * s)):
            self._span(yy, int(x * s), int((x + w) * s) - 1, col)

    def vgrad(self, x, y, w, h, top, bottom, steps=64):
        for i in range(steps):
            col = mix(top, bottom, i / max(1, steps - 1))
            self.rect(x, y + h * i / steps, w, h / steps + 1, col)

    def ellipse(self, cx, cy, rx, ry, col):
        s = self.ss
        y0, y1 = int((cy - ry) * s), int((cy + ry) * s)
        for yy in range(y0, y1 + 1):
            dy = ((yy + 0.5) / s - cy) / ry
            if abs(dy) >= 1:
                continue
            dx = rx * math.sqrt(1 - dy * dy)
            self._span(yy, int((cx - dx) * s), int((cx + dx) * s), col)

    def circle(self, cx, cy, r, col):
        self.ellipse(cx, cy, r, r, col)

    def ring(self, cx, cy, rx, ry, width, col):
        self.ellipse(cx, cy, rx, ry, col)
        # inner cut is painted by caller colour choice via hole()
        self._hole = (cx, cy, rx - width, ry - width)

    def hole(self, col):
        cx, cy, rx, ry = self._hole
        self.ellipse(cx, cy, rx, ry, col)

    def poly(self, pts, col):
        s = self.ss
        ys = [p[1] for p in pts]
        y0, y1 = int(min(ys) * s), int(max(ys) * s)
        n = len(pts)
        for yy in range(y0, y1 + 1):
            y = (yy + 0.5) / s
            xs = []
            for i in range(n):
                x1, y1p = pts[i]
                x2, y2p = pts[(i + 1) % n]
                if (y1p <= y < y2p) or (y2p <= y < y1p):
                    xs.append(x1 + (y - y1p) * (x2 - x1) / (y2p - y1p))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(yy, int(xs[i] * s), int(xs[i + 1] * s), col)

    def rrect(self, x, y, w, h, r, col):
        self.rect(x + r, y, w - 2 * r, h, col)
        self.rect(x, y + r, w, h - 2 * r, col)
        for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                       (x + r, y + h - r), (x + w - r, y + h - r)):
            self.circle(cx, cy, r, col)

    def line(self, x1, y1, x2, y2, width, col):
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(2, int(dist * self.ss))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, width / 2, col)

    def arc_dots(self, cx, cy, r, a0, a1, width, col):
        steps = max(8, int(abs(a1 - a0) * r))
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            self.circle(cx + r * math.cos(a), cy + r * math.sin(a), width / 2, col)

    def downscale(self):
        """Box-downscale by SS, returning (w, h, rgb_bytes)."""
        s, w, h, src = self.ss, self.w // self.ss, self.h // self.ss, self.px
        out = bytearray(w * h * 3)
        sw = self.w * 3
        for y in range(h):
            r0 = (y * s) * sw
            r1 = r0 + sw
            o = y * w * 3
            for x in range(w):
                i = r0 + x * s * 3
                j = r1 + x * s * 3
                out[o] = (src[i] + src[i + 3] + src[j] + src[j + 3]) >> 2
                out[o + 1] = (src[i + 1] + src[i + 4] + src[j + 1] + src[j + 4]) >> 2
                out[o + 2] = (src[i + 2] + src[i + 5] + src[j + 2] + src[j + 5]) >> 2
                o += 3
        return w, h, bytes(out)


FONT = {
    "M": ["10001", "11011", "10101", "10001", "10001", "10001", "10001"],
    "I": ["111", "010", "010", "010", "010", "010", "111"],
    "L": ["100", "100", "100", "100", "100", "100", "111"],
    "K": ["1001", "1010", "1100", "1000", "1100", "1010", "1001"],
    "Z": ["11111", "00010", "00100", "01000", "10000", "10000", "11111"],
    "3": ["1110", "0001", "0001", "0110", "0001", "0001", "1110"],
    ":": ["0", "1", "0", "0", "0", "1", "0"],
    "0": ["0110", "1001", "1001", "1001", "1001", "1001", "0110"],
}


def text(cv, s, x, y, scale, col):
    cx = x
    for ch in s:
        glyph = FONT.get(ch)
        if glyph is None:
            cx += 4 * scale
            continue
        for row, line in enumerate(glyph):
            for col_i, bit in enumerate(line):
                if bit == "1":
                    cv.rect(cx + col_i * scale, y + row * scale, scale, scale, col)
        cx += (len(glyph[0]) + 1) * scale
    return cx - x


def eyes(cv, cx, cy, gap, r, look_x, look_y, lid=0.0):
    """A pair of cartoon eyes; pupils offset toward (look_x, look_y)."""
    for sgn in (-1, 1):
        ex = cx + sgn * gap
        cv.ellipse(ex, cy, r * 0.82, r, C("#ffffff"))
        cv.ellipse(ex, cy, r * 0.82, r, C("#ffffff"))
        px, py = ex + look_x * r * 0.38, cy + look_y * r * 0.38
        cv.circle(px, py, r * 0.42, C("#22242e"))
        cv.circle(px - r * 0.14, py - r * 0.16, r * 0.13, C("#ffffff"))
        if lid > 0:  # heavy eyelid across the top
            cv.rect(ex - r, cy - r - 2, 2 * r, r * lid, C("#22242e"))


def brows(cv, cx, cy, gap, length, angle, col, width=7):
    """angle>0 slants brows down toward the middle (accusing)."""
    for sgn in (-1, 1):
        x0 = cx + sgn * (gap + length / 2)
        x1 = cx + sgn * (gap - length / 2)
        cv.line(x0, cy - angle, x1, cy + angle, width, col)


def sweat(cv, x, y, size=1.0):
    col = C("#7fd4ff")
    cv.poly([(x, y - 16 * size), (x - 9 * size, y + 6 * size),
             (x + 9 * size, y + 6 * size)], col)
    cv.circle(x, y + 7 * size, 9 * size, col)
    cv.circle(x - 3 * size, y + 4 * size, 3 * size, C("#e8f9ff"))


def paint():
    cv = Canvas(W, H, SS)
    ink = C("#22242e")

    # ---- dark kitchen -------------------------------------------------
    cv.vgrad(0, 0, W, H, C("#0a0f24"), C("#1c2748"), 72)
    # moonlit window, far left sliver
    cv.rrect(18, 120, 74, 210, 10, C("#2a3a66"))
    cv.rrect(28, 132, 54, 186, 8, C("#16224a"))
    cv.circle(58, 176, 17, C("#f4ecd2"))
    cv.circle(50, 170, 15, C("#16224a"))
    for sx, sy in ((36, 240), (66, 272), (44, 300)):
        cv.circle(sx, sy, 2.5, C("#cfe0ff"))
    # floor sheen
    cv.rect(0, 952, W, 72, C("#141d3a"))
    cv.ellipse(512, 972, 430, 26, C("#2b3d6e"))

    # ---- fridge shell -------------------------------------------------
    cv.rrect(104, 52, 816, 918, 34, C("#39415e"))          # outer body
    cv.rrect(116, 64, 792, 894, 28, C("#59648c"))          # rim light
    # open door edge on the right
    cv.poly([(920, 84), (986, 132), (986, 918), (920, 962)], C("#2c3350"))
    cv.poly([(934, 150), (972, 182), (972, 420), (934, 448)], C("#46537c"))
    cv.poly([(934, 500), (972, 526), (972, 760), (934, 792)], C("#46537c"))
    for bx, by, bc in ((953, 300, "#e4572e"), (953, 380, "#f2c14e"),
                       (953, 640, "#7fb069")):             # door bottles
        cv.rrect(bx - 11, by - 44, 22, 88, 9, C(bc))
        cv.rect(bx - 6, by - 58, 12, 16, C("#dfe7f5"))

    # ---- interior -----------------------------------------------------
    cv.vgrad(148, 96, 728, 834, C("#eaf9ff"), C("#a8d8ea"), 72)
    cv.poly([(148, 96), (196, 140), (196, 886), (148, 930)], C("#c4e7f4"))
    cv.poly([(876, 96), (828, 140), (828, 886), (876, 930)], C("#8fc6dd"))
    cv.vgrad(196, 140, 632, 746, C("#f2fcff"), C("#bfe6f2"), 64)

    # bulb + glow + interrogation spotlight
    for r, col in ((190, "#d8f3fd"), (140, "#e9f9ff"), (96, "#ffffff")):
        cv.ellipse(512, 150, r, r * 0.62, C(col))
    cv.poly([(512, 168), (380, 616), (660, 616)], C("#fdf3cf"))
    cv.poly([(512, 168), (424, 616), (616, 616)], C("#fff8dc"))
    cv.rrect(478, 104, 68, 26, 10, C("#8fa3bf"))
    cv.circle(512, 146, 27, C("#fff3b0"))
    cv.circle(512, 146, 19, C("#fffbe0"))
    cv.circle(504, 138, 6, C("#ffffff"))

    # clock: 3:00 sharp, top-right of the interior
    cv.circle(786, 196, 54, ink)
    cv.circle(786, 196, 47, C("#ffffff"))
    for k in range(12):
        a = k * math.pi / 6
        r0 = 38 if k % 3 == 0 else 42
        cv.line(786 + r0 * math.sin(a), 196 - r0 * math.cos(a),
                786 + 45 * math.sin(a), 196 - 45 * math.cos(a), 4, ink)
    cv.line(786, 196, 786, 164, 7, ink)                    # minute hand up
    cv.line(786, 196, 818, 196, 9, C("#e4572e"))           # hour hand on 3
    cv.circle(786, 196, 6, ink)
    text(cv, "3:00", 758, 258, 4, C("#33506e"))

    # shelves
    for sy in (312, 624, 856):
        cv.rect(168, sy, 688, 14, C("#e8f6fc"))
        cv.rect(168, sy + 14, 688, 7, C("#7fb2c9"))
        cv.ellipse(512, sy + 26, 330, 9, C("#9fd0e4"))

    # ---- top shelf: the sleepers --------------------------------------
    # pickle jar, pickles asleep
    cv.rrect(206, 196, 104, 116, 16, C("#bfe3d0"))
    cv.rrect(214, 224, 88, 80, 12, C("#8fc7a5"))
    for px, py, tilt in ((240, 262, -8), (272, 256, 6)):
        cv.ellipse(px, py, 15, 34, C("#4e9a51"))
        cv.ellipse(px - 4, py - 8, 5, 18, C("#6fbf73"))
        cv.arc_dots(px - 7, py - 16, 7, 0.15 * math.pi, 0.85 * math.pi, 3.5, ink)
        cv.arc_dots(px + 8, py - 16, 7, 0.15 * math.pi, 0.85 * math.pi, 3.5, ink)
    cv.rrect(200, 182, 116, 22, 8, C("#e4572e"))
    text(cv, "Z", 322, 168, 5, C("#33506e"))
    text(cv, "Z", 348, 140, 7, C("#33506e"))
    # egg carton, one egg peeking over the interrogation
    cv.rrect(396, 262, 176, 50, 12, C("#d9c7a7"))
    cv.rrect(396, 262, 176, 16, 8, C("#c4ab84"))
    for i, ex in enumerate((428, 472, 516, 552)):
        cv.ellipse(ex, 246, 19, 25, C("#fff7ea"))
        cv.ellipse(ex - 5, 236, 6, 9, C("#ffffff"))
    eyes(cv, 516, 248, 8, 7, 0.3, 1.0)                     # nosy egg
    # jam jar hiding behind the clock side
    cv.rrect(622, 222, 76, 90, 14, C("#f3b8c6"))
    cv.rrect(630, 240, 60, 64, 10, C("#c22f4e"))
    cv.rrect(618, 208, 84, 20, 8, C("#7a1f33"))
    eyes(cv, 660, 268, 13, 10, -0.6, 0.8)

    # ---- MAIN SHELF: the interrogation --------------------------------
    # shadows
    cv.ellipse(262, 620, 86, 13, C("#8fc6dd"))
    cv.ellipse(516, 622, 168, 16, C("#e8dfae"))
    cv.ellipse(772, 620, 96, 13, C("#8fc6dd"))

    # MILK carton (left): accusing, frosting on its chin
    cv.poly([(196, 420), (262, 352), (330, 420)], C("#a8d4f0"))   # gable
    cv.poly([(262, 352), (330, 420), (330, 452), (262, 388)], C("#b9d9f2"))
    cv.line(262, 352, 262, 420, 5, C("#8fb8d8"))            # gable fold
    cv.rrect(190, 414, 146, 214, 10, ink)
    cv.rrect(196, 420, 134, 202, 8, C("#ffffff"))
    cv.rect(196, 420, 134, 26, C("#3a86ff"))
    cv.poly([(330, 420), (356, 446), (356, 622), (330, 622)], C("#d7e9f7"))
    cv.rrect(214, 520, 98, 62, 10, C("#3a86ff"))
    text(cv, "MILK", 228, 538, 4, C("#ffffff"))
    eyes(cv, 262, 486, 26, 17, 1.0, 0.25)                  # glaring at cake
    brows(cv, 262, 458, 26, 34, 9, ink, 8)
    cv.arc_dots(262, 528, 15, 1.15 * math.pi, 1.85 * math.pi, 6, ink)  # frown
    cv.ellipse(292, 522, 13, 8, C("#ff8fab"))              # frosting smear!
    cv.circle(302, 514, 6, C("#ff8fab"))
    # pointing arm (right) + akimbo arm (left)
    cv.line(326, 526, 404, 492, 23, ink)
    cv.line(326, 520, 404, 486, 17, C("#ffffff"))
    cv.circle(410, 484, 15, C("#ffffff"))
    cv.line(418, 478, 448, 470, 9, C("#ffffff"))           # accusatory finger
    cv.ellipse(412, 476, 8, 5, C("#ff8fab"))               # frosting on hand
    cv.line(200, 530, 158, 566, 16, C("#eef6fd"))
    cv.line(158, 566, 196, 592, 16, C("#eef6fd"))
    cv.circle(198, 592, 13, C("#ffffff"))

    # CAKE (centre): bitten, sweating, pretending nothing happened
    cv.ellipse(516, 608, 172, 26, C("#cfe3ee"))           # plate
    cv.ellipse(516, 600, 172, 26, C("#ffffff"))
    cv.ellipse(516, 600, 128, 18, C("#e3f0f7"))
    cv.rrect(392, 470, 248, 128, 18, C("#f7d08a"))         # sponge body
    cv.rect(392, 528, 248, 20, C("#fff3d6"))               # cream layer
    cv.rect(392, 548, 248, 50, C("#f2c169"))
    # pink frosting cap with drips
    cv.rrect(384, 438, 264, 58, 24, C("#ff8fab"))
    for dx, dl in ((404, 34), (452, 52), (508, 30), (562, 48), (612, 36)):
        cv.rrect(dx, 478, 26, dl, 12, C("#ff8fab"))
    cv.ellipse(516, 446, 128, 20, C("#ffb3c6"))
    # cherries (one missing its stem-side neighbour)
    for cxp in (436, 492, 548):
        cv.circle(cxp, 428, 17, C("#d90429"))
        cv.circle(cxp - 6, 421, 5, C("#ff8fa3"))
        cv.arc_dots(cxp + 6, 404, 13, -0.4 * math.pi, 0.55 * math.pi, 4, C("#386641"))
    cv.circle(604, 434, 9, C("#ffb3c6"))                   # where a cherry was
    # THE BITE: scalloped notch out of the right side. The cut circles are
    # painted in the spotlight colour so they read as missing cake, then a
    # pale sponge rim is traced along the inside of the scallops.
    bite_col = C("#fff8dc")
    for bx, by, br in ((642, 478, 27), (648, 516, 30), (640, 552, 25)):
        cv.circle(bx, by, br, bite_col)
    for bx, by, br in ((618, 492, 15), (622, 530, 16)):
        cv.arc_dots(bx, by, br, -0.45 * math.pi, 0.45 * math.pi, 7, C("#e8a94e"))
    cv.arc_dots(612, 472, 17, -0.5 * math.pi, 0.35 * math.pi, 8, C("#ff8fab"))
    # guilty face, eyes sliding away from the milk
    eyes(cv, 500, 540, 34, 20, 0.9, -0.5)
    brows(cv, 500, 500, 34, 36, -13, ink, 7)               # worried, raised middle
    # wavy "who, me?" mouth
    pts = []
    for i in range(25):
        x = 472 + i * 2.4
        pts.append((x, 582 + 5 * math.sin(i * 1.15)))
    for a, b in zip(pts, pts[1:]):
        cv.line(a[0], a[1], b[0], b[1], 6, ink)
    cv.ellipse(448, 570, 16, 9, C("#ffb3c6"))              # blush
    cv.ellipse(556, 570, 16, 9, C("#ffb3c6"))
    sweat(cv, 408, 452, 1.1)
    sweat(cv, 622, 420, 0.9)
    sweat(cv, 386, 510, 0.8)
    # crumbs + the fork, dropped
    for cxp, cyp, cr in ((664, 606, 7), (692, 614, 5), (640, 616, 5),
                         (716, 606, 4), (612, 618, 4)):
        cv.circle(cxp, cyp, cr, C("#e8a94e"))
    cv.line(676, 596, 724, 570, 7, C("#9fb4c7"))
    for fx in range(3):
        cv.line(724 + fx * 7, 570 - fx * 2, 736 + fx * 7, 552 - fx * 2, 5, C("#9fb4c7"))
    cv.ellipse(700, 580, 10, 6, C("#ff8fab"))              # frosting on fork

    # CHEESE wedge (right): detective with a magnifying glass
    cv.poly([(700, 622), (700, 470), (856, 622)], C("#ffd23f"))
    cv.poly([(700, 622), (856, 622), (856, 590), (700, 590)], C("#f4b942"))
    cv.poly([(700, 470), (856, 622), (824, 622), (700, 512)], C("#ffe27a"))
    for hx, hy, hr in ((748, 566, 17), (796, 596, 12), (736, 512, 10), (812, 560, 8)):
        cv.circle(hx, hy, hr, C("#e8a51c"))
        cv.circle(hx - 3, hy - 3, hr - 4, C("#f7bc2e"))
    eyes(cv, 758, 548, 18, 13, -1.0, 0.45)                 # staring at crumbs
    brows(cv, 758, 526, 18, 20, 6, ink, 7)
    cv.line(740, 584, 778, 580, 6, ink)                    # flat detective mouth
    # arm holding magnifier over the crumb trail
    cv.line(716, 576, 668, 560, 15, C("#ffd23f"))
    cv.circle(664, 558, 13, C("#ffd23f"))
    cv.ring(626, 540, 40, 40, 9, C("#5a4632"))
    cv.hole(C("#dff4ff"))
    cv.circle(626, 540, 31, C("#eaf9ff"))
    cv.circle(614, 552, 8, C("#e8a94e"))                   # crumb, enlarged
    cv.circle(638, 530, 5, C("#e8a94e"))
    cv.arc_dots(626, 540, 24, 1.05 * math.pi, 1.55 * math.pi, 6, C("#ffffff"))
    cv.line(654, 568, 682, 596, 13, C("#5a4632"))          # handle

    # ---- bottom shelf: leftovers' meeting ------------------------------
    # three tubs around a tiny table (a pickle slice)
    cv.ellipse(462, 812, 86, 16, C("#7fb2c9"))
    cv.ellipse(462, 806, 86, 16, C("#a9d6e8"))
    cv.circle(462, 800, 20, C("#6fbf73"))
    cv.circle(462, 800, 14, C("#a7d8a0"))
    for tx, body, lid, look in ((330, "#f4f1de", "#e07a5f", 0.8),
                                (462, "#f4f1de", "#3d405b", 0.0),
                                (594, "#f4f1de", "#81b29a", -0.8)):
        ty = 742 if tx == 462 else 756
        cv.rrect(tx - 56, ty, 112, 100, 14, C(body))
        cv.rrect(tx - 62, ty - 16, 124, 24, 10, C(lid))
        eyes(cv, tx, ty + 44, 18, 13, look, 0.35)
        cv.arc_dots(tx, ty + 66, 11, 0.15 * math.pi, 0.85 * math.pi, 5, ink)
    # ketchup bottle standing guard
    cv.rrect(676, 726, 58, 130, 16, C("#d90429"))
    cv.poly([(684, 726), (705, 688), (726, 726)], C("#d90429"))
    cv.rrect(694, 668, 22, 24, 6, C("#ffffff"))
    cv.rrect(686, 772, 38, 44, 8, C("#ffffff"))
    eyes(cv, 705, 756, 12, 9, -0.7, -0.4)
    # carrots doing sit-ups / leaning in
    for cxp, lean in ((788, -14), (824, 10)):
        cv.poly([(cxp - 15, 760), (cxp + 15, 760), (cxp + lean, 852)], C("#f4842c"))
        for gx in (-10, 0, 10):
            cv.line(cxp + gx, 760, cxp + gx * 1.8, 724, 7, C("#4e9a51"))
        eyes(cv, cxp + lean // 3, 786, 8, 7, -0.8, -0.6)
    # soda can, wide awake
    cv.rrect(206, 742, 56, 114, 12, C("#4361ee"))
    cv.ellipse(234, 744, 28, 9, C("#c9d4e8"))
    cv.rect(206, 786, 56, 26, C("#ffffff"))
    eyes(cv, 234, 772, 12, 10, 0.9, -0.7)

    # cold mist curling along the bottom
    for mx, my, mr in ((280, 916, 90), (470, 928, 120), (680, 916, 100), (820, 928, 70)):
        cv.ellipse(mx, my, mr, 20, C("#eaf9ff"))
    for mx, my, mr in ((360, 902, 60), (580, 906, 74), (760, 900, 54)):
        cv.ellipse(mx, my, mr, 14, C("#ffffff"))

    # vignette corners (posterised)
    for inset, col in ((0, "#070b1c"),):
        cv.rect(0, 0, W, 10, C(col))
        cv.rect(0, H - 10, W, 10, C(col))

    return cv


def encode_png(w, h, rgb):
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def render_bytes():
    cv = paint()
    w, h, rgb = cv.downscale()
    return encode_png(w, h, rgb)


MAX_BYTES = 1_048_576  # gate: at most 1 MiB, at most 1024x1024, PNG or JPEG


def verify():
    """Regenerate twice and check the gate: format, size, dimensions, and
    byte-identical output across runs. Returns 0 on success."""
    first = render_bytes()
    second = render_bytes()
    checks = []
    checks.append(("deterministic (two renders byte-identical)", first == second))
    checks.append(("PNG signature", first[:8] == b"\x89PNG\r\n\x1a\n"))
    checks.append(("IHDR chunk first", first[12:16] == b"IHDR"))
    width, height = struct.unpack(">II", first[16:24])
    checks.append((f"dimensions {width}x{height} within 1024x1024",
                   0 < width <= 1024 and 0 < height <= 1024))
    checks.append((f"size {len(first)} bytes within 1 MiB",
                   len(first) <= MAX_BYTES))
    checks.append(("IEND trailer present", first[-12:-8] == b"\x00\x00\x00\x00"
                   and first[-8:-4] == b"IEND"))
    # every chunk CRC must validate, so the PNG is whole
    pos, crc_ok = 8, True
    while pos < len(first):
        (length,) = struct.unpack(">I", first[pos:pos + 4])
        tag = first[pos + 4:pos + 8]
        (crc,) = struct.unpack(">I", first[pos + 8 + length:pos + 12 + length])
        crc_ok = crc_ok and (zlib.crc32(tag + first[pos + 8:pos + 8 + length])
                             & 0xFFFFFFFF) == crc
        pos += 12 + length
    checks.append(("all chunk CRCs valid", crc_ok and pos == len(first)))
    ok = True
    for name, passed in checks:
        print(f"{'PASS' if passed else 'FAIL'}  {name}")
        ok = ok and passed
    print(f"sha256 {hashlib.sha256(first).hexdigest()}")
    print("verify:", "OK" if ok else "FAILED")
    return 0 if ok else 1


def main(argv):
    if "--verify" in argv:
        return verify()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    data = render_bytes()
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as fh:
        fh.write(data)
    print(f"wrote {path} ({len(data)} bytes, {W}x{H} PNG)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
