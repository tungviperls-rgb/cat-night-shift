#!/usr/bin/env python3
"""A cat working the 3 a.m. convenience-store shift.

Pure-stdlib, deterministic 1024x1024 PNG renderer.  The scene is drawn
at 2x and box-downsampled for smooth edges; no randomness, time, or
network access is used anywhere.
"""
import os
import struct
import zlib

S = 2                      # supersample factor
W = H = 1024
IW = IH = W * S

# palette
INK = (58, 38, 32)
TEAL_D = (18, 74, 82)
TEAL = (24, 116, 122)
TEAL_L = (64, 168, 164)
CREAM = (255, 243, 214)
WALL = (250, 226, 178)
ORANGE = (244, 154, 62)
ORANGE_D = (205, 105, 38)
ORANGE_L = (255, 190, 104)
PINK = (244, 140, 150)
NAVY = (30, 62, 96)
RED = (226, 54, 54)
WHITE = (255, 252, 244)

pix = bytearray(IW * IH * 3)


def blend(x, y, col, a=255):
    if 0 <= x < IW and 0 <= y < IH:
        i = (y * IW + x) * 3
        if a >= 255:
            pix[i], pix[i + 1], pix[i + 2] = col
        elif a > 0:
            t = a / 255.0
            pix[i] = int(pix[i] * (1 - t) + col[0] * t)
            pix[i + 1] = int(pix[i + 1] * (1 - t) + col[1] * t)
            pix[i + 2] = int(pix[i + 2] * (1 - t) + col[2] * t)


def _box(x0, y0, x1, y1):
    return (max(0, int(x0 * S)), max(0, int(y0 * S)),
            min(IW - 1, int(x1 * S)), min(IH - 1, int(y1 * S)))


def rect(x, y, w, h, col, a=255):
    x0, y0, x1, y1 = _box(x, y, x + w, y + h)
    for yy in range(y0, y1 + 1):
        for xx in range(x0, x1 + 1):
            blend(xx, yy, col, a)


def grad_rect(x, y, w, h, top, bot):
    x0, y0, x1, y1 = _box(x, y, x + w, y + h)
    span = max(1, y1 - y0)
    for yy in range(y0, y1 + 1):
        t = (yy - y0) / span
        col = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3))
        for xx in range(x0, x1 + 1):
            blend(xx, yy, col)


def ellipse(cx, cy, rx, ry, col, a=255):
    x0, y0, x1, y1 = _box(cx - rx, cy - ry, cx + rx, cy + ry)
    for yy in range(y0, y1 + 1):
        dy = (yy / S - cy) / ry
        if abs(dy) > 1:
            continue
        half = rx * (1 - dy * dy) ** 0.5
        xa, xb = int((cx - half) * S), int((cx + half) * S)
        for xx in range(max(0, xa), min(IW - 1, xb) + 1):
            blend(xx, yy, col, a)


def rrect(x, y, w, h, r, col, a=255):
    x0, y0, x1, y1 = _box(x, y, x + w, y + h)
    for yy in range(y0, y1 + 1):
        fy = yy / S
        for xx in range(x0, x1 + 1):
            fx = xx / S
            qx = min(max(fx, x + r), x + w - r)
            qy = min(max(fy, y + r), y + h - r)
            if (fx - qx) ** 2 + (fy - qy) ** 2 <= r * r:
                blend(xx, yy, col, a)


def poly(pts, col, a=255):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    x0, y0, x1, y1 = _box(min(xs), min(ys), max(xs), max(ys))
    n = len(pts)
    for yy in range(y0, y1 + 1):
        fy = yy / S + 0.25
        nodes = []
        for i in range(n):
            ax, ay = pts[i]
            bx, by = pts[(i + 1) % n]
            if (ay < fy <= by) or (by < fy <= ay):
                nodes.append(ax + (fy - ay) / (by - ay) * (bx - ax))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            xa = max(x0, int(nodes[i] * S))
            xb = min(x1, int(nodes[i + 1] * S))
            for xx in range(xa, xb + 1):
                blend(xx, yy, col, a)


def line(x1, y1, x2, y2, w, col, a=255):
    r = w / 2
    x0, y0, xa, ya = _box(min(x1, x2) - r, min(y1, y2) - r,
                          max(x1, x2) + r, max(y1, y2) + r)
    dx, dy = x2 - x1, y2 - y1
    ll = dx * dx + dy * dy or 1.0
    for yy in range(y0, ya + 1):
        fy = yy / S
        for xx in range(x0, xa + 1):
            fx = xx / S
            t = max(0.0, min(1.0, ((fx - x1) * dx + (fy - y1) * dy) / ll))
            px, py = x1 + t * dx, y1 + t * dy
            if (fx - px) ** 2 + (fy - py) ** 2 <= r * r:
                blend(xx, yy, col, a)


def polyline(pts, w, col, a=255):
    for i in range(len(pts) - 1):
        line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], w, col, a)


def arc(cx, cy, rx, ry, a0, a1, w, col, alpha=255):
    import math
    steps = 60
    pts = []
    for i in range(steps + 1):
        t = a0 + (a1 - a0) * i / steps
        pts.append((cx + rx * math.cos(t), cy + ry * math.sin(t)))
    polyline(pts, w, col, alpha)


FONT = {
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    ":": ["00000", "00100", "00100", "00000", "00100", "00100", "00000"],
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "$": ["00100", "01111", "10100", "01110", "00101", "11110", "00100"],
    ".": ["00000", "00000", "00000", "00000", "00000", "00110", "00110"],
}


def text(s, x, y, scale, col):
    cx = x
    for ch in s:
        glyph = FONT.get(ch)
        if glyph:
            for row, bits in enumerate(glyph):
                for c, b in enumerate(bits):
                    if b == "1":
                        rect(cx + c * scale, y + row * scale, scale, scale, col)
        cx += 6 * scale
    return cx - x


def text_w(s, scale):
    return len(s) * 6 * scale - scale


# ---------------------------------------------------------------- scene
def shelves():
    # back-wall shelving unit
    rrect(36, 196, 952, 442, 18, TEAL_D)
    rrect(52, 212, 920, 410, 12, (255, 238, 199))
    cols = [(226, 74, 74), (245, 166, 35), (62, 160, 110), (66, 120, 205),
            (150, 96, 190), (240, 110, 160), (46, 180, 190), (235, 205, 60)]
    rows = [(232, 118), (368, 118), (504, 104)]
    for ri, (ry, rh) in enumerate(rows):
        x = 70
        i = ri * 3
        while x < 930:
            w = 44 + (i * 17) % 26
            h = rh - 14 - (i * 11) % 26
            col = cols[i % len(cols)]
            if i % 4 == 3:                       # bottle
                rrect(x + 8, ry + rh - h, w - 16, h, 9, col)
                rect(x + w // 2 - 6, ry + rh - h - 16, 12, 18, col)
                rect(x + w // 2 - 8, ry + rh - h - 24, 16, 9, INK)
                rrect(x + 13, ry + rh - h + 26, w - 26, 34, 5, WHITE, 220)
            elif i % 4 == 1:                     # can
                rrect(x, ry + rh - h + 18, w, h - 18, 7, col)
                ellipse(x + w / 2, ry + rh - h + 20, w / 2, 9, (215, 220, 224))
                rect(x + 5, ry + rh - 52, w - 10, 20, WHITE, 215)
            else:                                # snack packet
                rrect(x, ry + rh - h, w, h, 8, col)
                rect(x, ry + rh - h, w, 12, INK, 55)
                rect(x, ry + rh - 12, w, 12, INK, 55)
                ellipse(x + w / 2, ry + rh - h / 2, w * 0.30, h * 0.24, WHITE, 225)
                ellipse(x + w / 2, ry + rh - h / 2, w * 0.16, h * 0.13, col)
            x += w + 14
            i += 1
        rect(52, ry + rh, 920, 14, TEAL)
        rect(52, ry + rh, 920, 4, TEAL_L)
        for tx in range(120, 940, 150):          # price tags
            rrect(tx, ry + rh + 15, 44, 20, 4, (255, 214, 84))
            rect(tx + 7, ry + rh + 22, 30, 5, INK, 140)


def top_band():
    # fluorescent tube + glow
    ellipse(512, 58, 430, 66, (255, 250, 205), 90)
    rrect(212, 26, 600, 30, 15, WHITE)
    rrect(212, 26, 600, 30, 15, (190, 225, 225), 70)
    rect(300, 0, 10, 28, TEAL_D)
    rect(714, 0, 10, 28, TEAL_D)
    # night window, top-left, with the OPEN sign
    rrect(44, 74, 252, 150, 14, INK)
    rrect(56, 86, 228, 126, 10, (22, 36, 84))
    ellipse(238, 122, 26, 26, (255, 240, 180))
    ellipse(252, 114, 22, 22, (22, 36, 84))
    for sx, sy in [(86, 108), (128, 142), (176, 104), (104, 176), (210, 178)]:
        ellipse(sx, sy, 4, 4, WHITE, 220)
    rect(164, 86, 8, 126, INK)
    rrect(82, 150, 176, 52, 10, (30, 24, 40))
    rrect(82, 150, 176, 52, 10, (255, 120, 170), 60)
    text("OPEN", 170 - text_w("OPEN", 5) / 2, 160, 5, (255, 150, 195))
    # wall clock reading 3:00, top-right
    ellipse(884, 150, 80, 80, INK)
    ellipse(884, 150, 70, 70, WHITE)
    import math
    for k in range(12):
        t = k * math.pi / 6
        r1 = 56 if k % 3 else 50
        line(884 + r1 * math.sin(t), 150 - r1 * math.cos(t),
             884 + 62 * math.sin(t), 150 - 62 * math.cos(t), 5, INK)
    line(884, 150, 884, 102, 9, INK)             # minute hand up
    line(884, 150, 926, 150, 11, RED)            # hour hand at 3
    ellipse(884, 150, 9, 9, INK)


def cat():
    cx = 428
    # tail curling up on the left, behind the body
    polyline([(252, 700), (176, 640), (158, 520), (196, 428), (258, 396)],
             58, ORANGE)
    polyline([(252, 700), (176, 640), (158, 520), (196, 428), (258, 396)],
             58, ORANGE)
    for tx, ty in [(176, 600), (164, 512), (196, 440)]:
        line(tx - 24, ty + 12, tx + 24, ty - 12, 15, ORANGE_D)
    ellipse(262, 394, 30, 30, CREAM)
    # torso in a teal uniform vest
    ellipse(cx, 700, 252, 218, TEAL)
    ellipse(cx, 700, 252, 218, TEAL)
    poly([(cx - 96, 540), (cx + 96, 540), (cx, 700)], CREAM)      # shirt V
    poly([(cx - 150, 522), (cx - 40, 560), (cx - 96, 700), (cx - 190, 640)], NAVY)
    poly([(cx + 150, 522), (cx + 40, 560), (cx + 96, 700), (cx + 190, 640)], NAVY)
    for by in (716, 762):
        ellipse(cx, by, 10, 10, (255, 214, 84))
    # ears
    for sgn in (-1, 1):
        ex = cx + sgn * 168
        poly([(ex - 86, 300), (ex + sgn * 44, 96), (ex + 96, 268)], INK)
        poly([(ex - 74, 292), (ex + sgn * 40, 116), (ex + 84, 260)], ORANGE)
        poly([(ex - 38, 272), (ex + sgn * 34, 158), (ex + 52, 252)], PINK)
    # head
    ellipse(cx, 392, 238, 212, INK)
    ellipse(cx, 390, 230, 204, ORANGE)
    for sgn in (-1, 1):                          # cheek fluff
        poly([(cx + sgn * 196, 430), (cx + sgn * 262, 500),
              (cx + sgn * 188, 540)], ORANGE)
    ellipse(cx, 478, 150, 104, CREAM)            # muzzle / chin
    ellipse(cx - 128, 470, 58, 34, PINK, 110)    # blush
    ellipse(cx + 128, 470, 58, 34, PINK, 110)
    # tabby stripes
    for dx, ln in [(-84, 62), (-30, 78), (30, 78), (84, 62)]:
        line(cx + dx, 200, cx + dx * 0.92, 200 + ln, 17, ORANGE_D)
    for sgn in (-1, 1):
        line(cx + sgn * 214, 380, cx + sgn * 164, 392, 15, ORANGE_D)
        line(cx + sgn * 208, 436, cx + sgn * 160, 440, 15, ORANGE_D)
    # tired half-lidded eyes, glancing right at the scanner
    for sgn in (-1, 1):
        ex = cx + sgn * 96
        ellipse(ex, 392, 46, 40, WHITE)
        ellipse(ex + 14, 396, 30, 34, (146, 96, 30))
        ellipse(ex + 16, 396, 11, 27, INK)
        ellipse(ex + 22, 384, 8, 8, WHITE)
        # heavy eyelid covering the top half
        poly([(ex - 52, 356), (ex + 52, 356), (ex + 52, 392),
              (ex, 404), (ex - 52, 392)], ORANGE)
        line(ex - 52, 390, ex, 402, 9, INK)
        line(ex, 402, ex + 52, 390, 9, INK)
        arc(ex, 414, 40, 22, 0.25, 2.9, 6, ORANGE_D, 170)   # eye bag
        line(ex - 44, 340, ex + 40, 352, 11, ORANGE_D)       # droopy brow
    # nose + flat, unimpressed mouth
    poly([(cx - 24, 462), (cx + 24, 462), (cx, 492)], (219, 92, 110))
    line(cx, 492, cx, 508, 7, INK)
    line(cx - 42, 516, cx + 42, 516, 8, INK)
    line(cx + 42, 516, cx + 56, 506, 8, INK)
    # whiskers
    for sgn in (-1, 1):
        for dy, tilt in [(-16, -14), (2, 0), (20, 14)]:
            line(cx + sgn * 92, 478 + dy, cx + sgn * 226, 478 + dy + tilt,
                 5, WHITE, 200)
    # name tag
    rrect(cx - 196, 596, 168, 58, 10, INK)
    rrect(cx - 190, 602, 156, 46, 8, WHITE)
    ellipse(cx - 168, 625, 9, 9, RED)
    text("MOCHI", cx - 148, 612, 4, NAVY)


def counter_and_till():
    # counter top (perspective slab) then front panel
    poly([(0, 726), (1024, 726), (1024, 792), (0, 792)], (146, 96, 62))
    poly([(0, 726), (1024, 726), (1024, 748), (0, 748)], (196, 140, 92))
    grad_rect(0, 792, 1024, 232, TEAL, TEAL_D)
    for x in range(48, 1024, 128):
        rect(x, 812, 10, 192, TEAL_D, 120)
    # paw-print logo on the counter front
    ellipse(512, 918, 52, 42, WHITE, 200)
    for dx, dy in [(-58, -34), (-20, -52), (20, -52), (58, -34)]:
        ellipse(512 + dx, 918 + dy, 19, 25, WHITE, 200)
    # register, right
    rrect(796, 566, 196, 168, 16, INK)
    rrect(806, 576, 176, 148, 12, (52, 64, 84))
    rrect(824, 462, 168, 122, 12, INK)
    rrect(836, 474, 144, 98, 8, (168, 236, 196))
    text("$3.00", 908 - text_w("$3.00", 6) / 2, 500, 6, TEAL_D)
    rect(852, 548, 112, 9, TEAL_D, 130)
    line(908, 584, 908, 566, 16, INK)
    for r in range(3):
        for c in range(4):
            rrect(824 + c * 42, 592 + r * 40, 34, 30, 6,
                  (255, 214, 84) if (r, c) == (2, 3) else (226, 232, 238))
    # scanner with red beam, centre-right on the counter
    ellipse(706, 742, 118, 20, INK, 70)
    rrect(618, 676, 176, 62, 16, INK)
    rrect(632, 664, 148, 34, 12, (40, 52, 72))
    rrect(648, 672, 116, 18, 8, (120, 220, 235))
    for i in range(5):
        line(656 + i * 26, 696, 640 + i * 30, 640, 5, RED, 190)
    ellipse(706, 648, 74, 16, RED, 90)
    # tuna can being scanned
    rect(540, 656, 92, 66, (66, 120, 205))
    ellipse(586, 656, 46, 14, (215, 220, 224))
    ellipse(586, 656, 32, 9, (240, 180, 150))
    rect(540, 682, 92, 26, WHITE)
    poly([(566, 695), (592, 684), (592, 706)], (66, 120, 205))
    ellipse(600, 695, 13, 10, (66, 120, 205))
    ellipse(606, 692, 3, 3, WHITE)
    # coffee cup, left, steam curls
    ellipse(150, 744, 76, 16, INK, 70)
    poly([(104, 640), (196, 640), (184, 736), (116, 736)], WHITE)
    poly([(108, 676), (192, 676), (188, 714), (112, 714)], (196, 140, 92))
    rrect(98, 624, 104, 22, 9, INK)
    for sx in (132, 166):
        arc(sx, 596, 16, 26, -1.4, 1.6, 6, WHITE, 170)
    # onigiri waiting its turn
    poly([(258, 736), (322, 652), (386, 736)], WHITE)
    poly([(258, 736), (322, 652), (386, 736)], WHITE)
    rrect(296, 700, 52, 38, 6, (34, 70, 54))
    ellipse(322, 688, 10, 10, PINK)


def paws():
    # right arm reaching to the scanner, paw flat on the glass
    polyline([(596, 640), (664, 656), (706, 664)], 74, TEAL)
    polyline([(664, 656), (706, 664)], 62, ORANGE)
    ellipse(712, 662, 58, 34, ORANGE)
    ellipse(712, 662, 58, 34, ORANGE)
    for dx in (-32, -11, 11, 32):
        line(712 + dx, 640, 712 + dx, 660, 6, ORANGE_D)
    ellipse(712, 676, 30, 15, PINK, 160)
    # left paw resting by the coffee, doing the bare minimum
    polyline([(268, 664), (226, 700)], 70, TEAL)
    ellipse(216, 712, 56, 32, ORANGE)
    for dx in (-28, 0, 28):
        line(216 + dx, 692, 216 + dx, 710, 6, ORANGE_D)


def draw():
    grad_rect(0, 0, 1024, 1024, (36, 92, 104), (250, 226, 178))
    grad_rect(0, 0, 1024, 250, TEAL_D, (52, 128, 134))
    rect(0, 240, 1024, 560, WALL)
    shelves()
    top_band()
    cat()
    counter_and_till()
    paws()
    # polish pass (after viewing v1): un-truncate OPEN, fit the till
    # total inside its screen, redraw the name tag over the arm, and
    # bring the scanner's red beam in front of the paw so the joke
    # (paw beeping the tuna can at 3 a.m.) reads in one glance.
    rrect(50, 156, 158, 46, 10, (30, 24, 40))
    rrect(50, 156, 158, 46, 10, (255, 120, 170), 60)
    text("OPEN", 129 - text_w("OPEN", 4) / 2, 166, 4, (255, 150, 195))
    rrect(836, 474, 144, 98, 8, (168, 236, 196))
    text("$3.00", 908 - text_w("$3.00", 4) / 2, 502, 4, TEAL_D)
    rect(852, 548, 112, 9, TEAL_D, 130)
    rrect(232, 596, 168, 58, 10, INK)
    rrect(238, 602, 156, 46, 8, WHITE)
    ellipse(260, 625, 9, 9, RED)
    text("MOCHI", 280, 612, 4, NAVY)
    for i in range(4):
        line(648 + i * 34, 690, 566 + i * 16, 632, 6, RED, 210)
    ellipse(592, 634, 46, 14, RED, 110)
    for dx, dy in [(-52, -26), (0, -40), (52, -26)]:
        line(592 + dx * 0.55, 634 + dy * 0.55, 592 + dx, 634 + dy, 7, RED)
    # soft vignette
    for i in range(26):
        a = int(70 * (1 - i / 26))
        rect(0, i * 2, 1024, 2, INK, a // 2)
        rect(0, 1024 - i * 2 - 2, 1024, 2, INK, a)
        rect(i * 2, 0, 2, 1024, INK, a // 2)
        rect(1024 - i * 2 - 2, 0, 2, 1024, INK, a // 2)


def png_bytes():
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        row0 = (y * S) * IW * 3
        row1 = (y * S + 1) * IW * 3
        for x in range(W):
            i0 = row0 + x * S * 3
            i1 = row1 + x * S * 3
            for c in range(3):
                raw.append((pix[i0 + c] + pix[i0 + 3 + c] +
                            pix[i1 + c] + pix[i1 + 3 + c] + 2) // 4)

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data +
                struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            chunk(b"IEND", b""))


def main():
    out_dir = (os.environ.get("OUTPUT_DIR") or
               os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output")
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "entry.png"), "wb") as fh:
        fh.write(png_bytes())


if __name__ == "__main__":
    draw()
    main()
