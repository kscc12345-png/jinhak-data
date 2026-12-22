# -*- coding: utf-8 -*-
"""
viz.py — 라이트 화면의 그림. 학생 성적과 작년 컷을 한 자리에서 견준다.

휴대폰 앱(lib/ui/widgets/viz.dart)과 같은 규칙이다.
  · 컷은 늘 가운데, 오른쪽이 유리한 쪽
  · 칸이 갈리는 자리는 판정이 갈리는 자리(engine.BandCompare.steps)와 같다
  · 나 = 고른 색의 점, 컷 = 짙은 세로줄

모양은 PIL 로 세 배 크기에 그려 줄이고(테두리가 매끈하다), 글자는 캔버스가
쓴다(화면 글꼴 그대로 또렷하다). PIL 은 customtkinter 가 이미 부른다.
"""
import math
import tkinter as tk

from PIL import Image, ImageDraw, ImageTk

import uikit
from uikit import FONT

K = 3
ZONES = ["매우위험", "위험", "소신", "적정", "안정"]
FILL = {"안정": "f_safe", "적정": "f_fit", "소신": "f_try", "위험": "f_risk",
        "매우위험": "f_far", "지원불가": "f_no", "판정보류": "f_hold"}
INK = {"안정": "green", "적정": "cyan", "소신": "yellow", "위험": "orange",
       "매우위험": "red", "지원불가": "gray", "판정보류": "gray"}


def rr(d, box, r, fill, corners=None):
    """둥근 네모. 반지름이 변의 절반을 넘으면 PIL 이 예외를 낸다."""
    x0, y0, x1, y1 = (round(v) for v in box)
    if x1 <= x0 or y1 <= y0:
        return
    r = max(0, min(round(r), (x1 - x0 - 2) // 2, (y1 - y0 - 2) // 2))
    d.rounded_rectangle([x0, y0, x1, y1], r, fill=fill, corners=corners)


def gap_text(c):
    if c is None or c.gap is None:
        return ""
    v = c.fmt(abs(c.gap))
    if float(v) == 0:
        return "컷과 같음"
    return v + (" 여유" if c.gap > 0 else " 부족")


# ── 눈금 ─────────────────────────────────────────────────────────
def zones(c):
    """[(이름, 왼쪽 gap, 오른쪽 gap)] — 추정 컷에는 '안정' 이 없다."""
    span = 9.0 if c.pct else 1.2
    steps = c.steps[:3] if c.estimated else c.steps
    e = [-span] + list(steps) + [span]
    return [(ZONES[i], e[i], e[i + 1]) for i in range(len(e) - 1)]


def at(c, gap, width, pad):
    span = 9.0 if c.pct else 1.2
    return width / 2 + max(-1.0, min(1.0, gap / span)) * (width / 2 - pad)


def zone_of(c):
    """점이 놓인 칸 이름. 판정과 같아야 한다(tools/test_viz.py 가 본다)."""
    zs = zones(c)
    for i, (name, _a, b) in enumerate(zs):
        if i == len(zs) - 1 or c.gap < b:
            return name


def draw_scale(d, C, c, box, r, bg, line_h):
    """d(세 배 크기) 위에 눈금 하나. box = (왼쪽, 가운데 y, 폭) 은 화면 픽셀."""
    x0, y, w = box
    pad, h = r, line_h
    zs = zones(c)
    here = zone_of(c) if c.gap is not None else None
    for i, (name, a, b) in enumerate(zs):
        lo = 0 if i == 0 else at(c, a, w, pad) + .8
        hi = w if i == len(zs) - 1 else at(c, b, w, pad) - .8
        col = C[FILL[name]]
        if name != here:
            col = uikit.mix(col, bg, .24)
        rr(d, [(x0 + lo) * K, (y - h / 2) * K, (x0 + hi) * K, (y + h / 2) * K],
                            h / 2 * K, fill=col,
                            corners=(i == 0, i == len(zs) - 1, i == len(zs) - 1, i == 0))
    mid, tall = x0 + w / 2, r * 1.45
    rr(d, [(mid - h * .17) * K, (y - tall) * K, (mid + h * .17) * K, (y + tall) * K],
                        h * .17 * K, fill=C["text"])
    if c.gap is not None:
        k = x0 + at(c, c.gap, w, pad)
        for rad, col in ((r, C["line"]), (r * .92, "#ffffff"), (r * .6, C["accent"])):
            d.ellipse([(k - rad) * K, (y - rad) * K, (k + rad) * K, (y + rad) * K], fill=col)


class ScaleCache:
    """목록 한 줄에 들어가는 눈금 그림. 점 자리가 같으면 같은 그림을 쓴다."""

    def __init__(self, root, C, width, height):
        self.root, self.C, self.w, self.h, self.d = root, C, width, height, {}

    def get(self, c, band):
        w, h, r = self.w, self.h, self.h * .27
        if c is None:
            key = band
        else:
            key = (c.pct, c.estimated,
                   None if c.gap is None else (zone_of(c), round(at(c, c.gap, w, r))))
        if key not in self.d:
            C = self.C
            im = Image.new("RGBA", (w * K, h * K), C["card"] + "00")
            d = ImageDraw.Draw(im)
            if c is None:
                y = h / 2
                rr(d, [0, (y - h * .06) * K, w * K, (y + h * .06) * K],
                                    h * .06 * K, fill=C["line"])
            else:
                draw_scale(d, C, c, (0, h / 2, w), r, C["card"], h * .24)
            self.d[key] = ImageTk.PhotoImage(im.reduce(K), master=self.root)
        return self.d[key]


# ── 캔버스 ───────────────────────────────────────────────────────
class Chart(uikit._Light, tk.Canvas):
    """폭이 바뀌거나 색이 바뀌면 다시 그리는 캔버스. draw(self) 가 그린다.

    높이는 그리는 쪽이 정한다. 높이만 바뀐 <Configure> 는 무시한다 —
    안 그러면 그리기가 다시 그리기를 부른다.
    """

    def __init__(self, master, C, draw, height=60):
        super().__init__(master, bd=0, highlightthickness=0,
                         bg=uikit.bg_of(master), width=10)
        self.C, self._fn, self._want_h, self.W = C, draw, height, 0
        self._begin()
        self._resize()
        self.bind("<Configure>", self._on_size)

    def _on_size(self, e):
        if abs(e.width - self.W) > 1:
            self.W = e.width
            self.redraw()

    def _resize(self):
        tk.Canvas.configure(self, height=round(self._want_h * self._s))

    def set_height(self, h):
        if h != self._want_h:
            self._want_h = h
            self._resize()

    def redraw(self):
        self.delete("all")
        if self.W > 40:
            self.bg = str(self.cget("bg"))
            self._fn(self)

    def retheme(self, m):
        bg = str(self.cget("bg"))
        tk.Canvas.configure(self, bg=m.get(bg, bg))
        self.redraw()

    #  s 를 곱한 뒤의 픽셀로 받는다
    def art(self, H):
        im = Image.new("RGB", (self.W * K, H * K), self.bg)
        return im, ImageDraw.Draw(im, "RGBA")

    def put(self, im):
        self._img = ImageTk.PhotoImage(im.reduce(K), master=self)
        self.create_image(0, 0, image=self._img, anchor="nw")

    def text(self, x, y, t, size=12, bold=False, fill=None, anchor="w", **kw):
        return self.create_text(
            x, y, text=t, anchor=anchor, fill=fill or self.C["text"],
            font=uikit.px_font((FONT, size) + (("bold",) if bold else ()), self._s), **kw)


def scale_view(cv, c):
    """칸 이름까지 적는 큰 눈금(상세 화면)."""
    s, C = cv._s, cv.C
    im, d = cv.art(round(cv._want_h * s))
    r, y = 10 * s, 17 * s
    draw_scale(d, C, c, (0, y, cv.W), r, cv.bg, 9 * s)
    cv.put(im)
    here = zone_of(c) if c.gap is not None else None
    for i, (name, a, b) in enumerate(zones(c)):
        lo = 0 if i == 0 else at(c, a, cv.W, r)
        hi = cv.W if name == zones(c)[-1][0] else at(c, b, cv.W, r)
        cv.text((lo + hi) / 2, y + 25 * s, name, 11, name == here,
                C[INK[name]] if name == here else C["muted"], "center")


def _curve(pts, n=14):
    """점들을 잇는 부드러운 선(가로로 되돌아가지 않는다)."""
    out = [pts[0]]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        for i in range(1, n + 1):
            t = i / n
            e = t * t * (3 - 2 * t)
            out.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * e))
    return out


def paint_hero(cv, H, radius):
    """물감 바탕을 칠한 그림과 붓. 바탕은 크기와 색이 같으면 다시 칠하지 않는다."""
    C, W = cv.C, cv.W
    key = (W, H, radius, cv.bg, C["hero1"], C["hero2"], C["hero3"])
    if getattr(cv, "_paint_key", None) != key:
        cv._paint, cv._paint_key = _hero_paint(cv, H, radius), key
    im = cv._paint.copy()
    return im, ImageDraw.Draw(im, "RGBA")


def _hero_paint(cv, H, radius):
    C, W = cv.C, cv.W
    im, _d = cv.art(H)
    c1, c2, c3 = (uikit._rgb(C[k]) for k in ("hero1", "hero2", "hero3"))
    small = Image.new("RGB", (48, 16))
    for x in range(48):
        for y in range(16):
            t = min(1, max(0, (x / 47) * .82 + (y / 15) * .18))
            a, b, u = (c1, c2, t / .55) if t < .55 else (c2, c3, (t - .55) / .45)
            small.putpixel((x, y), tuple(round(p + (q - p) * u) for p, q in zip(a, b)))
    paint = small.resize(im.size, Image.BICUBIC)
    pd = ImageDraw.Draw(paint, "RGBA")
    for cx, cy, r in ((.93, -.1, .62), (.70, 1.28, .5)):
        x, y, r = cx * W * K, cy * H * K, r * H * K
        pd.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, 18))
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, W * K - 1, H * K - 1], radius * K, fill=255)
    im.paste(paint, (0, 0), mask)
    return im


def hero(cv, m):
    """맨 위 카드. m = dict(naesin, sys, pct, subs, trend, ok, total, univs)."""
    s, W, C = cv._s, cv.W, cv.C
    H = round(cv._want_h * s)
    im, d = paint_hero(cv, H, 22 * s)
    txt, wt, dim = [], "#ffffff", uikit.mix("#ffffff", C["hero2"], .82)

    def bar(x, y, w, h, t, a=70):
        rr(d, [x * K, (y - h / 2) * K, (x + w) * K, (y + h / 2) * K],
                            h / 2 * K, fill=(255, 255, 255, a))
        if t is not None:
            v = max(h, w * max(0, min(1, t)))
            rr(d, [x * K, (y - h / 2) * K, (x + v) * K, (y + h / 2) * K],
                                h / 2 * K, fill=wt)

    #  내신 — 눈금 시계
    cx, cy, R = 82 * s, H / 2 + 7 * s, 47 * s
    for i in range(31):
        a = math.radians(135 + 9 * i)
        d.line([(cx + R * 1.17 * math.cos(a)) * K, (cy + R * 1.17 * math.sin(a)) * K,
                (cx + R * 1.27 * math.cos(a)) * K, (cy + R * 1.27 * math.sin(a)) * K],
               fill=(255, 255, 255, 110), width=round(1.1 * s * K))
    th = 8 * s
    box = [(cx - R) * K, (cy - R) * K, (cx + R) * K, (cy + R) * K]
    d.arc(box, 135, 405, fill=(255, 255, 255, 70), width=round(th * K))
    g = m["naesin"]
    if g is not None:
        f = max(0, min(1, (m["sys"] - g) / (m["sys"] - 1)))
        end = 135 + 270 * f
        d.arc(box, 135, max(end, 136), fill=wt, width=round(th * K))
        for a, r, col in ((135, th / 2, wt), (end, th, wt), (end, th * .5, C["hero1"])):
            q = math.radians(a)
            x, y = cx + (R - th / 2) * math.cos(q), cy + (R - th / 2) * math.sin(q)
            d.ellipse([(x - r) * K, (y - r) * K, (x + r) * K, (y + r) * K], fill=col)
    txt.append((cx, cy - 4 * s, "–" if g is None else "%.2f" % g, 23, True, wt, "center"))
    txt.append((cx, cy + 17 * s, "내신 평균", 11, False, wt, "center"))

    #  오른쪽 끝 — 지원가능
    rw = 178 * s
    rx = W - rw - 26 * s
    ok, total = m["ok"], m["total"]
    txt.append((rx, 34 * s, "지원가능 · %d개 대학" % m["univs"], 12, False, wt, "w"))
    big = (rx, 68 * s, "–" if total is None else f"{ok:,}", 33, True, wt, "w")
    txt.append(big)
    bar(rx, 100 * s, rw, 7 * s, ok / total if total else None)
    txt.append((rx, 121 * s, "수능 백분위", 11, False, dim, "w"))
    txt.append((rx + rw, 121 * s, "–" if m["pct"] is None else "%.1f" % m["pct"],
                14, True, wt, "e"))

    #  과목별
    x = 172 * s
    room = rx - x - 26 * s
    if room > 150 * s and m["subs"]:
        subs = m["subs"][:5]
        sw = min(190 * s, room if room < 380 * s else room * .42)
        step = min(24 * s, (H - 40 * s) / len(subs))
        y = H / 2 - step * (len(subs) - 1) / 2
        for name, v in subs:
            txt.append((x, y, name if len(name) <= 4 else name[:3] + "…", 12, False, wt, "w"))
            bar(x + 50 * s, y, sw - 84 * s, 6 * s, (m["sys"] - v) / (m["sys"] - 1))
            txt.append((x + sw, y, "%.1f" % v, 12, True, wt, "e"))
            y += step
        x += sw + 34 * s
    #  학기별 흐름
    tr = [(i, v) for i, v in enumerate(m["trend"]) if v is not None]
    tw = rx - x - 34 * s
    if tw > 170 * s and len(tr) > 1:
        vs = [v for _i, v in tr]
        lo, hi = min(vs), max(vs)
        top, bot = 44 * s, H - 46 * s
        X = lambda i: x + 12 * s + (tw - 24 * s) * i / 5
        Y = lambda v: (top + bot) / 2 if hi == lo else top + (bot - top) * (v - lo) / (hi - lo)
        line = _curve([(X(i), Y(v)) for i, v in tr])
        base = H - 32 * s
        d.polygon([(a * K, b * K) for a, b in line]
                  + [(line[-1][0] * K, base * K), (line[0][0] * K, base * K)],
                  fill=(255, 255, 255, 38))
        d.line([(a * K, b * K) for a, b in line], fill=wt, width=round(2.4 * s * K),
               joint="curve")
        for n, (i, v) in enumerate(tr):
            last = n == len(tr) - 1
            r = (5 if last else 3.2) * s
            d.ellipse([(X(i) - r) * K, (Y(v) - r) * K, (X(i) + r) * K, (Y(v) + r) * K], fill=wt)
            if last:
                r = 2.4 * s
                d.ellipse([(X(i) - r) * K, (Y(v) - r) * K, (X(i) + r) * K, (Y(v) + r) * K],
                          fill=C["hero1"])
            txt.append((X(i), Y(v) - 15 * s, "%.1f" % v, 12 if last else 11, last, wt, "center"))
        for i in range(6):
            txt.append((X(i), H - 20 * s, "%d-%d" % (i // 2 + 1, i % 2 + 1), 11, False,
                        wt if m["trend"][i] is not None else dim, "center"))
    cv.put(im)
    ids = [cv.text(a, b, t, z, bo, col, an) for a, b, t, z, bo, col, an in txt]
    if total is not None:
        r = cv.bbox(ids[txt.index(big)])[2]
        cv.text(r + 6 * s, 76 * s, f"/ {total:,}", 12, False, wt)


def histogram(cv, bins, my, inside, total):
    """작년 내신컷 분포와 내 자리. bins[i] = 컷이 1+i/2 ~ 1.5+i/2 인 학과 수."""
    s, W, C = cv._s, cv.W, cv.C
    H = round(cv._want_h * s)
    im, d = cv.art(H)
    side = 104 * s
    w = W - side - 18 * s
    top, base = 26 * s, H - 20 * s
    X = lambda g: w * (9 - g) / 8
    hi = max(bins) or 1
    for i, n in enumerate(bins):
        if not n:
            continue
        g0, g1 = 1 + i / 2, 1.5 + i / 2
        h = max(2 * s, (base - top) * n / hi)
        l, r = X(g1) + 1.2 * s, X(g0) - 1.2 * s
        cutx = None if my is None else X(my)
        parts = [(l, r, C["accent"] if my is None or g0 >= my else C["far"])]
        if my is not None and g0 < my < g1:
            parts = [(l, cutx, C["accent"]), (cutx, r, C["far"])]
        for j, (a, b, col) in enumerate(parts):
            if b > a:
                rr(d, [a * K, (base - h) * K, b * K, base * K],
                                    min(4 * s, h / 2, (b - a) / 2) * K, fill=col,
                                    corners=(j == 0, j == len(parts) - 1, False, False))
    d.line([0, base * K, w * K, base * K], fill=C["line"], width=round(s * K))
    if my is not None:
        x = X(my)
        d.line([x * K, 18 * s * K, x * K, base * K], fill=C["text"], width=round(2 * s * K))
        fx = max(37 * s, min(w - 37 * s, x))
        rr(d, [(fx - 37 * s) * K, 0, (fx + 37 * s) * K, 20 * s * K],
                            7 * s * K, fill=C["text"])
    rows = (("컷 안쪽", inside, "accent"), ("컷 바깥", total - inside, "far"))
    tile = (H - 8 * s) / 2
    for i, (_t, _n, col) in enumerate(rows):
        y = i * (tile + 8 * s)
        rr(d, [(W - side) * K, y * K, W * K, (y + tile) * K], 12 * s * K,
                            fill=C["card2"])
        rr(d, [(W - side + 12 * s) * K, (y + 14 * s) * K,
                             (W - side + 20 * s) * K, (y + 22 * s) * K], 2.5 * s * K, fill=C[col])
    cv.put(im)
    if my is not None:
        cv.text(fx, 10 * s, "학생 %.2f" % my, 11, True, C["card"], "center")
    for g in range(1, 10):
        cv.text(min(w - 5 * s, max(5 * s, X(g))), H - 9 * s, str(g), 10, False, C["muted"], "center")
    for i, (t, n, _c) in enumerate(rows):
        y = i * (tile + 8 * s)
        cv.text(W - side + 26 * s, y + 18 * s, t, 11, False, C["muted"])
        cv.text(W - side + 12 * s, y + tile - 17 * s, "–" if my is None else f"{n:,}", 17, True)


def band_bar(cv, cnt, order, picked, on_pick):
    """판정 분포. 이름을 누르면 그 판정만 본다."""
    s, W, C = cv._s, cv.W, cv.C
    H = round(cv._want_h * s)
    im, d = cv.art(H)
    show = [b for b in order if cnt.get(b)]
    total = sum(cnt.values())
    h, gap = 16 * s, 2 * s
    tone = lambda b: C[FILL[b]] if picked in (None, b) else uikit.mix(C[FILL[b]], cv.bg, .25)
    if show:
        room, x = W - gap * (len(show) - 1), 0.0
        for i, b in enumerate(show):
            w = max(room * cnt[b] / total, 3 * s)
            w = min(w, W - x)
            rr(d, [x * K, 0, (x + w) * K, h * K], h / 2 * K, fill=tone(b),
                                corners=(i == 0, i == len(show) - 1, i == len(show) - 1, i == 0))
            x += w + gap
    cols = 4 if W > 380 * s else 3
    cw = (W - 6 * s * (cols - 1)) / cols
    lines = -(-len(order) // cols)
    ch = min(36 * s, (H - h - 12 * s - 6 * s * (lines - 1)) / lines)
    spots = []
    for i, b in enumerate(order):
        x = (i % cols) * (cw + 6 * s)
        y = h + 12 * s + (i // cols) * (ch + 6 * s)
        if picked == b:
            rr(d, [x * K, y * K, (x + cw) * K, (y + ch) * K], 10 * s * K, fill=C["accent"])
            e = 1.4 * s
            rr(d, [(x + e) * K, (y + e) * K, (x + cw - e) * K, (y + ch - e) * K],
                                9 * s * K, fill=C["card"])
        else:
            rr(d, [x * K, y * K, (x + cw) * K, (y + ch) * K], 10 * s * K, fill=C["card2"])
        r = 4 * s
        d.ellipse([(x + 8 * s) * K, (y + ch / 2 - r) * K, (x + 8 * s + 2 * r) * K,
                   (y + ch / 2 + r) * K], fill=tone(b))
        spots.append((x, y, b))
    cv.put(im)
    for x, y, b in spots:
        n = cv.text(x + cw - 8 * s, y + ch / 2, f"{cnt.get(b, 0):,}", 12, True, None, "e")
        for size in (11, 10, 9, 8):               # 네 자리면 이름을 줄여 겹치지 않게
            t = cv.text(x + 20 * s, y + ch / 2, b, size, False, C["muted"])
            if size == 8 or cv.bbox(t)[2] <= cv.bbox(n)[0]:
                break
            cv.delete(t)

    def click(e):
        for x, y, b in spots:
            if x <= e.x <= x + cw and y <= e.y <= y + ch and cnt.get(b):
                on_pick(b)
                return

    def move(e):
        over = any(x <= e.x <= x + cw and y <= e.y <= y + ch and cnt.get(b) for x, y, b in spots)
        cv.configure(cursor="hand2" if over else "")
    cv.bind("<Button-1>", click)
    cv.bind("<Motion>", move)


def pair_bars(cv, rows):
    """영역마다 나와 작년 70%컷. rows = [(이름, 나 0~1, 컷 0~1, 나 글자, 컷 글자)]."""
    s, W, C = cv._s, cv.W, cv.C
    H = round(cv._want_h * s)
    im, d = cv.art(H)
    step = H / len(rows)
    x0, x1 = 64 * s, W - 66 * s
    for i, (_n, a, b, _x, _y) in enumerate(rows):
        y = step * (i + .5)
        for v, dy, col in ((a, -7 * s, "accent"), (b, 7 * s, "cut")):
            rr(d, [x0 * K, (y + dy - 3.5 * s) * K, x1 * K, (y + dy + 3.5 * s) * K],
                                3.5 * s * K, fill=C["card2"])
            if v is not None:
                e = x0 + max(7 * s, (x1 - x0) * max(0, min(1, v)))
                rr(d, [x0 * K, (y + dy - 3.5 * s) * K, e * K, (y + dy + 3.5 * s) * K],
                                    3.5 * s * K, fill=C[col])
    cv.put(im)
    for i, (n, _a, _b, t, u) in enumerate(rows):
        y = step * (i + .5)
        cv.text(0, y, n, 12, True)
        cv.text(W, y - 8 * s, t, 12, True, C["blue"], "e")
        cv.text(W, y + 8 * s, u, 12, True, None, "e")
