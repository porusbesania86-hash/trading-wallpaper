#!/usr/bin/env python3
"""
Daily Trading Wallpaper: generates a brand-new trading-themed wallpaper every day
(gold, NQ and BTC charts, order books, heatmaps, session clocks...) with a
trading quote, and sets it as your desktop background. Windows, macOS and Linux.

  python daily_wallpaper.py              # make today's wallpaper and set it
  python daily_wallpaper.py --install    # do that automatically every day
  python daily_wallpaper.py --uninstall  # stop the daily schedule
  python daily_wallpaper.py --random     # make a one-off random wallpaper now
  python daily_wallpaper.py --preview 7  # render the next 7 days into a folder (doesn't set)

Every day changes the style, mood (dark / light / vivid), colours, instrument and quote.
Requires Pillow:  pip install pillow
"""
import argparse
import colorsys
import datetime as dt
import copy
import functools
import math
import os
import platform
import random
import shutil
import subprocess
import sys
from pathlib import Path

try:
    from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
except ImportError:
    sys.exit("Pillow is required. Install it with:  pip install pillow")

APP = "daily-wallpaper"
KEEP_DAYS = 14
SYSTEM = platform.system()


def data_dir() -> Path:
    if SYSTEM == "Windows":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    elif SYSTEM == "Darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    d = base / APP
    d.mkdir(parents=True, exist_ok=True)
    return d


# ============================================================================= content

QUOTES = [
    ("The elements of good trading are: cutting losses, cutting losses, and cutting losses.", "Ed Seykota"),
    ("Win or lose, everybody gets what they want out of the market.", "Ed Seykota"),
    ("Losers average losers.", "Paul Tudor Jones"),
    ("Don't be a hero. Don't have an ego. Always question yourself and your ability.", "Paul Tudor Jones"),
    ("Be fearful when others are greedy and greedy when others are fearful.", "Warren Buffett"),
    ("Risk comes from not knowing what you're doing.", "Warren Buffett"),
    ("The market is a device for transferring money from the impatient to the patient.", "Warren Buffett"),
    ("It never was my thinking that made the big money for me. It always was my sitting.", "Jesse Livermore"),
    ("There is nothing new in Wall Street. Whatever happens today has happened before and will happen again.",
     "Jesse Livermore"),
    ("Anything can happen.", "Mark Douglas"),
    ("Every moment in the market is unique.", "Mark Douglas"),
    ("The goal of a successful trader is to make the best trades. Money is secondary.", "Alexander Elder"),
    ("The four most dangerous words in investing are: this time it's different.", "Sir John Templeton"),
    ("I'm only rich because I know when I'm wrong.", "George Soros"),
    ("Plan the trade. Trade the plan.", None),
    ("The trend is your friend until the end.", None),
    ("No setup, no trade.", None),
    ("Protect your capital. The profits will follow.", None),
    ("Trade what you see, not what you think.", None),
    ("The best trade is sometimes no trade at all.", None),
    ("Small losses. Big winners. Repeat.", None),
    ("Discipline is the edge.", None),
    ("Let the market come to you.", None),
    ("Respect the stop.", None),
    ("Risk first. Reward second.", None),
    ("Consistency beats intensity.", None),
    ("Your edge plays out over a hundred trades, not one.", None),
    ("Patience pays. Overtrading costs.", None),
    ("Liquidity is the magnet. Price goes where the orders are.", None),
    ("Cut losers fast. Let winners run.", None),
    ("Fear and greed are the most expensive positions you can hold.", None),
    ("One bad trade is a cost of business. One bad habit ends the business.", None),
    ("Wait for the candle to close.", None),
    ("Be a sniper, not a machine gunner.", None),
    ("Process over profits.", None),
    ("The chart doesn't care how you feel.", None),
    ("Survive first. Then thrive.", None),
    ("Green days are earned in the preparation.", None),
    ("Calm mind. Clear chart. Clean execution.", None),
    ("When in doubt, stay out.", None),
    ("Price is truth. Everything else is opinion.", None),
    ("There is always another setup.", None),
    ("Journal every trade. Your data will make you better.", None),
    ("Every loss is tuition. Learn the lesson once.", None),
    ("Size kills. Manage your risk.", None),
    ("Trade the market you have, not the one you want.", None),
]

# symbol: (decorative base price, decimals, typical bar volatility)
INSTR = {"XAUUSD": (4000, 2, 0.004), "NQ": (25000, 2, 0.004), "BTCUSD": (95000, 1, 0.011)}
FAVOURITES = list(INSTR)
TIMEFRAMES = ["M5", "M15", "H1", "H4", "D1"]


# ============================================================================= colour

def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def hsv(h, s, v):
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, clamp(s), clamp(v))
    return (int(r * 255), int(g * 255), int(b * 255))


def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def ramp(stops, t):
    t = clamp(t) * (len(stops) - 1)
    i = min(int(t), len(stops) - 2)
    return lerp(stops[i], stops[i + 1], t - i)


def luminance(c):
    return (0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]) / 255


WHITE, BLACK = (255, 255, 255), (0, 0, 0)

# (bullish hue, bearish hue) pairs, all readable as up / down
UPDOWN = [(0.38, 0.98), (0.46, 0.94), (0.50, 0.03), (0.30, 0.88), (0.42, 0.90)]
ACCENT_SCHEMES = [[0, 0.08, 0.16], [0, 0.5, 0.58], [0, 0.33, 0.67], [0, 0.12, 0.55], [0, -0.1, 0.4]]


class Theme:
    def __init__(self, rng, mood):
        self.mood = mood
        hue = rng.random()
        up_h, dn_h = rng.choice(UPDOWN)
        offs = rng.choice(ACCENT_SCHEMES)
        if mood == "dark":
            self.bg = [hsv(hue, 0.6, 0.05), hsv(hue + 0.07, 0.65, 0.14)]
            self.text = (238, 242, 252)
            s, v, acc_s, acc_v = 0.78, 1.0, 0.7, 1.0
            self.glow = True
        elif mood == "light":
            self.bg = [hsv(hue, 0.04, 0.99), hsv(hue + 0.05, 0.13, 0.92)]
            self.text = (20, 24, 36)
            s, v, acc_s, acc_v = 0.82, 0.78, 0.85, 0.85
            self.glow = False
        else:  # vivid
            self.bg = [hsv(hue, 0.92, 0.5), hsv(hue + rng.choice([0.1, -0.1, 0.18]), 0.9, 0.15)]
            self.text = WHITE
            s, v, acc_s, acc_v = 0.55, 1.0, 0.45, 1.0
            self.glow = True
        self.mid = lerp(self.bg[0], self.bg[1], 0.5)
        self.up, self.down = hsv(up_h, s, v), hsv(dn_h, s, v)
        self.acc = [hsv(hue + 0.5 + o, acc_s, acc_v) for o in offs]
        self.sub = lerp(self.text, self.mid, 0.42)
        self.grid = lerp(self.mid, self.text, 0.1)
        self.spread = [hsv(hue + 0.5 + 0.25 * i + 0.06, acc_s, acc_v) for i in range(4)]


# ============================================================================= drawing helpers

FONT_FILES = {
    "bold": ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf",
             "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/Library/Fonts/Arial Bold.ttf",
             "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
             "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"],
    "regular": ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf",
                "/System/Library/Fonts/Supplemental/Arial.ttf", "/Library/Fonts/Arial.ttf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"],
    "serif": ["C:/Windows/Fonts/georgiai.ttf", "/System/Library/Fonts/Supplemental/Georgia Italic.ttf",
              "/Library/Fonts/Georgia Italic.ttf",
              "/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf"],
    "mono": ["C:/Windows/Fonts/consolab.ttf", "C:/Windows/Fonts/consola.ttf",
             "/System/Library/Fonts/Menlo.ttc", "/System/Library/Fonts/Monaco.ttf",
             "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
             "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf"],
}
FC_PATTERNS = {"bold": "sans:bold", "regular": "sans", "serif": "serif:italic", "mono": "monospace:bold"}


@functools.lru_cache(maxsize=None)
def font_path(kind):
    for p in FONT_FILES[kind]:
        if os.path.exists(p):
            return p
    if shutil.which("fc-match"):
        r = subprocess.run(["fc-match", "-f", "%{file}", FC_PATTERNS[kind]], capture_output=True, text=True)
        if r.returncode == 0 and os.path.exists(r.stdout.strip()):
            return r.stdout.strip()
    return None


@functools.lru_cache(maxsize=None)
def font(kind, size):
    size = max(6, int(size))
    p = font_path(kind)
    if p:
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            pass
    return ImageFont.load_default(size)


def gradient(w, h, stops):
    line = Image.new("RGB", (1, h))
    px = line.load()
    for y in range(h):
        px[0, y] = ramp(stops, y / max(1, h - 1))
    return line.resize((w, h), Image.NEAREST)


def soft_shape(img, draw_fn, color, blur, opacity=255, k=4):
    """Paint a blurred shape (drawn at 1/k resolution for speed) onto img."""
    w, h = img.size
    m = Image.new("L", (max(1, w // k), max(1, h // k)), 0)
    draw_fn(ImageDraw.Draw(m), k, opacity)
    m = m.filter(ImageFilter.GaussianBlur(max(0.5, blur / k))).resize((w, h), Image.BILINEAR)
    img.paste(color, (0, 0, w, h), m)


def add_glow(img, layer, radius, strength=0.85):
    w, h = img.size
    k = 8
    g = layer.resize((w // k, h // k), Image.BILINEAR).filter(ImageFilter.GaussianBlur(radius / k))
    g = g.point(lambda v: int(v * strength)).resize((w, h), Image.BILINEAR)
    return ImageChops.screen(img, g)


def fill_alpha(img, draw_fn, color, alpha):
    """Draw a shape with translucent fill (draw_fn draws into an L mask)."""
    m = Image.new("L", img.size, 0)
    draw_fn(ImageDraw.Draw(m), alpha)
    img.paste(color, (0, 0) + img.size, m)


def fade_fill(img, poly, color, top, bottom, alpha=150):
    """Fill a polygon with colour fading out from `top` to `bottom` (area-chart look)."""
    w, h = img.size
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).polygon(poly, fill=255)
    fade = Image.linear_gradient("L").rotate(180).resize((w, max(1, int(bottom - top))))
    f = Image.new("L", (w, h), 0)
    f.paste(fade.point(lambda v: v * alpha // 255), (0, int(top)))
    img.paste(color, (0, 0, w, h), ImageChops.multiply(m, f))


def dashed(d, p0, p1, color, width, dash, gap):
    (x0, y0), (x1, y1) = p0, p1
    length = math.hypot(x1 - x0, y1 - y0)
    if not length:
        return
    ux, uy = (x1 - x0) / length, (y1 - y0) / length
    t = 0
    while t < length:
        e = min(t + dash, length)
        d.line([(x0 + ux * t, y0 + uy * t), (x0 + ux * e, y0 + uy * e)], fill=color, width=width)
        t += dash + gap


def tri(d, x, y, size, up, color):
    if up:
        d.polygon([(x - size, y + size * 0.8), (x + size, y + size * 0.8), (x, y - size * 0.8)], fill=color)
    else:
        d.polygon([(x - size, y - size * 0.8), (x + size, y - size * 0.8), (x, y + size * 0.8)], fill=color)


def fmt(p, dec):
    return f"{p:,.{dec}f}"


# ============================================================================= market data (synthetic)

def ohlc(rng, n, start, vol, bias=0.0):
    bars, p, drift = [], start, rng.gauss(0, vol * 0.4) + bias
    for _ in range(n):
        if rng.random() < 0.08:
            drift = rng.gauss(0, vol * 0.5) + bias
        o = p
        c = o * (1 + drift + rng.gauss(0, vol))
        hi = max(o, c) * (1 + abs(rng.gauss(0, vol * 0.55)))
        lo = min(o, c) * (1 - abs(rng.gauss(0, vol * 0.55)))
        bars.append((o, hi, lo, c, abs(c - o) / o / vol + rng.uniform(0.2, 1.2)))
        p = c
    return bars


def bridge(rng, a, b, n, vol):
    """Random walk from a to b in n steps."""
    walk = [0.0]
    for _ in range(n - 1):
        walk.append(walk[-1] + rng.gauss(0, vol))
    return [a + (b - a) * i / (n - 1) + walk[i] - walk[-1] * i / (n - 1) for i in range(n)]


def ema(vals, k):
    a, out = 2 / (k + 1), []
    for v in vals:
        out.append(v if not out else out[-1] + a * (v - out[-1]))
    return out


# ============================================================================= styles
# Each style returns (image, quote_placement, eyebrow_text)

class Ctx:
    def __init__(self, w, h, rng, theme, sym, tf, phone=False):
        self.w, self.h, self.rng, self.T, self.sym, self.tf = w, h, rng, theme, sym, tf
        self.phone = phone
        self.s = w / 820 if phone else h / 1080
        self.base, self.dec, self.vol = INSTR[sym]


def st_candles(C):
    """Neon candlestick chart with EMAs, volume, signals and a last-price tag."""
    w, h, rng, T, s = C.w, C.h, C.rng, C.T, C.s
    img = gradient(w, h, T.bg)
    d = ImageDraw.Draw(img)
    layer = Image.new("RGB", (w, h))
    ld = ImageDraw.Draw(layer)
    n = rng.randint(55, 95)
    for _ in range(25):  # keep the top-left clear for the quote: want a market that rises
        bars = ohlc(rng, n, C.base, C.vol, bias=C.vol * rng.uniform(0.25, 0.45))
        lo_, hi_ = min(b[2] for b in bars), max(b[1] for b in bars)
        if max(b[1] for b in bars[:int(n * 0.45)]) < lo_ + 0.55 * (hi_ - lo_):
            break
    L, R, TOP, BOT, VB = 0.03 * w, (0.8 if C.phone else 0.9) * w, 0.14 * h, 0.76 * h, 0.93 * h
    lo, hi = min(b[2] for b in bars), max(b[1] for b in bars)
    pad = (hi - lo) * 0.06
    Y = lambda p: BOT - (p - lo + pad) / (hi - lo + 2 * pad) * (BOT - TOP)
    step = (R - L) / n
    cw = step * 0.62
    lw = max(1, int(1.2 * s))
    mf = font("mono", 15 * s)
    for i in range(7):
        y = TOP + (BOT - TOP) * i / 6
        d.line([(L, y), (R, y)], fill=T.grid, width=lw)
        price = hi + pad - (hi - lo + 2 * pad) * i / 6
        d.text((R + 14 * s, y), fmt(price, C.dec), font=mf, fill=T.sub, anchor="lm")
    for i in range(0, n, 12):
        x = L + step * (i + 0.5)
        d.line([(x, TOP), (x, VB)], fill=T.grid, width=lw)
    hollow = rng.random() < 0.3
    vmax = max(b[4] for b in bars)
    for i, (o, hh, ll, c, v) in enumerate(bars):
        x = L + step * (i + 0.5)
        col = T.up if c >= o else T.down
        top, bot = Y(max(o, c)), Y(min(o, c))
        if bot - top < 2 * s:
            bot = top + 2 * s
        for dd in (d, ld):
            dd.line([(x, Y(hh)), (x, top)], fill=col, width=max(1, int(1.6 * s)))
            dd.line([(x, bot), (x, Y(ll))], fill=col, width=max(1, int(1.6 * s)))
            if hollow and c >= o:
                dd.rectangle([x - cw / 2, top, x + cw / 2, bot], outline=col, width=max(1, int(2 * s)))
            else:
                dd.rectangle([x - cw / 2, top, x + cw / 2, bot], fill=col)
        vh = (VB - BOT - 0.03 * h) * v / vmax
        d.rectangle([x - cw / 2, VB - vh, x + cw / 2, VB], fill=lerp(col, T.mid, 0.55))
    closes = [b[3] for b in bars]
    for k, col in zip((20, 50), T.acc):
        pts = [(L + step * (i + 0.5), Y(v)) for i, v in enumerate(ema(closes, k))]
        for dd in (d, ld):
            dd.line(pts, fill=col, width=max(1, int(2.6 * s)), joint="curve")
    # buy / sell signals at swing points
    sf = font("mono", 13 * s)
    for i in range(6, n - 6):
        win = bars[i - 6:i + 7]
        if bars[i][2] == min(b[2] for b in win) and rng.random() < 0.6:
            x, y = L + step * (i + 0.5), Y(bars[i][2]) + 22 * s
            tri(d, x, y, 9 * s, True, T.up)
            d.text((x, y + 22 * s), "BUY", font=sf, fill=T.up, anchor="mm")
        if bars[i][1] == max(b[1] for b in win) and rng.random() < 0.6:
            x, y = L + step * (i + 0.5), Y(bars[i][1]) - 22 * s
            tri(d, x, y, 9 * s, False, T.down)
            d.text((x, y - 22 * s), "SELL", font=sf, fill=T.down, anchor="mm")
    last = bars[-1]
    col = T.up if last[3] >= last[0] else T.down
    y = Y(last[3])
    dashed(d, (L, y), (R, y), col, max(1, int(1.5 * s)), 8 * s, 6 * s)
    tf_ = font("mono", 16 * s)
    label = fmt(last[3], C.dec)
    tw = d.textlength(label, font=tf_)
    d.rectangle([R + 6 * s, y - 14 * s, R + 22 * s + tw, y + 14 * s], fill=col)
    d.text((R + 14 * s, y), label, font=tf_, fill=T.bg[0] if T.mood != "light" else WHITE, anchor="lm")
    if T.glow:
        img = add_glow(img, layer, 16 * s)
    return img, "top-left", f"{C.sym} · {C.tf}"


def st_fib(C):
    """Glowing price line with Fibonacci retracement and the golden pocket."""
    w, h, rng, T, s = C.w, C.h, C.rng, C.T, C.s
    img = gradient(w, h, T.bg)
    d = ImageDraw.Draw(img)
    v = C.vol * C.base
    lo, hi = C.base, C.base * (1 + C.vol * rng.uniform(14, 22))
    rng_ = hi - lo
    ret = hi - 0.618 * rng_ + rng.uniform(-0.02, 0.03) * rng_
    n1, n2, n3, n4 = 30, rng.randint(60, 80), rng.randint(30, 45), rng.randint(35, 55)
    series = (bridge(rng, lo + 0.45 * rng_, lo, n1, v)[:-1] + bridge(rng, lo, hi, n2, v * 1.2)[:-1]
              + bridge(rng, hi, ret, n3, v)[:-1] + bridge(rng, ret, hi + 0.2 * rng_, n4, v * 1.2))
    n = len(series)
    L, R, TOP, BOT = 0.0, 0.86 * w, 0.16 * h, 0.86 * h
    pmin, pmax = min(series), max(series)
    pad = (pmax - pmin) * 0.12
    Y = lambda p: BOT - (p - pmin + pad) / (pmax - pmin + 2 * pad) * (BOT - TOP)
    X = lambda i: L + (R - L) * i / (n - 1)
    pts = [(X(i), Y(p)) for i, p in enumerate(series)]
    line_col = T.acc[0]
    fade_fill(img, pts + [(R, h), (L, h)], line_col, min(p[1] for p in pts), h, alpha=110)
    # levels
    i_lo, i_hi = n1 - 1, n1 + n2 - 2
    x0 = X(i_lo)
    lf = font("mono", 15 * s)
    gp_top, gp_bot = Y(hi - 0.618 * rng_), Y(hi - 0.65 * rng_)
    gold = hsv(0.12, 0.75, 1.0) if T.mood != "light" else hsv(0.11, 0.9, 0.8)
    fill_alpha(img, lambda m, a: m.rectangle([x0, gp_top, w, gp_bot], fill=a), gold, 70)
    levels = [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1, -0.272]
    for j, lv in enumerate(levels):
        p = hi - lv * rng_
        y = Y(p)
        col = gold if lv in (0.618, 0.5) else ramp(T.acc, j / len(levels))
        dashed(d, (x0, y), (w, y), col, max(1, int(1.4 * s)), 10 * s, 7 * s)
        name = "1.272" if lv < 0 else f"{lv:g}"
        d.text((w - 14 * s, y - 6 * s), f"{name}  ({fmt(p, C.dec)})", font=lf, fill=col, anchor="rb")
    d.text((w - 14 * s, gp_bot + 8 * s), "GOLDEN POCKET", font=font("bold", 13 * s), fill=gold, anchor="rt")
    layer = Image.new("RGB", (w, h))
    for dd in (d, ImageDraw.Draw(layer)):
        dd.line(pts, fill=line_col, width=max(2, int(3.4 * s)), joint="curve")
    # bounce marker
    i_b = n1 + n2 + n3 - 3
    bx, by = X(i_b), Y(series[i_b])
    for dd in (d, ImageDraw.Draw(layer)):
        dd.ellipse([bx - 18 * s, by - 18 * s, bx + 18 * s, by + 18 * s], outline=gold, width=max(1, int(2.5 * s)))
        dd.ellipse([bx - 6 * s, by - 6 * s, bx + 6 * s, by + 6 * s], fill=gold)
    ex, ey = pts[-1]
    d.ellipse([ex - 7 * s, ey - 7 * s, ex + 7 * s, ey + 7 * s], fill=T.text)
    if T.glow:
        img = add_glow(img, layer, 18 * s)
    return img, "top-left", f"{C.sym} · {C.tf} · FIB RETRACEMENT"


def st_depth(C):
    """Order-book depth chart with bid / ask ladders."""
    w, h, rng, T, s = C.w, C.h, C.rng, C.T, C.s
    img = gradient(w, h, T.bg)
    d = ImageDraw.Draw(img)
    levels = 70
    tick = C.base * C.vol * 0.06
    mid = C.base

    def book():
        cum, out = 0, []
        for i in range(levels):
            q = rng.expovariate(1) * (1 + i * 0.04)
            if rng.random() < 0.05:
                q *= rng.uniform(4, 9)  # liquidity wall
            cum += q
            out.append(cum)
        return out
    bids, asks = book(), book()
    mx = max(bids[-1], asks[-1])
    cx, half, TOP, BOT = w / 2, w * 0.47, 0.42 * h, 0.85 * h
    Y = lambda q: BOT - q / mx * (BOT - TOP)
    for side, data, col in ((-1, bids, T.up), (1, asks, T.down)):
        pts = [(cx + side * 6 * s, BOT)]
        for i, q in enumerate(data):
            x0 = cx + side * (6 * s + half * i / levels)
            x1 = cx + side * (6 * s + half * (i + 1) / levels)
            pts += [(x0, Y(q)), (x1, Y(q))]
        pts.append((pts[-1][0], BOT))
        fade_fill(img, pts, col, TOP, BOT, alpha=150)
        layer = Image.new("RGB", (w, h))
        for dd in (d, ImageDraw.Draw(layer)):
            dd.line(pts[1:-1], fill=col, width=max(2, int(3 * s)))
        if T.glow:
            img = add_glow(img, layer, 14 * s)
            d = ImageDraw.Draw(img)
    d.line([(0, BOT), (w, BOT)], fill=T.grid, width=max(1, int(1.5 * s)))
    mf = font("mono", 14 * s)
    for i in range(20 if C.phone else 10, levels + 1, 20 if C.phone else 10):
        for side in (-1, 1):
            x = cx + side * (6 * s + half * i / levels)
            d.line([(x, BOT), (x, BOT + 8 * s)], fill=T.sub, width=max(1, int(s)))
            d.text((x, BOT + 22 * s), fmt(mid + side * i * tick, C.dec), font=mf, fill=T.sub, anchor="mm")
    dashed(d, (cx, TOP - 0.06 * h), (cx, BOT), T.text, max(1, int(1.5 * s)), 6 * s, 6 * s)
    bf = font("mono", 18 * s)
    label = f"MID {fmt(mid, C.dec)}"
    tw = d.textlength(label, font=bf)
    d.rounded_rectangle([cx - tw / 2 - 14 * s, BOT + 44 * s, cx + tw / 2 + 14 * s, BOT + 80 * s],
                        radius=8 * s, fill=T.acc[0])
    d.text((cx, BOT + 62 * s), label, font=bf, fill=BLACK if luminance(T.acc[0]) > 0.5 else WHITE, anchor="mm")
    hf = font("bold", 20 * s)
    d.text((0.04 * w, TOP - 0.02 * h), "BIDS", font=hf, fill=T.up, anchor="ls")
    d.text((0.96 * w, TOP - 0.02 * h), "ASKS", font=hf, fill=T.down, anchor="rs")
    # ladders
    rf = font("mono", 14 * s)
    for r in range(8):
        y = TOP - 0.06 * h - (8 - r) * 22 * s
        bp, ap = mid - (r + 1) * tick, mid + (8 - r) * tick
        d.text((0.04 * w, y), f"{fmt(bp, C.dec):>12}  {bids[r]:7.2f}", font=rf, fill=lerp(T.up, T.mid, r * 0.06), anchor="lm")
        d.text((0.96 * w, y), f"{asks[7 - r]:7.2f}  {fmt(ap, C.dec):>12}", font=rf,
               fill=lerp(T.down, T.mid, (7 - r) * 0.06), anchor="rm")
    return img, "top-center", f"{C.sym} · ORDER BOOK DEPTH"


HEAT_TF = [("D1", 5), ("H4", 4), ("H1", 3), ("W1", 3), ("M15", 2), ("M5", 1.5)]
TF_HOURS = {"M5": 1 / 12, "M15": 0.25, "H1": 1, "H4": 4, "D1": 24, "W1": 120}


def split_rects(items, x, y, w, h, out):
    if len(items) == 1:
        out.append((items[0], x, y, w, h))
        return
    total, acc, k = sum(v for _, v in items), 0, 0
    for k, (_, v) in enumerate(items):
        if acc + v / 2 >= total / 2 and k > 0:
            break
        acc += v
    a, b = items[:k], items[k:]
    f = sum(v for _, v in a) / total
    if w >= h:
        split_rects(a, x, y, w * f, h, out)
        split_rects(b, x + w * f, y, w * (1 - f), h, out)
    else:
        split_rects(a, x, y, w, h * f, out)
        split_rects(b, x, y + h * f, w, h * (1 - f), out)


def st_heatmap(C):
    """Multi-timeframe heatmap: gold, NQ and BTC across M5 to W1."""
    w, h, rng, T, s = C.w, C.h, C.rng, C.T, C.s
    img = gradient(w, h, T.bg)
    d = ImageDraw.Draw(img)
    neutral = lerp(T.mid, T.text, 0.12)
    gap = 4 * s
    X0, Y0, W0, H0 = (0.04 * w, 0.03 * h, 0.92 * w, 0.94 * h) if C.phone else (0.42 * w, 0.07 * h, 0.55 * w, 0.86 * h)
    syms = list(INSTR)
    rng.shuffle(syms)
    band = H0 / len(syms)
    for b, sym in enumerate(syms):
        by = Y0 + b * band
        d.text((X0 + gap, by + 14 * s), sym, font=font("bold", 24 * s), fill=T.text, anchor="lt")
        items = [(tf, wt * rng.uniform(0.8, 1.2)) for tf, wt in HEAT_TF]
        items.sort(key=lambda t: -t[1])
        rects = []
        split_rects(items, X0, by + 48 * s, W0, band - 60 * s, rects)
        bias = rng.gauss(0, 0.6)
        for (tf, _), x, y, rw, rh in rects:
            sigma = C_VOL[sym] * math.sqrt(TF_HOURS[tf])
            chg = rng.gauss(bias * sigma, sigma)
            t = clamp(abs(chg) / (2 * sigma))
            col = lerp(neutral, T.up if chg >= 0 else T.down, 0.25 + 0.75 * t)
            d.rounded_rectangle([x + gap, y + gap, x + rw - gap, y + rh - gap], radius=8 * s, fill=col)
            tc = (15, 15, 20) if luminance(col) > 0.62 else WHITE
            size = clamp(min(rw, rh) * 0.26, 12 * s, 54 * s)
            cx_, cy_ = x + rw / 2, y + rh / 2
            d.text((cx_, cy_ - size * 0.35), tf, font=font("bold", size), fill=tc, anchor="mm")
            d.text((cx_, cy_ + size * 0.55), f"{chg:+.2f}%", font=font("mono", size * 0.6), fill=tc, anchor="mm")
    return img, "left", "GOLD · NQ · BTC · MULTI-TIMEFRAME"


C_VOL = {"XAUUSD": 0.35, "NQ": 0.4, "BTCUSD": 0.9}  # rough % move per hour, for the heatmap


def st_matrix(C):
    """Digital rain of prices and tickers, with ticker-tape bands."""
    w, h, rng, T, s = C.w, C.h, C.rng, C.T, C.s
    bg = T.bg if T.mood != "vivid" else [lerp(T.bg[1], BLACK, 0.4), T.bg[1]]
    img = gradient(w, h, bg)
    over = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(over)
    fs = 22 * s
    f = font("mono", fs)
    pool = "0123456789" * 3 + ".+-%$"
    syms = list(INSTR)
    cols = int(w / (fs * 0.95))
    for c in range(cols):
        x = c * fs * 0.95 + fs / 2
        for _ in range(rng.randint(1, 2)):
            length = rng.randint(8, 34)
            head = rng.uniform(0, h * 1.2)
            colour = rng.choice([T.up, T.up, T.down, T.acc[0], T.acc[1]])
            chars = list(rng.choice(syms)) if rng.random() < 0.25 else []
            chars += [rng.choice(pool) for _ in range(length - len(chars))]
            for k, ch in enumerate(chars):
                y = head - k * fs * 1.05
                if y < -fs or y > h + fs:
                    continue
                a = int(255 * (1 - k / length) ** 1.6)
                fillc = T.text if k == 0 else colour
                od.text((x, y), ch, font=f, fill=fillc + (a,), anchor="mm")
    if T.glow:
        glow = over.convert("RGB")
        img.paste(over, (0, 0), over)
        img = add_glow(img, glow, 12 * s, 0.7)
    else:
        img.paste(over, (0, 0), over)
    d = ImageDraw.Draw(img)
    # ticker tape bands
    for yy in ((0.245 * h, 0.862 * h) if C.phone else (0.06 * h, 0.94 * h)):
        bh = 46 * s
        fill_alpha(img, lambda m, a: m.rectangle([0, yy - bh / 2, w, yy + bh / 2], fill=a), T.bg[0], 215)
        x = -rng.uniform(0, 300 * s)
        while x < w:
            sym = rng.choice(syms)
            base, dec, vol = INSTR[sym]
            chg = rng.gauss(0, 1.1)
            col = T.up if chg >= 0 else T.down
            bf, mf = font("bold", 18 * s), font("mono", 17 * s)
            d.text((x, yy), sym, font=bf, fill=T.text, anchor="lm")
            x += d.textlength(sym, font=bf) + 12 * s
            ptxt = fmt(base * (1 + chg / 100), dec)
            d.text((x, yy), ptxt, font=mf, fill=T.sub, anchor="lm")
            x += d.textlength(ptxt, font=mf) + 16 * s
            tri(d, x, yy, 7 * s, chg >= 0, col)
            x += 14 * s
            ctxt = f"{chg:+.2f}%"
            d.text((x, yy), ctxt, font=mf, fill=col, anchor="lm")
            x += d.textlength(ctxt, font=mf) + 48 * s
    return img, "center", "LIVE TAPE · XAUUSD · NQ · BTCUSD"


def st_bigcandles(C):
    """Oversized, minimal candlestick art climbing to the right."""
    w, h, rng, T, s = C.w, C.h, C.rng, C.T, C.s
    img = gradient(w, h, T.bg)
    d = ImageDraw.Draw(img)
    layer = Image.new("RGB", (w, h))
    ld = ImageDraw.Draw(layer)
    n = rng.randint(7, 12)
    bars = ohlc(rng, n, C.base, C.vol * 3, bias=C.vol * 2.2)
    lo, hi = min(b[2] for b in bars), max(b[1] for b in bars)
    TOP, BOT = 0.12 * h, 0.92 * h
    Y = lambda p: BOT - (p - lo) / (hi - lo) * (BOT - TOP)
    L, R = 0.08 * w, 0.96 * w
    step = (R - L) / n
    cw = step * 0.5
    stops = [T.acc[0], T.acc[1], T.up]
    for i, (o, hh, ll, c, _) in enumerate(bars):
        x = L + step * (i + 0.5)
        bull = c >= o
        col = ramp(stops, i / max(1, n - 1)) if bull else T.down
        top, bot = Y(max(o, c)), Y(min(o, c))
        bot = max(bot, top + 6 * s)
        if not T.glow:
            soft_shape(img, lambda m, k, a: m.rounded_rectangle(
                [(x - cw / 2) / k, (top + 18 * s) / k, (x + cw / 2) / k, (bot + 18 * s) / k], radius=cw * 0.2 / k,
                fill=a), lerp(T.bg[1], BLACK, 0.35), 28 * s, opacity=150)
            d = ImageDraw.Draw(img)
        ww = max(2, int(cw * 0.07))
        for dd in (d, ld):
            dd.line([(x, Y(hh)), (x, Y(ll))], fill=col, width=ww)
            if bull:
                dd.rounded_rectangle([x - cw / 2, top, x + cw / 2, bot], radius=cw * 0.2, fill=col)
            else:
                dd.rounded_rectangle([x - cw / 2, top, x + cw / 2, bot], radius=cw * 0.2,
                                     fill=T.bg[1] if T.mood != "light" else T.bg[0],
                                     outline=col, width=max(2, int(cw * 0.07)))
    # trendline under the lows
    p0 = (L + step * 0.5, Y(bars[0][2]) + 30 * s)
    p1 = (L + step * (n - 0.5), Y(bars[-1][2]) + 30 * s)
    dashed(d, p0, (p1[0] + step * 0.5, p1[1] + (p1[1] - p0[1]) * 0.5 / (n - 1)), T.text,
           max(2, int(2 * s)), 14 * s, 10 * s)
    if T.glow:
        img = add_glow(img, layer, 30 * s, 0.6)
    return img, "top-left", f"{C.sym} · {C.tf} · HIGHER HIGHS, HIGHER LOWS"


SESSIONS = [("ASIA", 0, 9), ("LONDON", 8, 17), ("NEW YORK", 13, 22), ("NQ CASH", 14.5, 21)]


def st_sessions(C):
    """24-hour session clock (UTC) for gold and NQ, with the London / New York overlap."""
    w, h, rng, T, s = C.w, C.h, C.rng, C.T, C.s
    img = gradient(w, h, T.bg)
    # faint price line behind
    series = bridge(rng, C.base, C.base * (1 + rng.choice([-1, 1]) * C.vol * 20), 200, C.base * C.vol)
    pmin, pmax = min(series), max(series)
    pts = [(w * i / 199, h * 0.85 - (p - pmin) / (pmax - pmin or 1) * h * 0.55) for i, p in enumerate(series)]
    fade_fill(img, pts + [(w, h), (0, h)], T.acc[2], min(p[1] for p in pts), h, alpha=45)
    d = ImageDraw.Draw(img)
    d.line(pts, fill=lerp(T.mid, T.acc[2], 0.35), width=max(1, int(2 * s)))
    cx, cy, R = (0.36 * w, 0.5 * h, 0.33 * h) if C.phone else (0.68 * w, 0.5 * h, 0.38 * h)
    ang = lambda hr: hr * 15 - 90
    layer = Image.new("RGB", (w, h))
    ld = ImageDraw.Draw(layer)
    # overlap wedge
    fill_alpha(img, lambda m, a: m.pieslice([cx - R * 0.97, cy - R * 0.97, cx + R * 0.97, cy + R * 0.97],
                                            ang(13), ang(17), fill=a), T.acc[0], 38)
    d = ImageDraw.Draw(img)
    # dial
    mf = font("mono", 16 * s)
    for hr in range(24):
        a = math.radians(ang(hr))
        r0 = R * (1.02 if hr % 3 else 0.99)
        d.line([(cx + r0 * math.cos(a), cy + r0 * math.sin(a)),
                (cx + R * 1.06 * math.cos(a), cy + R * 1.06 * math.sin(a))], fill=T.sub, width=max(1, int(2 * s)))
        if hr % 3 == 0:
            d.text((cx + R * 1.14 * math.cos(a), cy + R * 1.14 * math.sin(a)), f"{hr:02d}", font=mf,
                   fill=T.text, anchor="mm")
    colours = T.spread
    width = R * 0.085
    lf = font("bold", 17 * s)
    for i, ((name, start, end), col) in enumerate(zip(SESSIONS, colours)):
        r = R * (0.9 - i * 0.14)
        e = end if end > start else end + 24
        box = [cx - r, cy - r, cx + r, cy + r]
        for dd in (d, ld):
            dd.arc(box, ang(start), ang(e), fill=col, width=int(width))
            for hr in (start, e):
                a = math.radians(ang(hr))
                ex, ey = cx + (r - width / 2) * math.cos(a), cy + (r - width / 2) * math.sin(a)
                dd.ellipse([ex - width / 2, ey - width / 2, ex + width / 2, ey + width / 2], fill=col)
        ly = h * 0.93 - (3 - i) * 34 * s
        lx = w * 0.965
        hhmm = lambda t: f"{int(t):02d}:{int(round(t % 1 * 60)):02d}"
        d.text((lx, ly), f"{name}  {hhmm(start)}–{hhmm(end)}", font=lf, fill=col, anchor="rm")
    d.text((cx, cy - 18 * s), "UTC", font=font("bold", 42 * s), fill=T.text, anchor="mm")
    d.text((cx, cy + 26 * s), "LDN / NY OVERLAP 13–17", font=font("mono", 15 * s), fill=T.acc[0], anchor="mm")
    d.text((cx, cy + 52 * s), "BTC NEVER SLEEPS · 24/7", font=font("mono", 15 * s), fill=T.sub, anchor="mm")
    if T.glow:
        img = add_glow(img, layer, 22 * s, 0.7)
    return img, "left", "GOLD & NQ SESSIONS · UTC (WINTER HOURS)"


STYLES = {
    "candles": st_candles,
    "fibonacci": st_fib,
    "depth": st_depth,
    "heatmap": st_heatmap,
    "tape": st_matrix,
    "bigcandles": st_bigcandles,
    "sessions": st_sessions,
}


# ============================================================================= quote overlay

def wrap(text, f, maxw, d):
    words, lines, cur = text.split(), [], ""
    for wd in words:
        t = (cur + " " + wd).strip()
        if d.textlength(t, font=f) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = wd
    lines.append(cur)
    return lines


def draw_quote(img, C, placement, eyebrow, quote, qfont, date):
    w, h, T, s = C.w, C.h, C.T, C.s
    text, author = quote
    d = ImageDraw.Draw(img)
    regions = {  # x, y, max width, align, vertical anchor
        "top-left": (0.075 * w, 0.17 * h, 0.4 * w, "left", "top"),
        "left": (0.07 * w, 0.5 * h, 0.3 * w, "left", "middle"),
        "center": (0.5 * w, 0.5 * h, 0.58 * w, "center", "middle"),
        "top-center": (0.5 * w, 0.1 * h, 0.56 * w, "center", "top"),
        "phone": (0.5 * w, 0.765 * h, 0.84 * w, "center", "middle"),
    }
    x, y, maxw, align, vert = regions[placement]
    size = 64 * s if len(text) < 40 else 54 * s if len(text) < 80 else 44 * s
    if placement == "left":
        size *= 0.85
    while True:
        qf = font(qfont, size)
        lines = wrap(text, qf, maxw, d)
        if len(lines) <= 5 or size < 22 * s:
            break
        size *= 0.9
    lh = size * 1.22
    ef = font("mono", 16 * s)
    af = font("bold", 21 * s)
    eyebrow_txt = f"{eyebrow}   |   {date.strftime('%a %d %b %Y').upper()}"
    block_h = 36 * s + len(lines) * lh + (50 * s if author else 0)
    top = y if vert == "top" else y - block_h / 2
    widths = [d.textlength(l, font=qf) for l in lines] + [d.textlength(eyebrow_txt, font=ef)]
    bw = min(max(widths), maxw)
    bx0 = x if align == "left" else x - bw / 2
    padx, pady = 0.04 * w, 0.05 * h
    soft_shape(img, lambda m, k, a: m.rounded_rectangle(
        [(bx0 - padx) / k, (top - pady) / k, (bx0 + bw + padx) / k, (top + block_h + pady) / k],
        radius=40 * s / k, fill=a), T.bg[0] if T.mood != "vivid" else lerp(T.bg[1], BLACK, 0.3),
        0.045 * h, opacity=225)
    d = ImageDraw.Draw(img)
    anchor = "la" if align == "left" else "ma"
    d.text((x, top), eyebrow_txt, font=ef, fill=T.acc[0], anchor=anchor)
    yy = top + 36 * s
    if align == "left":
        d.rectangle([x - 22 * s, yy + 6 * s, x - 16 * s, yy + len(lines) * lh - 6 * s], fill=T.acc[0])
    for line in lines:
        d.text((x, yy), line, font=qf, fill=T.text, anchor=anchor)
        yy += lh
    if author:
        d.text((x, yy + 16 * s), f"— {author}", font=af, fill=T.acc[1], anchor=anchor)
    return img


# ============================================================================= generation

def add_grain(img, amount=4):
    noise = Image.effect_noise(img.size, amount).convert("RGB")
    return ImageChops.add(img, noise, scale=1.0, offset=-128)


def plan_for(date, seed=None):
    """Everything that varies day to day, decided from the date."""
    seed = seed if seed is not None else int(date.strftime("%Y%m%d"))
    rng = random.Random(seed)
    names = list(STYLES)
    day = date.toordinal()
    order = list(range(len(QUOTES)))
    random.Random(42).shuffle(order)
    return {
        "rng": rng,
        "style": names[day % len(names)] if seed == int(date.strftime("%Y%m%d")) else rng.choice(names),
        "mood": ["dark", "vivid", "light"][(day // len(names) + day) % 3],
        "quote": QUOTES[order[day % len(QUOTES)]] if seed == int(date.strftime("%Y%m%d")) else rng.choice(QUOTES),
        "sym": rng.choice(FAVOURITES),
        "tf": rng.choice(TIMEFRAMES),
        "qfont": rng.choice(["bold", "bold", "serif"]),
    }


def render(date, size, style=None, mood=None, seed=None):
    p = plan_for(date, seed)
    style = style or p["style"]
    rng = p["rng"]
    theme = Theme(rng, mood or p["mood"])
    w, h = size
    ss = 2
    C = Ctx(w * ss, h * ss, rng, theme, p["sym"], p["tf"])
    img, placement, eyebrow = STYLES[style](C)
    img = draw_quote(img, C, placement, eyebrow, p["quote"], p["qfont"], date)
    img = img.resize((w, h), Image.LANCZOS)
    return add_grain(img), style, theme.mood


# Phone (portrait) layout: the art sits in a band below the lock-screen clock,
# the quote sits under it, and the bottom stays clear for the flashlight / camera buttons and dock.
PHONE_SIZE = (1290, 2796)  # iPhone Pro Max; other modern iPhones scale it down cleanly
PHONE_BAND = (0.25, 0.655)


def render_phone(date, size=PHONE_SIZE, style=None, mood=None, seed=None):
    p = plan_for(date, seed)
    style = style or p["style"]
    rng = p["rng"]
    # the iOS clock is white, so phones get dark and vivid days only
    theme = Theme(rng, mood or {"light": "dark"}.get(p["mood"], p["mood"]))
    w, h = size
    W, H = w * 2, h * 2
    canvas = gradient(W, H, theme.bg)
    top, bot = (0.0, 1.0) if style == "tape" else PHONE_BAND
    y0, y1 = int(top * H), int(bot * H)
    band_theme = copy.copy(theme)
    band_theme.bg = [ramp(theme.bg, top), ramp(theme.bg, bot)]
    C = Ctx(W, y1 - y0, rng, band_theme, p["sym"], p["tf"], phone=True)
    art, _, eyebrow = STYLES[style](C)
    mask = Image.new("L", art.size, 255)
    if style != "tape":  # feather the band's top and bottom into the background
        feather = int(0.09 * (y1 - y0))
        md = ImageDraw.Draw(mask)
        for i in range(feather):
            a = int(255 * i / feather)
            md.line([(0, i), (W, i)], fill=a)
            md.line([(0, y1 - y0 - 1 - i), (W, y1 - y0 - 1 - i)], fill=a)
    canvas.paste(art, (0, y0), mask)
    full = Ctx(W, H, rng, theme, p["sym"], p["tf"], phone=True)
    canvas = draw_quote(canvas, full, "phone", eyebrow, p["quote"], p["qfont"], date)
    canvas = canvas.resize((w, h), Image.LANCZOS)
    return add_grain(canvas), style, theme.mood


def build_site(out, size=PHONE_SIZE):
    """Render phone wallpapers for yesterday..+2 days; today.jpg is today in WALLPAPER_TZ (default UTC)."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    tz = os.environ.get("WALLPAPER_TZ")
    if tz:
        from zoneinfo import ZoneInfo
        today = dt.datetime.now(ZoneInfo(tz)).date()
    else:
        today = dt.datetime.now(dt.timezone.utc).date()
    rows = []
    for k in range(-1, 3):
        day = today + dt.timedelta(days=k)
        img, style, mood = render_phone(day, size)
        name = f"{day.isoformat()}.jpg"
        img.save(out / name, quality=90, optimize=True)
        if k == 0:
            img.save(out / "today.jpg", quality=90, optimize=True)
            (out / "date.txt").write_text(day.isoformat())
        rows.append(f'<figure><img src="{name}" alt="{style}, {mood}"><figcaption>{day:%a %d %b}</figcaption></figure>')
        print("rendered", out / name, style, mood)
    (out / "index.html").write_text(
        "<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'>"
        "<title>Trading wallpaper</title><style>body{background:#111;color:#ddd;font:16px system-ui;"
        "display:flex;gap:16px;flex-wrap:wrap;padding:16px}img{width:220px;border-radius:24px}"
        "figure{margin:0;text-align:center}</style>" + "".join(rows))


def screen_size():
    try:
        if SYSTEM == "Windows":
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
            u = ctypes.windll.user32
            return u.GetSystemMetrics(0), u.GetSystemMetrics(1)
        import tkinter
        root = tkinter.Tk()
        root.withdraw()
        w, h = root.winfo_screenwidth(), root.winfo_screenheight()
        root.destroy()
        if SYSTEM == "Darwin":  # tkinter reports points; Retina screens are 2x
            w, h = w * 2, h * 2
        return w, h
    except Exception:
        return 3840, 2160


def cleanup(folder):
    cutoff = dt.date.today() - dt.timedelta(days=KEEP_DAYS)
    for f in folder.glob("wallpaper-*.png"):
        try:
            if dt.date.fromisoformat(f.stem.split("-", 1)[1][:10]) < cutoff:
                f.unlink()
        except ValueError:
            pass


# ----------------------------------------------------------------------------- set wallpaper

def run(cmd):
    return subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0


def set_wallpaper(path: Path) -> bool:
    p = str(path.resolve())
    if SYSTEM == "Windows":
        import ctypes
        return bool(ctypes.windll.user32.SystemParametersInfoW(20, 0, p, 3))
    if SYSTEM == "Darwin":
        script = f'tell application "System Events" to tell every desktop to set picture to POSIX file "{p}"'
        return run(["osascript", "-e", script])

    desk = (os.environ.get("XDG_CURRENT_DESKTOP", "") + os.environ.get("DESKTOP_SESSION", "")).lower()
    uri = path.resolve().as_uri()
    ok = False

    def gs(schema, key, val):
        return shutil.which("gsettings") and run(["gsettings", "set", schema, key, val])

    if "kde" in desk or "plasma" in desk:
        ok = shutil.which("plasma-apply-wallpaperimage") and run(["plasma-apply-wallpaperimage", p])
    elif "xfce" in desk:
        out = subprocess.run(["xfconf-query", "-c", "xfce4-desktop", "-l"], capture_output=True, text=True).stdout
        for prop in [l for l in out.split() if l.endswith("last-image")]:
            ok = run(["xfconf-query", "-c", "xfce4-desktop", "-p", prop, "-s", p]) or ok
    elif "cinnamon" in desk:
        ok = gs("org.cinnamon.desktop.background", "picture-uri", uri)
    elif "mate" in desk:
        ok = gs("org.mate.background", "picture-filename", p)
    elif "sway" in desk and shutil.which("swaymsg"):
        ok = run(["swaymsg", "output", "*", "bg", p, "fill"])

    if not ok:  # GNOME, Ubuntu, Pop, Budgie, unknown...
        if gs("org.gnome.desktop.background", "picture-uri", uri):
            gs("org.gnome.desktop.background", "picture-uri-dark", uri)
            gs("org.gnome.desktop.background", "picture-options", "zoom")
            ok = True
    if not ok:
        for cmd in (["feh", "--bg-fill", p], ["nitrogen", "--set-zoom-fill", "--save", p],
                    ["swww", "img", p]):
            if shutil.which(cmd[0]) and run(cmd):
                return True
    return bool(ok)


# ----------------------------------------------------------------------------- scheduling

def python_for_schedule():
    exe = Path(sys.executable)
    if SYSTEM == "Windows":
        w = exe.with_name("pythonw.exe")
        if w.exists():
            return str(w)
    return str(exe)


def install():
    target = data_dir() / "daily_wallpaper.py"
    if Path(__file__).resolve() != target.resolve():
        shutil.copy2(__file__, target)
    py = python_for_schedule()

    if SYSTEM == "Windows":
        ps = (
            f"$a = New-ScheduledTaskAction -Execute '{py}' -Argument '\"{target}\"';"
            "$t = New-ScheduledTaskTrigger -Daily -At 12:01am;"
            "$s = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries "
            "-DontStopIfGoingOnBatteries;"
            "Register-ScheduledTask -TaskName 'DailyWallpaper' -Action $a -Trigger $t -Settings $s -Force | Out-Null"
        )
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)
        startup = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/Startup/DailyWallpaper.cmd"
        startup.write_text(f'@start "" "{py}" "{target}"\r\n')
        where = "Task Scheduler (daily 00:01, catches up if missed) + Startup folder"

    elif SYSTEM == "Darwin":
        plist = Path.home() / "Library/LaunchAgents/com.dailywallpaper.plist"
        plist.parent.mkdir(parents=True, exist_ok=True)
        plist.write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.dailywallpaper</string>
  <key>ProgramArguments</key><array><string>{py}</string><string>{target}</string></array>
  <key>StartCalendarInterval</key><dict><key>Hour</key><integer>0</integer><key>Minute</key><integer>1</integer></dict>
  <key>RunAtLoad</key><true/>
</dict></plist>
""")
        run(["launchctl", "unload", str(plist)])
        subprocess.run(["launchctl", "load", "-w", str(plist)], check=True)
        where = f"launchd agent {plist}"

    else:
        if shutil.which("systemctl"):
            unit_dir = Path.home() / ".config/systemd/user"
            unit_dir.mkdir(parents=True, exist_ok=True)
            (unit_dir / f"{APP}.service").write_text(
                f"[Unit]\nDescription=Generate and set today's wallpaper\n\n"
                f"[Service]\nType=oneshot\nExecStart={py} {target}\n")
            (unit_dir / f"{APP}.timer").write_text(
                "[Unit]\nDescription=Change wallpaper daily\n\n"
                "[Timer]\nOnCalendar=*-*-* 00:01:00\nOnStartupSec=20\nPersistent=true\n\n"
                "[Install]\nWantedBy=timers.target\n")
            run(["systemctl", "--user", "daemon-reload"])
            subprocess.run(["systemctl", "--user", "enable", "--now", f"{APP}.timer"], check=True)
            where = f"systemd user timer ({APP}.timer)"
        else:
            line = f"1 0 * * * {py} {target}\n@reboot sleep 30 && {py} {target}\n"
            cur = subprocess.run(["crontab", "-l"], capture_output=True, text=True).stdout
            if str(target) not in cur:
                subprocess.run(["crontab", "-"], input=cur + line, text=True, check=True)
            where = "crontab"

    print(f"Installed. Your wallpaper will change every day via {where}.")
    print(f"Script copied to: {target}")


def uninstall():
    if SYSTEM == "Windows":
        run(["schtasks", "/Delete", "/TN", "DailyWallpaper", "/F"])
        (Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/Startup/DailyWallpaper.cmd") \
            .unlink(missing_ok=True)
    elif SYSTEM == "Darwin":
        plist = Path.home() / "Library/LaunchAgents/com.dailywallpaper.plist"
        run(["launchctl", "unload", str(plist)])
        plist.unlink(missing_ok=True)
    else:
        if shutil.which("systemctl"):
            run(["systemctl", "--user", "disable", "--now", f"{APP}.timer"])
            for ext in ("service", "timer"):
                (Path.home() / f".config/systemd/user/{APP}.{ext}").unlink(missing_ok=True)
        cur = subprocess.run(["crontab", "-l"], capture_output=True, text=True).stdout
        if "daily_wallpaper.py" in cur:
            keep = "".join(l + "\n" for l in cur.splitlines() if "daily_wallpaper.py" not in l)
            subprocess.run(["crontab", "-"], input=keep, text=True)
    print("Daily schedule removed. (Generated images stay in", data_dir(), ")")


# ----------------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description="Generate a new trading wallpaper every day and set it.")
    ap.add_argument("--install", action="store_true", help="schedule a daily change")
    ap.add_argument("--uninstall", action="store_true", help="remove the daily schedule")
    ap.add_argument("--random", action="store_true", help="make a one-off random wallpaper now")
    ap.add_argument("--style", choices=list(STYLES), help="force a style")
    ap.add_argument("--mood", choices=["dark", "light", "vivid"], help="force a mood")
    ap.add_argument("--date", help="render for a given date (YYYY-MM-DD)")
    ap.add_argument("--size", help="WIDTHxHEIGHT (default: your screen size)")
    ap.add_argument("--preview", type=int, metavar="N", help="render the next N days without setting")
    ap.add_argument("--no-set", action="store_true", help="generate only, don't change the wallpaper")
    ap.add_argument("--phone", action="store_true", help="portrait iPhone wallpapers (use with --preview or --date)")
    ap.add_argument("--site", metavar="DIR", help="build the phone wallpaper website into DIR (for GitHub Pages)")
    args = ap.parse_args()

    if args.site:
        return build_site(args.site, tuple(int(v) for v in args.size.lower().split("x")) if args.size else PHONE_SIZE)

    if args.uninstall:
        return uninstall()

    size = tuple(int(v) for v in args.size.lower().split("x")) if args.size else \
        (PHONE_SIZE if args.phone else screen_size())
    draw = render_phone if args.phone else render
    out_dir = data_dir()

    if args.preview:
        pdir = out_dir / "preview"
        pdir.mkdir(exist_ok=True)
        today = dt.date.today()
        for i in range(args.preview):
            day = today + dt.timedelta(days=i)
            img, style, mood = draw(day, size, args.style, args.mood)
            f = pdir / f"{day.isoformat()}-{style}-{mood}{'-phone' if args.phone else ''}.png"
            img.save(f, optimize=True)
            print("rendered", f)
        return

    day = dt.date.fromisoformat(args.date) if args.date else dt.date.today()
    if args.random:
        seed = random.randrange(1 << 30)
        img, style, mood = draw(day, size, args.style, args.mood, seed=seed)
        path = out_dir / f"wallpaper-{day.isoformat()}-random-{seed}.png"
        img.save(path, optimize=True)
    else:
        tag = f"{args.style or ''}{args.mood or ''}"
        path = out_dir / f"wallpaper-{day.isoformat()}-{tag}{size[0]}x{size[1]}.png"
        if not path.exists():
            img, style, mood = draw(day, size, args.style, args.mood)
            img.save(path, optimize=True)
    print(f"Wallpaper: {path}")

    if args.phone:
        return
    if not args.no_set:
        print("Wallpaper set." if set_wallpaper(path) else
              "Couldn't set the wallpaper automatically on this desktop; the image is saved above.")
    cleanup(out_dir)

    if args.install:
        install()


if __name__ == "__main__":
    main()
