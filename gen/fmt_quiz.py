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
    """spec["rounds"] = [[A, B], [A, B], [A, B]] — three fast rounds in one video."""
    cols = dict(zip("LR", PALETTES[spec["palette"]]))
    w = Writer(out, preview)
    n_guess, n_morph, n_hold = int(3 * FPS), int(0.7 * FPS), int(1.1 * FPS)
    results = []
    img = None
    for rn, (A, B) in enumerate(spec["rounds"]):
        rA, eA = project(A); rB, eB = project(B)
        fitA, fitB = (COL_W - 40) / eA, (COL_W - 40) / eB
        true_s = min(fitA, fitB)
        aA, aB = C[A]["area_km2"], C[B]["area_km2"]
        for f in range(n_guess + n_morph + n_hold):
            img, d = canvas()
            header(d, "Какая страна больше?", f"раунд {rn + 1} из {len(spec['rounds'])}")
            k = 0.0 if f < n_guess else min(1.0, (f - n_guess) / n_morph)
            k = k * k * (3 - 2 * k)
            for side, key, rings, fit, area in (("L", A, rA, fitA, aA), ("R", B, rB, fitB, aB)):
                x0 = COL_X[side]; cx = x0 + COL_W / 2
                won = k >= 1 and area == max(aA, aB)
                d.rounded_rectangle([x0, BOX_TOP - 30, x0 + COL_W, BOX_BOT + 30], 22, fill=PANEL,
                                    outline=WHITE if won else cols[side], width=8 if won else 4)
                draw_shape(d, rings, fit + (true_s - fit) * k, cx, (BOX_TOP + BOX_BOT) / 2, cols[side])
                fit_text(d, (cx, BOX_BOT + 85), name(key), COL_W, 44, cols[side])
                if k > 0.5:
                    text(d, (cx, BOX_BOT + 140), fmt_area(area), 36, mix(WHITE, (k - 0.5) * 2))
            if f < n_guess:
                left = 3 - int(f / FPS)
                text(d, (CX, BOX_BOT + 235), str(left), 90, WHITE)
                if f % FPS == 0:
                    w.sound("clock")
                text(d, (CX, 330), "сейчас обе одного размера", 26, GREY, bold=False)
            else:
                text(d, (CX, 330), "настоящий масштаб", 26, GREY, bold=False)
                if f == n_guess:
                    w.sound("whoosh")
            for i in range(len(spec["rounds"])):        # round progress dots
                c = WHITE if i <= rn else mix(GREY, 0.4)
                d.ellipse([CX - 50 + i * 40 - 9, 1395 - 9, CX - 50 + i * 40 + 9, 1395 + 9], fill=c)
            text(d, (CX, 1440), "контуры и площади: Natural Earth", 20, GREY, bold=False)
            w.emit(img)
        big, small = (A, B) if aA > aB else (B, A)
        results.append((big, small, max(aA, aB) / min(aA, aB)))
    lines = [("СКОЛЬКО УГАДАЛИ?", 64, WHITE, True)]
    for big, small, r in results:
        lines.append((f"{name(big)} > {name(small)} в {r:.2f} раза".replace(".", ","), 36, GREY, False))
    lines.append(("пишите счёт в комментариях", 34, cols["L"], True))
    dur = w.finish(img, lines)
    return {"duration": dur, "winner": ", ".join(name(b) for b, _, _ in results),
            "result": "; ".join(f"{name(b)}>{name(s)}" for b, s, _ in results)}


def meta(spec, res):
    names = [f"{name(a)} или {name(b)}" for a, b in spec["rounds"]]
    return {"title": f"{names[0]}? И ещё 2 раунда: какая страна больше? #shorts",
            "description": ("Три раунда: сначала страны одного размера — угадайте, потом настоящий масштаб. "
                            + "; ".join(names) + ". Сколько угадали? Контуры и площади: Natural Earth (равновеликая проекция)."),
            "ig_caption": f"Какая страна больше? 3 раунда: {', '.join(names)}. Сколько угадали из 3? 👇 #география #квиз #страны #карта #угадай",
            "tags": ["география", "квиз", "страны", "карта", "угадай", "shorts"]}


# Each matchup = three rounds. No disputed borders; differences > 5%.
MATCHUPS = [(("Uzbekistan", "Japan"), ("Iceland", "Cuba"), ("Greenland", "Democratic Republic of the Congo")),
            (("Kyrgyzstan", "Tajikistan"), ("New Zealand", "United Kingdom"), ("Kazakhstan", "Greenland")),
            (("Italy", "United Kingdom"), ("Egypt", "Mongolia"), ("Australia", "Brazil")),
            (("Uzbekistan", "United Kingdom"), ("Greenland", "Saudi Arabia"), ("Mongolia", "Peru")),
            (("Greece", "Cuba"), ("Egypt", "Tanzania"), ("Namibia", "Turkey")),
            (("Kyrgyzstan", "Romania"), ("Norway", "Finland"), ("Chile", "Myanmar"))]
