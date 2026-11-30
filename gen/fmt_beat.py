"""Format: «Шарик в бит» — a ball hops across islands, every landing is a drum hit.

Idea from Kokich (2026-11-30): short, light, varied drum beats; the ball bounces from island to island
exactly on the beat. Three short beats (2 bars each, different tempo/feel) per video; viewers vote
which beat is best.

Honesty: the drums are synthesized here (no samples, no copyrighted music); islands are placed from the
note times, and the ball flies real parabolas with one constant gravity between landings, so every
landing coincides with a hit by construction — the end card says so openly.
"""
import math, random
from common import *

G = 4500.0                      # px/s^2, same for the whole video
BALL_R = 30
BALL_SCREEN_Y = 860             # where the camera keeps the current island level
X_MIN, X_MAX = CX - 300, CX + 300
T0 = 0.8                        # first landing

INSTR = {  # colour, island width, onomatopoeia shown on hit
    "kick": ((255, 138, 61), 180, "БУМ"),
    "snare": ((61, 214, 255), 150, "ТЭЦ"),
    "clap": ((255, 92, 160), 150, "ХЛОП"),
    "tom": ((140, 235, 90), 126, "ТУМ"),
    "rim": ((255, 205, 60), 104, "ТИК"),
}

# 2 bars of 16th steps (0..31). "hits": the ball lands on each (one island per step, may layer
# several instruments); "hats": background hi-hats (no islands).
K, S, C, T, R = "kick", "snare", "clap", "tom", "rim"
BEATS = {
    "бум-бэп": {"bpm": 92, "hits": [(0, K), (4, S), (7, K), (10, K), (12, S),
                                    (16, K), (20, S), (23, K), (26, K), (28, S), (30, R)],
                "hats": list(range(0, 32, 2))},
    "хаус": {"bpm": 122, "hits": [(0, K), (4, K + "+" + C), (8, K), (12, K + "+" + C),
                                 (16, K), (20, K + "+" + C), (24, K), (28, K + "+" + C), (29, T), (30, T), (31, T)],
             "hats": [2, 6, 10, 14, 18, 22, 26]},
    "брейкбит": {"bpm": 128, "hits": [(0, K), (4, S), (7, K), (10, K), (12, S), (15, S),
                                     (16, K), (18, K), (20, S), (26, K), (28, S), (30, S)],
                 "hats": list(range(0, 32, 2))},
    "трэп": {"bpm": 140, "hits": [(0, K), (6, K), (8, C), (11, K), (14, K),
                                 (16, K), (19, K), (24, C), (27, K), (29, R), (30, T), (31, T)],
             "hats": list(range(0, 32, 2)) + [13, 15, 25, 27]},
    "дэмбоу": {"bpm": 96, "hits": [(0, K), (3, S), (4, K), (6, S), (8, K), (11, S), (12, K), (14, S),
                                  (16, K), (19, S), (20, K), (22, S), (24, K), (27, S), (28, K), (30, R)],
               "hats": list(range(0, 32, 4))},
    "фанк": {"bpm": 104, "hits": [(0, K), (4, S), (6, K), (10, K), (12, S), (15, R),
                                 (16, K), (19, K), (20, S), (22, K), (26, K), (28, S), (30, T), (31, T)],
             "hats": list(range(0, 32, 2))},
}

# three beats per video, different tempos next to each other
MATCHUPS = [("бум-бэп", "хаус", "трэп"), ("дэмбоу", "брейкбит", "фанк"), ("хаус", "фанк", "бум-бэп"),
            ("трэп", "дэмбоу", "брейкбит"), ("фанк", "трэп", "хаус"), ("брейкбит", "бум-бэп", "дэмбоу")]


def spec_from(m, idx):
    return {"beats": list(m), "seed": idx + 1}


def timeline(spec):
    """-> landings [(t, instruments, beat_index)], hats [t], beat starts [t], end time."""
    lands, hats, starts = [], [], []
    t = T0
    for bi, name in enumerate(spec["beats"]):
        b = BEATS[name]; step = 60 / b["bpm"] / 4
        starts.append(t)
        for st, ins in b["hits"]:
            lands.append((t + st * step, ins.split("+"), bi))
        hats += [t + st * step for st in b["hats"]]
        t += 32 * step
    return lands, hats, starts, t


def layout(spec, lands):
    """Island positions (x, top y in world px). Snare/clap hits flip the hop direction."""
    rng = random.Random(spec["seed"])
    xs, ys = [CX + rng.uniform(-120, 120)], [0.0]
    d = rng.choice((-1, 1))
    for i in range(1, len(lands)):
        dt = lands[i][0] - lands[i - 1][0]
        if lands[i][1][0] in ("snare", "clap"):
            d = -d
        a = max(60, min(280, 520 * dt))
        x = xs[-1] + d * a
        if not X_MIN <= x <= X_MAX:
            d = -d; x = xs[-1] + d * a
        xs.append(x); ys.append(ys[-1] + 50 + 110 * dt)
    return xs, ys


def ball_at(t, lands, xs, ys):
    """Ball centre (world) at time t: parabola between consecutive landings, constant gravity."""
    if t <= lands[0][0]:      # intro hop from above-left onto the first island
        t1 = lands[0][0]; x0, y0 = xs[0] - 160, ys[0] - BALL_R - 150
        x1, y1, dt, tau = xs[0], ys[0] - BALL_R, t1, t
    elif t >= lands[-1][0]:
        return xs[-1], ys[-1] - BALL_R, len(lands) - 1
    else:
        i = max(k for k in range(len(lands)) if lands[k][0] <= t)
        x0, y0 = xs[i], ys[i] - BALL_R; x1, y1 = xs[i + 1], ys[i + 1] - BALL_R
        dt, tau = lands[i + 1][0] - lands[i][0], t - lands[i][0]
    vy0 = (y1 - y0 - 0.5 * G * dt * dt) / dt
    return x0 + (x1 - x0) * tau / dt, y0 + vy0 * tau + 0.5 * G * tau * tau, None


def cam_at(t, lands, ys):
    if t <= lands[0][0]:
        return ys[0]
    if t >= lands[-1][0]:
        return ys[-1]
    i = max(k for k in range(len(lands)) if lands[k][0] <= t)
    k = (t - lands[i][0]) / (lands[i + 1][0] - lands[i][0])
    k = k * k * (3 - 2 * k)
    return ys[i] + (ys[i + 1] - ys[i]) * k


def render(spec, out, preview=None):
    lands, hats, starts, t_end = timeline(spec)
    xs, ys = layout(spec, lands)
    w = Writer(out, preview)
    for t, ins, _ in lands:
        for s in ins:
            w.sound_at(t, s)
    for t in hats:
        w.sound_at(t, "hat")
    names = spec["beats"]
    frames = int((t_end + 0.25) * FPS)
    trail = []
    img = None
    for f in range(frames + 1):
        t = f / FPS
        cam = cam_at(t, lands, ys)
        to_s = lambda yw: yw - cam + BALL_SCREEN_Y
        img, d = canvas()
        # islands
        words = []
        for i, (tl, ins, bi) in enumerate(lands):
            sy = to_s(ys[i])
            if sy < 330 or sy > 1700:
                continue
            col, wd, _ = INSTR[ins[-1]]
            since = t - tl
            if since < 0:
                c = mix(col, 0.42)
                dip = 0
            else:
                c = mix(col, 1.0 if since < 0.12 else 0.78)
                dip = 10 * math.exp(-since * 18) * math.sin(min(math.pi, since * 25)) if since < 0.4 else 0
            yy = sy + dip
            d.rounded_rectangle([xs[i] - wd / 2, yy, xs[i] + wd / 2, yy + 32], 16, fill=c)
            if 0 <= since < 0.35:  # ripple + word
                k = since / 0.35
                rr = 30 + 90 * k
                d.ellipse([xs[i] - rr, yy - rr * 0.35, xs[i] + rr, yy + rr * 0.35], outline=mix(col, 1 - k), width=4)
                words.append((xs[i], yy - 110 - 40 * k, INSTR[ins[-1]][2], mix(col, 1 - k * 0.8)))
        # ball + trail
        bx, by, _ = ball_at(t, lands, xs, ys)
        sy = to_s(by)
        trail.append((bx, by)); trail = trail[-7:]
        for j, (tx, ty) in enumerate(trail[:-1]):
            k = (j + 1) / len(trail)
            r = BALL_R * (0.4 + 0.5 * k)
            d.ellipse([tx - r, to_s(ty) - r, tx + r, to_s(ty) + r], fill=mix(WHITE, 0.25 * k))
        last = max([tl for tl, _, _ in lands if tl <= t], default=-9)
        sq = 0.25 * math.exp(-(t - last) * 25) if t - last < 0.2 else 0
        rx, ry = BALL_R * (1 + sq), BALL_R * (1 - sq)
        d.ellipse([bx - rx, sy - ry + (BALL_R - ry), bx + rx, sy + ry + (BALL_R - ry)], fill=WHITE)
        for wx, wy, wtxt, wc in words:
            fit_text(d, (wx, wy), wtxt, 300, 48, wc)
        # fade world into the background near the top bar and the bottom 25%
        for y0, y1, up in ((340, 420, True), (1380, 1500, False)):
            for y in range(y0, y1, 4):
                k = (y - y0) / (y1 - y0)
                k = 1 - k if up else k
                ov = Image.new("RGB", (OW, 4), BG)
                img.paste(Image.blend(img.crop((0, y, OW, y + 4)), ov, max(0, min(1, k))), (0, y))
        d.rectangle([0, 0, OW, 340], fill=BG)
        d.rectangle([0, 1500, OW, OH], fill=BG)
        # header + beat indicator
        bi = max(i for i, s in enumerate(starts) if s - 0.25 <= t) if t >= starts[0] - 0.25 else 0
        header(d, "Каждый прыжок — удар барабана", f"бит {bi + 1} из 3 · {names[bi]} · {BEATS[names[bi]]['bpm']} BPM")
        for i in range(3):
            cx = CX + (i - 1) * 46
            fill = WHITE if i == bi else (mix(WHITE, 0.55) if i < bi else mix(WHITE, 0.2))
            d.ellipse([cx - 9, 310 - 9, cx + 9, 310 + 9], fill=fill)
        since_b = t - starts[bi]
        if -0.25 <= since_b < 0.9:
            k = 1 - max(0, since_b - 0.5) / 0.4
            lbl = f"БИТ {bi + 1}: {names[bi].upper()}"
            tw = d.textlength(lbl, font=F(64))
            d.rounded_rectangle([CX - tw / 2 - 36, 1260, CX + tw / 2 + 36, 1350], 45, fill=mix(PANEL, k))
            fit_text(d, (CX, 1305), lbl, 800, 64, mix(WHITE, k))
        w.emit(img)
    n = len(lands)
    lines = [("3 БИТА", 80, WHITE, True),
             (f"{n} прыжков — {n} ударов", 48, WHITE, True),
             ("островки стоят ровно по нотам, гравитация одна", 28, GREY, False),
             ("Какой бит лучше: 1, 2 или 3?", 46, INSTR["kick"][0], True)]
    dur = w.finish(img, lines)
    return {"duration": dur, "winner": "голосуют зрители", "result": f"{n} ударов"}


def meta(spec, res):
    b = spec["beats"]
    names = ", ".join(f"{i + 1} — {x} ({BEATS[x]['bpm']} BPM)" for i, x in enumerate(b))
    return {"title": "Шарик прыгает точно в бит 🥁 Какой бит лучше: 1, 2 или 3? #shorts",
            "description": (f"Три коротких барабанных бита: {names}. Каждое приземление — удар. "
                            "Какой зашёл больше? Пишите номер в комментариях."),
            "ig_caption": ("Шарик прыгает точно в бит 🥁 Какой лучше: 1, 2 или 3? Пиши номер 👇 "
                           "#бит #барабаны #satisfying #анимация #ритм"),
            "tags": ["бит", "барабаны", "ритм", "satisfying", "анимация", "shorts"]}
