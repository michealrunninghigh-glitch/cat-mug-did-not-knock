import math, os, struct, zlib

SS = 2
W = 1024 * SS
px = bytearray(W * W * 3)
VARIANT = 1


def put(x, y, c, a=1.0):
    if 0 <= x < W and 0 <= y < W:
        i = (y * W + x) * 3
        if a >= 1.0:
            px[i], px[i + 1], px[i + 2] = c
        else:
            px[i] = int(px[i] * (1 - a) + c[0] * a)
            px[i + 1] = int(px[i + 1] * (1 - a) + c[1] * a)
            px[i + 2] = int(px[i + 2] * (1 - a) + c[2] * a)


def span(y, x0, x1, c, a=1.0):
    y = int(round(y * SS))
    if not 0 <= y < W:
        return
    x0 = max(0, int(round(x0 * SS)))
    x1 = min(W - 1, int(round(x1 * SS)))
    if x1 < x0:
        return
    if a >= 1.0:
        row = bytes(c) * (x1 - x0 + 1)
        i = (y * W + x0) * 3
        px[i:i + len(row)] = row
    else:
        for x in range(x0, x1 + 1):
            put(x, y, c, a)


def rect(x0, y0, x1, y1, c, a=1.0):
    for y in range(int(y0 * SS), int(y1 * SS)):
        span(y / SS, x0, x1, c, a)


def ellipse(cx, cy, rx, ry, c, a=1.0, rot=0.0):
    if rot == 0.0:
        for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
            t = (yy / SS - cy) / ry
            if abs(t) <= 1.0:
                dx = rx * math.sqrt(1.0 - t * t)
                span(yy / SS, cx - dx, cx + dx, c, a)
        return
    co, si = math.cos(rot), math.sin(rot)
    ext = math.sqrt((rx * co) ** 2 + (ry * si) ** 2)
    exty = math.sqrt((rx * si) ** 2 + (ry * co) ** 2)
    for yy in range(int((cy - exty) * SS), int((cy + exty) * SS) + 1):
        for xx in range(int((cx - ext) * SS), int((cx + ext) * SS) + 1):
            dx, dy = xx / SS - cx, yy / SS - cy
            u = (dx * co + dy * si) / rx
            v = (-dx * si + dy * co) / ry
            if u * u + v * v <= 1.0:
                put(xx, yy, c, a)


def poly(pts, c, a=1.0):
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
        y = yy / SS
        nodes = []
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            span(y, nodes[i], nodes[i + 1], c, a)


def seg(x1, y1, x2, y2, w, c, a=1.0):
    r = w / 2.0
    for yy in range(int((min(y1, y2) - r) * SS), int((max(y1, y2) + r) * SS) + 1):
        for xx in range(int((min(x1, x2) - r) * SS), int((max(x1, x2) + r) * SS) + 1):
            x, y = xx / SS, yy / SS
            vx, vy = x2 - x1, y2 - y1
            t = max(0.0, min(1.0, ((x - x1) * vx + (y - y1) * vy) / (vx * vx + vy * vy + 1e-9)))
            if (x - x1 - t * vx) ** 2 + (y - y1 - t * vy) ** 2 <= r * r:
                put(xx, yy, c, a)


def curve(pts, w, c, a=1.0):
    # Catmull-Rom through pts, drawn as short thick segments.
    p = [pts[0]] + list(pts) + [pts[-1]]
    prev = None
    for i in range(1, len(p) - 2):
        for j in range(17):
            t = j / 16.0
            q = []
            for k in (0, 1):
                q.append(0.5 * ((2 * p[i][k]) + (-p[i - 1][k] + p[i + 1][k]) * t +
                                (2 * p[i - 1][k] - 5 * p[i][k] + 4 * p[i + 1][k] - p[i + 2][k]) * t * t +
                                (-p[i - 1][k] + 3 * p[i][k] - 3 * p[i + 1][k] + p[i + 2][k]) * t ** 3))
            if prev is not None:
                seg(prev[0], prev[1], q[0], q[1], w, c, a)
            prev = q


def arc(cx, cy, rx, ry, a0, a1, w, c, alpha=1.0):
    pts = []
    n = max(8, int(abs(a1 - a0) * 24))
    for i in range(n + 1):
        t = a0 + (a1 - a0) * i / n
        pts.append((cx + rx * math.cos(t), cy + ry * math.sin(t)))
    for i in range(n):
        seg(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], w, c, alpha)


def blob(cx, cy, rx, ry, c, a=1.0, wob=0.16, phase=0.0):
    pts = []
    for i in range(48):
        t = i / 48.0 * 2 * math.pi
        r = 1.0 + wob * math.sin(3 * t + phase) + 0.09 * math.sin(5 * t + phase * 2)
        pts.append((cx + rx * r * math.cos(t), cy + ry * r * math.sin(t)))
    poly(pts, c, a)


def pawprint(x, y, s, rot, c, a=0.9):
    ellipse(x, y, 17 * s, 13 * s, c, a, rot)
    for dx, dy in ((-20, -13), (-7, -19), (7, -19), (20, -13)):
        co, si = math.cos(rot), math.sin(rot)
        ellipse(x + (dx * co - dy * si) * s, y + (dx * si + dy * co) * s,
                7 * s, 9 * s, c, a, rot)


# Palette
TEAL_D = (18, 74, 78)
TEAL = (27, 105, 104)
TEAL_L = (52, 140, 132)
CREAM = (250, 231, 196)
PAPER = (255, 246, 224)
WOOD = (146, 92, 52)
WOOD_D = (110, 64, 36)
WOOD_L = (178, 120, 70)
ORANGE = (238, 145, 52)
ORANGE_D = (205, 105, 32)
ORANGE_L = (252, 183, 96)
TABBY = (178, 82, 26)
BELLY = (255, 236, 205)
PINK = (244, 150, 155)
INK = (43, 32, 28)
COFFEE = (74, 40, 22)
COFFEE_L = (122, 72, 38)
RED = (205, 62, 52)
RED_D = (158, 40, 38)
GOLD = (250, 199, 84)


def background(cat_x):
    for y in range(1024):
        t = y / 1024.0
        if y < 712:
            c = tuple(int(TEAL_D[i] + (TEAL_L[i] - TEAL_D[i]) * (y / 712.0)) for i in range(3))
        else:
            c = tuple(int(WOOD_L[i] + (WOOD_D[i] - WOOD_L[i]) * ((y - 712) / 312.0)) for i in range(3))
        rect(0, y, 1024, y + 1, c)
    # wallpaper dots, kept faint
    for gy in range(70, 700, 92):
        for gx in range(56 + (gy // 92 % 2) * 46, 1024, 92):
            ellipse(gx, gy, 5, 5, CREAM, 0.13)
    if VARIANT == 2:
        # interrogation spotlight cone
        poly([(cat_x - 60, 0), (cat_x + 60, 0), (cat_x + 330, 730), (cat_x - 330, 730)], CREAM, 0.20)
        ellipse(cat_x, 724, 330, 52, CREAM, 0.22)
    elif VARIANT == 3:
        # window light bars
        for i in range(4):
            poly([(90 + i * 120, 0), (170 + i * 120, 0), (60 + i * 120, 712), (-20 + i * 120, 712)], CREAM, 0.10)
        ellipse(cat_x, 380, 310, 310, CREAM, 0.16)
    else:
        # warm halo disc behind the cat: innocence, framed
        ellipse(cat_x, 392, 322, 322, CREAM, 0.92)
        ellipse(cat_x, 392, 322, 322, GOLD, 0.0)
        arc(cat_x, 392, 322, 322, 0, 2 * math.pi, 10, GOLD, 0.85)
        ellipse(cat_x, 392, 286, 286, PAPER, 0.55)
    # table edge + planks
    rect(0, 706, 1024, 722, WOOD_D)
    rect(0, 706, 1024, 712, WOOD_L)
    for x in range(40, 1024, 170):
        seg(x, 726, x - 46, 1024, 5, WOOD_D, 0.45)
    for y in (806, 908):
        seg(0, y, 1024, y, 4, WOOD_D, 0.35)


def draw_cat(cx, glance):
    # tail curling round the side and across the front, tip dipped in coffee
    tail = [(cx + 178, 668), (cx + 262, 748), (cx + 238, 838), (cx + 110, 884), (cx - 38, 886)]
    curve(tail, 56, INK, 0.28)
    curve(tail, 46, ORANGE)
    curve([(x, y - 7) for x, y in tail], 15, ORANGE_L, 0.8)
    for tx, ty in ((cx + 252, 768), (cx + 222, 842), (cx + 128, 878)):
        seg(tx - 15, ty - 22, tx + 13, ty + 20, 16, TABBY, 0.85)
    ellipse(cx - 52, 884, 32, 21, COFFEE, 0.95, -0.25)  # coffee-dipped tail tip
    # haunches + body
    ellipse(cx - 168, 742, 108, 128, ORANGE_D)
    ellipse(cx + 168, 742, 108, 128, ORANGE_D)
    ellipse(cx, 642, 196, 232, ORANGE)
    ellipse(cx, 672, 128, 178, BELLY)
    # body stripes
    for sx, sy, ln in ((-178, 560, 54), (-190, 640, 48), (178, 560, 54), (190, 640, 48)):
        seg(cx + sx, sy, cx + sx * 0.78, sy + 26, 15, TABBY, 0.75)
    # front legs, primly together, widening into the chest
    for lx in (-54, 54):
        ellipse(cx + lx, 642, 45, 34, ORANGE)
        poly([(cx + lx - 44, 630), (cx + lx + 44, 630), (cx + lx + 30, 840),
              (cx + lx - 30, 840)], ORANGE)
        curve([(cx + lx - 42, 648), (cx + lx - 34, 740), (cx + lx - 29, 832)], 7, ORANGE_D, 0.6)
        curve([(cx + lx + 42, 648), (cx + lx + 34, 740), (cx + lx + 29, 832)], 7, ORANGE_D, 0.35)
        ellipse(cx + lx, 848, 48, 31, ORANGE_L)
        for toe in (-18, 0, 18):
            seg(cx + lx + toe, 830, cx + lx + toe, 854, 5, TABBY, 0.8)
    # one coffee splatter on the haunch: more evidence
    ellipse(cx - 196, 760, 9, 7, COFFEE, 0.8)
    ellipse(cx - 178, 782, 5, 4, COFFEE, 0.8)
    # one paw is coffee-stained: the evidence
    ellipse(cx - 52, 852, 40, 22, COFFEE, 0.88)
    ellipse(cx - 66, 842, 12, 8, COFFEE_L, 0.9)
    # ears
    poly([(cx - 168, 252), (cx - 196, 84), (cx - 58, 168)], ORANGE)
    poly([(cx + 168, 252), (cx + 196, 84), (cx + 58, 168)], ORANGE)
    poly([(cx - 158, 222), (cx - 172, 122), (cx - 88, 178)], PINK)
    poly([(cx + 158, 222), (cx + 172, 122), (cx + 88, 178)], PINK)
    # head
    ellipse(cx, 348, 202, 182, ORANGE)
    ellipse(cx - 118, 438, 74, 56, ORANGE_L, 0.65)
    ellipse(cx + 118, 438, 74, 56, ORANGE_L, 0.65)
    ellipse(cx, 452, 104, 74, BELLY, 0.95)
    # forehead tabby M
    for fx in (-72, -26, 26, 72):
        seg(cx + fx, 196, cx + fx * 0.82, 252, 14, TABBY, 0.85)
    # raised innocent brows, one higher than the other (a shrug, in brow form)
    arc(cx - 82, 288, 52, 30, math.pi * 1.12, math.pi * 1.82, 10, TABBY, 0.9)
    arc(cx + 82, 272, 52, 32, math.pi * 1.18, math.pi * 1.88, 10, TABBY, 0.9)
    # huge wide eyes, glancing away from the mug
    for ex in (-82, 82):
        ellipse(cx + ex, 356, 52, 60, (255, 255, 252))
        ellipse(cx + ex + glance * 20, 344, 30, 38, (64, 140, 92))
        ellipse(cx + ex + glance * 24, 344, 15, 27, INK)
        ellipse(cx + ex + glance * 24 - 9, 328, 9, 12, (255, 255, 255))
        ellipse(cx + ex + glance * 24 + 10, 362, 5, 6, (255, 255, 255), 0.9)
        arc(cx + ex, 356, 52, 60, math.pi * 1.02, math.pi * 1.98, 7, INK, 0.85)
    # nose + tiny flat "not me" mouth
    poly([(cx - 17, 438), (cx + 17, 438), (cx, 458)], (226, 105, 118))
    arc(cx - 20, 462, 20, 13, 0.15 * math.pi, 0.85 * math.pi, 6, INK)
    arc(cx + 20, 462, 20, 13, 0.15 * math.pi, 0.85 * math.pi, 6, INK)
    # blush + whiskers
    ellipse(cx - 142, 452, 34, 18, PINK, 0.55)
    ellipse(cx + 142, 452, 34, 18, PINK, 0.55)
    for sgn in (-1, 1):
        for wy, tilt in ((430, -16), (452, 2), (474, 20)):
            seg(cx + sgn * 92, wy, cx + sgn * 238, wy + tilt, 5, (255, 250, 238), 0.9)
    if VARIANT == 1:
        # tilted halo, slightly askew, with two sparkles
        arc(cx + 14, 108, 104, 30, 0, 2 * math.pi, 15, GOLD)
        arc(cx + 14, 108, 104, 30, math.pi * 0.9, math.pi * 1.7, 15, (255, 226, 140))
        for sx, sy, sr in ((cx - 238, 150, 20), (cx + 252, 216, 15)):
            poly([(sx, sy - sr), (sx + sr * 0.28, sy - sr * 0.28), (sx + sr, sy),
                  (sx + sr * 0.28, sy + sr * 0.28), (sx, sy + sr),
                  (sx - sr * 0.28, sy + sr * 0.28), (sx - sr, sy),
                  (sx - sr * 0.28, sy - sr * 0.28)], GOLD, 0.9)


def rot_pts(mx, my, flip, ang, pts):
    co, si = math.cos(ang), math.sin(ang)
    return [(mx + flip * (x * co - y * si), my + x * si + y * co) for x, y in pts]


def draw_mug(mx, my, flip):
    # spill first (under mug), kept distinct from the soft shadow
    ellipse(mx + 40 * flip, my + 92, 215, 44, INK, 0.16)
    blob(mx + 128 * flip, my + 84, 205, 52, COFFEE, 0.97, 0.20, 1.2)
    blob(mx + 228 * flip, my + 104, 108, 32, COFFEE, 0.95, 0.24, 3.1)
    ellipse(mx + 70 * flip, my + 68, 86, 17, COFFEE_L, 0.75)
    ellipse(mx + 168 * flip, my + 92, 52, 12, COFFEE_L, 0.55)
    for dx, dy, r in ((312, 74, 15), (362, 112, 11), (-108, 100, 12), (282, 136, 9)):
        ellipse(mx + dx * flip, my + dy, r, r * 0.55, COFFEE, 0.95)
    ang = -0.10 * flip
    # handle looped out from the base end, tilted like the mug itself
    hx, hy = mx - 96 * flip, my - 78
    arc(hx, hy, 52, 58, math.pi * 0.72, math.pi * 2.18, 27, RED_D)
    arc(hx, hy, 52, 58, math.pi * 0.85, math.pi * 1.8, 27, RED)
    # rounded cylindrical body lying on its side, tilted a few degrees
    body = [(-126, -58), (-96, -84), (52, -80), (94, -60), (98, 0), (94, 60),
            (52, 80), (-96, 84), (-126, 58), (-136, 0)]
    poly(rot_pts(mx, my, flip, ang, body), RED)
    base = rot_pts(mx, my, flip, ang, [(-128, 0)])[0]
    ellipse(base[0], base[1], 22, 62, RED_D, 1.0, ang)
    ellipse(base[0] + 3 * flip, base[1], 14, 48, (176, 52, 46), 1.0, ang)
    poly(rot_pts(mx, my, flip, ang,
                 [(18, -79), (58, -78), (96, -58), (96, 58), (58, 78), (18, 79)]), (232, 104, 88))
    # cream band + a small cream heart (the owner's favourite mug, of course)
    poly(rot_pts(mx, my, flip, ang, [(-34, -81), (-10, -80), (-10, 80), (-34, 81)]), CREAM)
    hp = rot_pts(mx, my, flip, ang, [(40, -6)])[0]
    ellipse(hp[0] - 13, hp[1] - 8, 15, 14, CREAM)
    ellipse(hp[0] + 13, hp[1] - 8, 15, 14, CREAM)
    poly([(hp[0] - 26, hp[1] - 2), (hp[0] + 26, hp[1] - 2), (hp[0], hp[1] + 34)], CREAM)
    # glossy highlight along the upper curve
    curve(rot_pts(mx, my, flip, ang, [(-108, -58), (-30, -70), (62, -62)]), 13, (255, 190, 170), 0.8)
    # open rim facing the cat, coffee still inside the lip
    rim = rot_pts(mx, my, flip, ang, [(100, 0)])[0]
    ellipse(rim[0], rim[1], 36, 70, CREAM, 1.0, ang)
    ellipse(rim[0] + 4 * flip, rim[1], 27, 58, COFFEE, 1.0, ang)
    ellipse(rim[0] + 9 * flip, rim[1] - 18, 12, 26, COFFEE_L, 0.85, ang)
    # drip running from lip into the puddle
    curve([(rim[0] + 14 * flip, rim[1] + 36), (mx + 150 * flip, my + 66),
           (mx + 186 * flip, my + 86)], 13, COFFEE)


def scene():
    if VARIANT == 2:
        cat_x, mug_x, flip, glance = 512, 742, -1, -1
    elif VARIANT == 3:
        cat_x, mug_x, flip, glance = 372, 700, -1, 1
    else:
        cat_x, mug_x, flip, glance = 676, 244, 1, 1
    background(cat_x)
    if VARIANT == 1:
        # a picture frame knocked crooked on the wall: the room itself testifies
        fx, fy = 178, 208
        poly(rot_pts(fx, fy, 1, 0.16, [(-108, -84), (108, -84), (108, 84), (-108, 84)]), WOOD_D)
        poly(rot_pts(fx, fy, 1, 0.16, [(-90, -66), (90, -66), (90, 66), (-90, 66)]), PAPER)
        fish = rot_pts(fx, fy, 1, 0.16, [(-52, 0), (-6, -30), (44, 0), (-6, 30)])
        poly(fish, TEAL)
        poly(rot_pts(fx, fy, 1, 0.16, [(40, 0), (74, -26), (74, 26)]), TEAL_L)
        eye = rot_pts(fx, fy, 1, 0.16, [(-30, -6)])[0]
        ellipse(eye[0], eye[1], 6, 6, PAPER)
        seg(fx - 6, fy - 104, fx + 4, fy - 84, 5, INK, 0.6)
    # soft contact shadows
    ellipse(cat_x, 890, 272, 40, INK, 0.18)
    draw_mug(mug_x, 792, flip)
    draw_cat(cat_x, glance)
    if VARIANT != 3:
        # coffee paw-print trail in the foreground: spill -> cat.
        # The prosecution rests.
        step = 1 if cat_x > mug_x else -1
        for i, t in enumerate((0.34, 0.58, 0.82)):
            x = mug_x + (cat_x - 110 * step - mug_x) * t
            y = 966 + (14 if i % 2 else -10)
            pawprint(x, y, 1.08 - i * 0.09, step * (0.45 if i % 2 else -0.3), COFFEE, 0.95)
    # foreground drip splashes near bottom edge for depth
    for dx, dy, r in ((120, 968, 13), (905, 952, 10), (520, 986, 8)):
        ellipse(dx, dy, r, r * 0.5, COFFEE, 0.8)
    # gentle vignette to hold the eye on the joke
    for i in range(26):
        a = 0.012 * (26 - i)
        rect(0, i * 2, 1024, i * 2 + 2, INK, a * 0.55)
        rect(0, 1022 - i * 2, 1024, 1024 - i * 2, INK, a)
        rect(i * 2, 0, i * 2 + 2, 1024, INK, a * 0.7)
        rect(1022 - i * 2, 0, 1024 - i * 2, 1024, INK, a * 0.7)


def write_png(path):
    raw = bytearray()
    for y in range(1024):
        raw.append(0)
        for x in range(1024):
            i0 = ((2 * y) * W + 2 * x) * 3
            i1 = i0 + 3
            i2 = i0 + W * 3
            i3 = i2 + 3
            for k in range(3):
                raw.append((px[i0 + k] + px[i1 + k] + px[i2 + k] + px[i3 + k] + 2) // 4)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


scene()
out = "/output/entry.png" if os.path.isdir("/output") else "entry.png"
write_png(out)
print(out)
