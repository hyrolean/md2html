# -*- coding: utf-8 -*-
"""Pillow 無しで markdown アイコンの .ico を生成するスクリプト。

描画: 512x512 でレンダリング → ボックスフィルタで縮小 → 32bpp BMP を ICO に格納。
サイズ: 16 / 24 / 32 / 48 / 64 / 128 / 256
"""
import math
import os
import struct

SS = 512                      # 描画解像度（縮小前提のスーパーサンプリング）
SIZES = [16, 24, 32, 48, 64, 128, 256]

BLUE = (0x2F, 0x6D, 0xF6)
WHITE = (255, 255, 255)
LINE = (0xC0, 0xCC, 0xDE)
FLAP = (0xE6, 0xEC, 0xF5)
PAGE_L, PAGE_T, PAGE_R, PAGE_B = 64, 32, 448, 480
RAD = 44
CUT = 122                     # 折り返し corner の大きさ


def seg(x, y, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / l2))
    return math.hypot(x - (ax + t * dx), y - (ay + t * dy))


def rr_sdf(x, y, l, t, r, b, rad):
    qx = abs(x - (l + r) / 2) - ((r - l) / 2 - rad)
    qy = abs(y - (t + b) / 2) - ((b - t) / 2 - rad)
    ax, ay = max(qx, 0.0), max(qy, 0.0)
    return math.hypot(ax, ay) + min(max(qx, qy), 0.0) - rad


def tri_sdf(x, y, pts):
    """凸三角形の外側距離（負値=内側）。AA 用途の近似。"""
    cx = sum(p[0] for p in pts) / 3.0
    cy = sum(p[1] for p in pts) / 3.0
    best = None
    for i in range(3):
        ax, ay = pts[i]
        bx, by = pts[(i + 1) % 3]
        ex, ey = bx - ax, by - ay
        ln = math.hypot(ex, ey) or 1.0
        nx, ny = -ey / ln, ex / ln
        if nx * (cx - ax) + ny * (cy - ay) < 0:      # 法線を重心側へ向ける
            nx, ny = -nx, -ny
        d = (x - ax) * nx + (y - ay) * ny            # 単位法線なので距離そのもの
        best = d if best is None else min(best, d)
    return -best


def cov(d, w=0.75):
    """SDF → 0..1 のカバー率"""
    v = 0.5 - d / w
    return 0.0 if v <= 0 else (1.0 if v >= 1 else v)


def strokes(x, y):
    """Markdown マーク（M と下向き矢印）のカバー率"""
    w = 40.0
    m = [(112, 348, 112, 196), (112, 196, 205, 300), (205, 300, 298, 196), (298, 196, 298, 348)]
    d = min(seg(x, y, *s) for s in m) - w / 2
    ax, ay = 372, 196                         # 矢印の軸
    d2 = seg(x, y, ax, ay, ax, 306) - w / 2
    tri = tri_sdf(x, y, [(ax - 46, 292), (ax + 46, 292), (ax, 356)])
    return max(cov(min(d, d2)), cov(tri))


def render():
    px = [0] * (SS * SS * 4)                  # 非 premultiplied RGBA
    for y in range(SS):
        for x in range(SS):
            page = cov(rr_sdf(x, y, PAGE_L, PAGE_T, PAGE_R, PAGE_B, RAD))
            if page <= 0:
                continue
            cut = tri_sdf(x, y, [(PAGE_R - CUT, PAGE_T), (PAGE_R, PAGE_T), (PAGE_R, PAGE_T + CUT)])
            if cut < -1.5:                    # 角を落とす（内側は負）
                continue
            a, col = page, WHITE
            # ページの縁
            edge = cov(abs(rr_sdf(x, y, PAGE_L, PAGE_T, PAGE_R, PAGE_B, RAD)) - 2.0)
            if edge > 0:
                col, a = LINE, page
            # 折り返し flap
            flap = tri_sdf(x, y, [(PAGE_R - CUT, PAGE_T), (PAGE_R, PAGE_T + CUT), (PAGE_R - CUT, PAGE_T + CUT)])
            fc = cov(flap)
            if fc > 0:
                a = max(a, fc * page)
                col = FLAP if fc > 0.5 else LINE
            # glyph
            g = strokes(x, y)
            if g > 0:
                ga = g * (1.0 if a < 1 else 1.0)
                col = tuple(round(g * BLUE[i] + (1 - g) * col[i]) for i in range(3))
                a = max(a, g)
            i = (y * SS + x) * 4
            px[i:i + 3] = list(col)
            px[i + 3] = round(a * 255)
    return px


def downscale(px, size):
    f = SS / size
    out = bytearray(size * size * 4)
    for oy in range(size):
        y0, y1 = int(oy * f), int(min(SS, (oy + 1) * f))
        for ox in range(size):
            x0, x1 = int(ox * f), int(min(SS, (ox + 1) * f))
            n = (y1 - y0) * (x1 - x0)
            rs = gs = bs = as_ = 0
            for yy in range(y0, y1):
                base = (yy * SS + x0) * 4
                for xx in range(x1 - x0):
                    i = base + xx * 4
                    al = px[i + 3]
                    as_ += al
                    rs += px[i] * al          # premultiplied で平均
                    gs += px[i + 1] * al
                    bs += px[i + 2] * al
            j = (oy * size + ox) * 4
            if as_:
                out[j:j + 3] = bytes([rs // as_, gs // as_, bs // as_])
                out[j + 3] = min(255, as_ // n)
    return bytes(out)


def bmp_entry(rgba, size):
    """ICO 用の 32bpp BMP（上下反転 + AND マスク）"""
    hdr = struct.pack("<IiiHHIIiiII", 40, size, size * 2, 1, 32, 0, 0, 0, 0, 0, 0)
    rows = bytearray()
    for y in range(size - 1, -1, -1):
        base = y * size * 4
        row = bytearray(size * 4)
        for x in range(size):
            i, j = base + x * 4, x * 4
            row[j] = rgba[i + 2]; row[j + 1] = rgba[i + 1]
            row[j + 2] = rgba[i]; row[j + 3] = rgba[i + 3]
        rows += row
    and_pad = (size + 31) // 32 * 4
    return hdr + bytes(rows) + b"\x00" * (and_pad * size)


def main():
    px = render()
    entries, data = [], []
    off = 6 + 16 * len(SIZES)
    for s in SIZES:
        blob = bmp_entry(downscale(px, s), s)
        entries.append(struct.pack("<BBBBHHII", s % 256, s % 256, 0, 0, 1, 32, len(blob), off))
        data.append(blob)
        off += len(blob)
    out = b"\x00\x00" + struct.pack("<H", 1) + struct.pack("<H", len(SIZES)) + b"".join(entries) + b"".join(data)
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "md2html-viewer", "markdown.ico")
    with open(path, "wb") as f:
        f.write(out)
    print("wrote", path, len(out), "bytes /", len(SIZES), "sizes:", SIZES)


if __name__ == "__main__":
    main()
