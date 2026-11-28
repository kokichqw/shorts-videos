"""Format: «Что быстрее?» — two real things race up a straight track at their recorded top speed.

Honesty rules: values come only from data/speeds.json (each with a source, shown in the frame);
both move at constant top speed (no acceleration) and the frame says so; the clock shows REAL seconds
and the playback factor is printed.
"""
import json, os
from PIL import Image, ImageFont
from common import *

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = {k: v for k, v in json.load(open(os.path.join(HERE, "data", "speeds.json"))).items() if not k.startswith("_")}
EMOJI = ImageFont.truetype("/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf", 109)
_ecache = {}
TRACK_TOP, TRACK_BOT = 420, 1150


def emoji(ch, size=110):
    if (ch, size) not in _ecache:
        im = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
        from PIL import ImageDraw
        ImageDraw.Draw(im).text((80, 80), ch, font=EMOJI, embedded_color=True, anchor="mm")
        im = im.crop(im.getbbox()).resize((size, size), Image.LANCZOS)
        _ecache[(ch, size)] = im
    return _ecache[(ch, size)]


def fmt_s(t):
    return f"{t:.2f}".replace(".", ",") + " с"


def render(spec, out, preview=None):
    A, B = DATA[spec["left"]], DATA[spec["right"]]
    D = spec["distance"]
    tA, tB = D / (A["kmh"] / 3.6), D / (B["kmh"] / 3.6)
    t_slow = max(tA, tB)
    scale = 10.0 / t_slow                      # video seconds per real second: slower one finishes at 10 s
    cols = dict(zip("LR", PALETTES[spec["palette"]]))
    w = Writer(out, preview)
    hold0 = int(1.2 * FPS)                     # a beat to read the question before the start
    fin_sound = set()
    total = hold0 + int(10 * FPS) + int(0.8 * FPS)
    img = None
    for f in range(total):
        tr = max(0.0, (f - hold0) / FPS / scale)   # real seconds since start
        img, d = canvas()
        header(d, "Что быстрее?", f"дистанция {D:g} м · на максимальной скорости")
        for side, it, tt in (("L", A, tA), ("R", B, tB)):
            x0 = COL_X[side]; cx = x0 + COL_W / 2
            d.rounded_rectangle([x0, TRACK_TOP - 40, x0 + COL_W, TRACK_BOT + 60], 22, fill=PANEL, outline=cols[side], width=4)
            for k in range(1, 10):                     # distance marks
                y = TRACK_BOT - (TRACK_BOT - TRACK_TOP) * k / 10
                d.line([x0 + 30, y, x0 + COL_W - 30, y], fill=mix(GREY, 0.25, PANEL), width=2)
            d.line([x0 + 20, TRACK_TOP, x0 + COL_W - 20, TRACK_TOP], fill=WHITE, width=6)
            text(d, (cx, TRACK_TOP - 18), "ФИНИШ", 22, WHITE)
            frac = min(1.0, tr / tt)
            y = (TRACK_BOT - 75) - (TRACK_BOT - 75 - TRACK_TOP - 10) * frac
            img.paste(emoji(it["emoji"]), (int(cx - 55), int(y - 25)), emoji(it["emoji"]))
            fit_text(d, (cx, TRACK_BOT + 105), it["name"], COL_W, 40, cols[side])
            text(d, (cx, TRACK_BOT + 150), f"{it['kmh']:g} км/ч".replace(".", ","), 32, WHITE)
            fit_text(d, (cx, TRACK_BOT + 190), it["src"], COL_W, 22, GREY, bold=False)
            shown = min(tr, tt)
            text(d, (cx, TRACK_BOT + 250), fmt_s(shown), 48, cols[side] if tr < tt else WHITE)
            if tr >= tt and side not in fin_sound:
                fin_sound.add(side); w.sound("thud", gain=0.6)
        if 0 < tr < t_slow and f % 6 == 0:
            w.sound("clock")
        factor = 1 / scale
        lbl = f"замедлено в {1 / factor:.1f} раза".replace(".", ",") if factor < 0.95 else (f"ускорено в {factor:.1f} раза".replace(".", ",") if factor > 1.05 else "реальное время")
        text(d, (CX, 330), lbl, 26, GREY, bold=False)
        w.emit(img)
    win = "L" if tA < tB else "R"
    W_, L_ = (A, B) if win == "L" else (B, A)
    lines = [(W_["name"].upper(), 76, cols[win], True), ("БЫСТРЕЕ", 56, cols[win], True),
             (f"{fmt_s(min(tA, tB))} против {fmt_s(max(tA, tB))}", 46, WHITE, True),
             (f"в {max(tA, tB) / min(tA, tB):.1f} раза быстрее на {D:g} м".replace(".", ","), 36, GREY, False)]
    dur = w.finish(img, lines)
    return {"duration": dur, "winner": W_["name"], "result": f"{fmt_s(tA)} / {fmt_s(tB)}"}


def meta(spec, res):
    A, B = DATA[spec["left"]], DATA[spec["right"]]
    srcs = "; ".join(f"{x['name']}: {x['src']} ({x['url']})" for x in (A, B))
    return {"title": f"{A['name']} или {B['name']}: кто быстрее на {spec['distance']:g} м? #shorts",
            "description": (f"{A['name']} ({A['kmh']:g} км/ч) против {B['name']} ({B['kmh']:g} км/ч) на {spec['distance']:g} м, "
                            f"оба на максимальной скорости. Угадали? Кого столкнуть дальше? Источники: {srcs}"),
            "ig_caption": f"{A['name']} или {B['name']}: кто быстрее? Угадали до финиша? 👇 #скорость #ктобыстрее #факты #сравнение #ктопобедит",
            "tags": ["кто быстрее", "скорость", "сравнение", "факты", "shorts"]}


# Ordered for surprise: close or counter-intuitive results first.
MATCHUPS = [("bolt", "cat", 100), ("bolt", "grizzly", 100), ("greyhound", "horse", 100),
            ("falcon", "bugatti", 1000), ("kangaroo", "greyhound", 100), ("cat", "grizzly", 100),
            ("afrosiyob", "falcon", 1000), ("grizzly", "kangaroo", 100), ("kangaroo", "horse", 100),
            ("shinkansen", "f1", 1000)]
