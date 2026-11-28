"""Format: quiz «Какая страна больше?».

Phase 1: both silhouettes at the SAME on-screen size, countdown — the viewer guesses.
Phase 2: silhouettes morph to their TRUE relative size (each drawn in its own Lambert equal-area
projection, shared km-per-pixel scale) and the areas appear.
Shapes and areas: Natural Earth (public domain), area = geodesic area of the country polygons.
Pairs avoid disputed borders on purpose.
"""
import json, os
from pyproj import Transformer
from shapely.geometry import shape
from common import *

HERE = os.path.dirname(os.path.abspath(__file__))
C = json.load(open(os.path.join(HERE, "data", "countries.json")))
SHORT = {"China": "Китай", "United States of America": "США", "Turkmenistan": "Туркменистан",
         "Kyrgyzstan": "Кыргызстан", "South Korea": "Южная Корея", "Democratic Republic of the Congo": "ДР Конго",
         "United Kingdom": "Великобритания", "Saudi Arabia": "Саудовская Аравия"}
BOX_TOP, BOX_BOT = 420, 1080


def name(k):
    return SHORT.get(k, C[k]["name_ru"])


def project(k):
    g = shape(C[k]["geom"])
    c = g.centroid
    tr = Transformer.from_crs("EPSG:4326", f"+proj=laea +lat_0={c.y} +lon_0={c.x} +units=km", always_xy=True)
    polys = list(g.geoms) if g.geom_type == "MultiPolygon" else [g]
    rings = []
    for p in polys:
        xs, ys = tr.transform(*p.exterior.xy)
        rings.append(list(zip(xs, ys)))
    allx = [x for r in rings for x, _ in r]; ally = [y for r in rings for _, y in r]
    cx, cy = (max(allx) + min(allx)) / 2, (max(ally) + min(ally)) / 2
    rings = [[(x - cx, y - cy) for x, y in r] for r in rings]
    ext = max(max(allx) - min(allx), (max(ally) - min(ally)) * COL_W / (BOX_BOT - BOX_TOP))
    return rings, ext   # ext: km needed to fit the column at the fitting aspect


def draw_shape(d, rings, scale, cx, cy, col):
    for r in rings:
        pts = [(cx + x * scale, cy - y * scale) for x, y in r]
        if len(pts) > 2:
            d.polygon(pts, fill=col)


def fmt_area(a):
    if a >= 1e6:
        return f"≈ {a / 1e6:.2f} млн км²".replace(".", ",")
    return f"≈ {a / 1000:.0f} тыс. км²"


def render(spec, out, preview=None):
    A, B = spec["left"], spec["right"]
    rA, eA = project(A); rB, eB = project(B)
    fitA, fitB = (COL_W - 40) / eA, (COL_W - 40) / eB
    true_s = min(fitA, fitB)              # common km->px scale: the bigger country fills its column
    cols = dict(zip("LR", PALETTES[spec["palette"]]))
    aA, aB = C[A]["area_km2"], C[B]["area_km2"]
    w = Writer(out, preview)
    n_guess, n_morph, n_hold = int(5.5 * FPS), int(1.6 * FPS), int(2.2 * FPS)
    img = None
    for f in range(n_guess + n_morph + n_hold):
        img, d = canvas()
        header(d, "Какая страна больше?", "угадай до конца отсчёта")
        k = 0.0 if f < n_guess else min(1.0, (f - n_guess) / n_morph)
        k = k * k * (3 - 2 * k)
        for side, key, rings, fit, area in (("L", A, rA, fitA, aA), ("R", B, rB, fitB, aB)):
            x0 = COL_X[side]; cx = x0 + COL_W / 2
            d.rounded_rectangle([x0, BOX_TOP - 30, x0 + COL_W, BOX_BOT + 30], 22, fill=PANEL, outline=cols[side], width=4)
            s = fit + (true_s - fit) * k
            draw_shape(d, rings, s, cx, (BOX_TOP + BOX_BOT) / 2, cols[side])
            fit_text(d, (cx, BOX_BOT + 85), name(key), COL_W, 44, cols[side])
            if k > 0.5:
                text(d, (cx, BOX_BOT + 140), fmt_area(area), 36, mix(WHITE, (k - 0.5) * 2))
        if f < n_guess:
            left = 5 - int(f / FPS)
            if left >= 1:
                text(d, (CX, BOX_BOT + 230), str(left), 90, WHITE)
                if f % FPS == 0:
                    w.sound("clock")
            text(d, (CX, 330), "сейчас обе — одного размера", 26, GREY, bold=False)
        else:
            text(d, (CX, 330), "а теперь в настоящем масштабе", 26, GREY, bold=False)
            if f == n_guess:
                w.sound("whoosh")
        text(d, (CX, 1405), "контуры и площади: Natural Earth", 22, GREY, bold=False)
        w.emit(img)
    win = "L" if aA > aB else "R"
    big, small = (A, B) if win == "L" else (B, A)
    ratio = max(aA, aB) / min(aA, aB)
    lines = [(name(big).upper(), 76, cols[win], True), ("БОЛЬШЕ", 56, cols[win], True),
             (f"в {ratio:.2f} раза".replace(".", ","), 50, WHITE, True),
             (f"{name(big)}: {fmt_area(C[big]['area_km2'])}", 34, GREY, False),
             (f"{name(small)}: {fmt_area(C[small]['area_km2'])}", 34, GREY, False)]
    dur = w.finish(img, lines)
    return {"duration": dur, "winner": name(big), "result": f"{aA}:{aB}"}


def meta(spec, res):
    a, b = name(spec["left"]), name(spec["right"])
    return {"title": f"{a} или {b}: какая страна больше? #shorts",
            "description": (f"Сначала обе страны одного размера — угадайте, потом настоящий масштаб. "
                            "Контуры и площади: Natural Earth (равновеликая проекция). Угадали? Какие страны сравнить дальше?"),
            "ig_caption": f"{a} или {b}: какая больше? Угадали до отсчёта? 👇 #география #квиз #страны #карта #угадай",
            "tags": ["география", "квиз", "страны", "карта", "угадай", "shorts"]}


MATCHUPS = [("Uzbekistan", "Japan"), ("Greenland", "Democratic Republic of the Congo"), ("Iceland", "Cuba"),
            ("Kyrgyzstan", "Tajikistan"), ("New Zealand", "United Kingdom"), ("Italy", "United Kingdom"),
            ("Australia", "Brazil"), ("Kazakhstan", "Greenland"), ("Egypt", "Mongolia"),
            ("Greenland", "Saudi Arabia"), ("Uzbekistan", "United Kingdom"), ("Mongolia", "Peru")]
