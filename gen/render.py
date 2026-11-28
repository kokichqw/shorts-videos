"""Render one race to a 1080x1920 Shorts MP4 (side-by-side arenas, Shorts-safe layout)."""
import math, random, subprocess, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from engine import Arena, W, H, WALL_H

OW, OH, FPS = 1080, 1920, 30
AXK = {"L": 95, "R": 555}       # symmetric around the frame centre
AYA = 350
CX = 540                      # objects are centred in the frame
TARGET_REAL = 15.0            # seconds of race before the slow-motion finish
SLOW = 0.35
SIM_DT = 1 / 240
BG = (13, 17, 30); PANEL = (22, 28, 46)
WHITE = (240, 244, 255); GREY = (140, 150, 175)
PALETTES = [((255, 138, 61), (61, 214, 255)), ((255, 92, 160), (140, 235, 90)),
            ((255, 205, 60), (170, 120, 255)), ((255, 85, 85), (60, 220, 190)),
            ((90, 170, 255), (255, 150, 60))]
WALL_COLORS = [(90, 105, 140), (110, 90, 150), (150, 85, 130), (170, 95, 90), (175, 130, 70),
               (120, 150, 80), (70, 150, 130), (70, 120, 170), (100, 90, 190), (160, 80, 170),
               (190, 80, 110), (200, 120, 60)]
FONT = "/usr/share/fonts/opentype/inter/"
_fc = {}


def F(name, size):
    key = (name, size)
    if key not in _fc:
        _fc[key] = ImageFont.truetype(FONT + name, size)
    return _fc[key]


def fmt(v):
    v = float(v)
    if v < 10000:
        return str(int(round(v))) if abs(v - round(v)) < 1e-9 else f"{v:.1f}".replace(".", ",")
    for div, suf in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if v >= div:
            return f"{v / div:.1f}".replace(".", ",").replace(",0", "") + suf
    return str(int(v))


def knum(k):
    return str(int(k)) if float(k).is_integer() else str(k).replace(".", ",")


def balls_word(n):
    n = int(n)
    if n % 10 == 1 and n % 100 != 11:
        return "шар"
    if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        return "шара"
    return "шаров"


def short_label(rule):
    sign = "+" if rule["op"] == "add" else "×"
    k = knum(rule["k"])
    if rule["grow"] == "damage":
        return f"{sign}{k} урон"
    return f"{sign}{k} {balls_word(rule['k']) if rule['op'] == 'add' else 'шара'}"


def long_label(rule):
    return f"{short_label(rule)} за {'удар' if rule['on'] == 'hit' else 'стену'}"


def text_c(d, xy, s, font, fill, anchor="mm"):
    d.text(xy, s, font=font, fill=fill, anchor=anchor)


def mix(c, k, base=BG):
    return tuple(int(base[i] + (c[i] - base[i]) * k) for i in range(3))


class Fx:
    def __init__(self):
        self.parts, self.pops = [], []
        self.rng = random.Random(7)

    def burst(self, kind, x, color):
        for _ in range(22):
            self.parts.append([AXK[kind] + x + self.rng.uniform(-120, 120), AYA + WALL_H / 2,
                               self.rng.uniform(-400, 400), self.rng.uniform(-300, 500),
                               self.rng.uniform(8, 20), 0.8, color])

    def pop(self, kind, x, s, color):
        self.pops.append([AXK[kind] + min(W - 60, max(60, x)), AYA + WALL_H + 34, s, 0.7, color])

    def step(self, dt):
        for p in self.parts:
            p[0] += p[2] * dt; p[1] += p[3] * dt; p[3] += 1600 * dt; p[5] -= dt
        self.parts = [p for p in self.parts if p[5] > 0 and 0 < p[0] < OW]
        for p in self.pops:
            p[1] += 90 * dt; p[3] -= dt
        self.pops = [p for p in self.pops if p[3] > 0]

    def draw(self, d):
        for x, y, _, _, s, life, c in self.parts:
            d.rectangle([x - s / 2, y - s / 2, x + s / 2, y + s / 2], fill=mix(c, life / 0.8))
        for x, y, s, life, c in self.pops:
            text_c(d, (x, y), s, F("Inter-Black.otf", 34), mix(c, life / 0.7))


class Scene:
    def __init__(self, spec):
        self.spec = spec
        self.cols = {"L": PALETTES[spec["palette"]][0], "R": PALETTES[spec["palette"]][1]}

    def arenas(self):
        s = self.spec
        return (Arena("L", s["left"], s["base"], s["g"], s["seed"]),
                Arena("R", s["right"], s["base"], s["g"], s["seed"] + 1000))

    def draw_arena(self, d, ar, t_real, speed):
        color = self.cols[ar.kind]
        AX = AXK[ar.kind]
        ox = AX + math.sin(t_real * 90) * ar.shake * 8
        oy = AYA
        d.rounded_rectangle([AX - 5, oy - 5, AX + W + 5, oy + H + 5], 22, fill=PANEL, outline=color, width=4)
        wc = WALL_COLORS[ar.walls % len(WALL_COLORS)]
        d.rounded_rectangle([ox, oy, ox + W, oy + WALL_H], 16, fill=tuple(c // 2 for c in wc))
        frac = max(0.0, ar.hp / ar.hp_max)
        if frac > 0.03:
            d.rounded_rectangle([ox, oy, ox + W * frac, oy + WALL_H], 16, fill=wc)
        text_c(d, (ox + 20, oy + WALL_H / 2), f"#{ar.walls + 1}", F("Inter-Black.otf", 34), WHITE, "lm")
        text_c(d, (ox + W / 2 + 20, oy + WALL_H / 2), f"{fmt(max(0, ar.hp))} HP", F("Inter-Black.otf", 34), WHITE)
        r = ar.r
        if not ar.many:
            x, y = ox + ar.x[0], oy + ar.y[0]
            for k in (3, 2, 1):
                tx = x - ar.vx[0] / FPS * speed * k / 3; ty = y - ar.vy[0] / FPS * speed * k / 3
                rr = r * (1 - 0.15 * k)
                d.ellipse([tx - rr, ty - rr, tx + rr, ty + rr], fill=mix(color, 0.18 * (4 - k) / 3, PANEL))
            d.ellipse([x - r, y - r, x + r, y + r], fill=WHITE if ar.flash[0] > 0.5 else color)
            s = fmt(ar.damage)
            text_c(d, (x, y), s, F("Inter-Black.otf", 24 if len(s) < 3 else 19 if len(s) < 4 else 15), BG)
        else:
            for x, y, fl in zip(ox + ar.x, oy + ar.y, ar.flash):
                d.ellipse([x - r, y - r, x + r, y + r], fill=WHITE if fl > 0.5 else color)
        cx = AX + W / 2
        text_c(d, (cx, oy + H + 42), long_label(ar.rule), F("Inter-ExtraBold.otf", 30), GREY)
        if ar.many:
            cnt = f"шаров: {fmt(ar.n)}"
        else:
            cnt = f"урон: {fmt(ar.damage)}"
        text_c(d, (cx, oy + H + 96), cnt, F("Inter-Black.otf", 48), color)

    def draw_header(self, d, a, b, pulse):
        text_c(d, (CX, 205), "Кто пробьёт больше стен?", F("Inter-Black.otf", 52), WHITE)
        sa = 84 + int(pulse.get("L", 0) * 24); sb = 84 + int(pulse.get("R", 0) * 24)
        text_c(d, (CX - 30, 290), str(a.walls), F("Inter-Black.otf", sa), self.cols["L"], "rm")
        text_c(d, (CX, 286), ":", F("Inter-Black.otf", 84), WHITE)
        text_c(d, (CX + 30, 290), str(b.walls), F("Inter-Black.otf", sb), self.cols["R"], "lm")
        text_c(d, (AXK["L"] + 10, 290), "стен", F("Inter-ExtraBold.otf", 26), GREY, "lm")
        text_c(d, (AXK["R"] + W - 10, 290), "стен", F("Inter-ExtraBold.otf", 26), GREY, "rm")

    def frame(self, a, b, fx, t_real, pulse, speed, banner=0.0):
        img = Image.new("RGB", (OW, OH), BG)
        d = ImageDraw.Draw(img)
        self.draw_header(d, a, b, pulse)
        self.draw_arena(d, a, t_real, speed)
        self.draw_arena(d, b, t_real, speed)
        fx.draw(d)
        if banner > 0:
            y = AYA + H / 2
            s = 1 + 0.2 * (1 - banner)
            col = mix(WHITE, min(1, banner * 1.5))
            d.rounded_rectangle([CX - 300 * s, y - 70 * s, CX + 300 * s, y + 70 * s], 34, fill=BG, outline=col, width=6)
            text_c(d, (CX, y), "ФИНАЛЬНАЯ СТЕНА", F("Inter-Black.otf", int(54 * s)), col)
        return img

    def end_card(self, base, k, a, b):
        img = Image.blend(base, Image.new("RGB", (OW, OH), BG), 0.9 * k)
        if k < 0.6:
            return img
        d = ImageDraw.Draw(img)
        cy = 820
        won = "L" if a.walls >= b.walls else "R"
        wr = self.spec["left"] if won == "L" else self.spec["right"]
        col = self.cols[won]
        text_c(d, (CX, cy - 200), short_label(wr).upper(), F("Inter-Black.otf", 100), col)
        text_c(d, (CX, cy - 110), "ПОБЕДИЛ", F("Inter-Black.otf", 62), col)
        hi, lo = max(a.walls, b.walls), min(a.walls, b.walls)
        text_c(d, (CX, cy - 10), f"{hi} стен против {lo}", F("Inter-Black.otf", 62), WHITE)
        for i, ar in enumerate((a, b)):
            line = (f"1 шар → {fmt(ar.n)} {balls_word(ar.n)}" if ar.many
                    else f"урон за удар: 1 → {fmt(ar.damage)}")
            text_c(d, (CX, cy + 75 + 55 * i), line, F("Inter-ExtraBold.otf", 38), self.cols[ar.kind])
        text_c(d, (CX, cy + 230), f"Так же закончилось {self.spec['share']}", F("Inter-ExtraBold.otf", 36), GREY)
        text_c(d, (CX, cy + 278), "прогонов симуляции", F("Inter-ExtraBold.otf", 36), GREY)
        return img


def render(spec, out_video, out_audio, preview=None):
    sc = Scene(spec)
    a, b = sc.arenas()
    t_slow = spec["t_slow"]
    speed_n = spec["speed"]
    fx = Fx()
    sa, sb = sc.arenas()
    start_img = sc.frame(sa, sb, Fx(), 0, {}, speed_n)
    fr, ts = 0, 0.0
    audio, pulse, banner_t = [], {}, None
    proc = None
    if out_video:
        proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                                 "-s", f"{OW}x{OH}", "-r", str(FPS), "-i", "-", "-c:v", "libx264",
                                 "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", out_video],
                                stdin=subprocess.PIPE)

    def emit(img):
        nonlocal fr
        if preview is not None and fr in preview:
            img.save(f"prev_{fr:04d}.jpg", quality=90)
        if proc:
            proc.stdin.write(img.tobytes())
        fr += 1

    target = spec["target"]
    while max(a.walls, b.walls) < target:
        t_real = fr / FPS
        rate = SLOW if ts >= t_slow else speed_n
        budget = rate / FPS
        while budget > 1e-9 and max(a.walls, b.walls) < target:
            dt = min(SIM_DT, budget)
            for ar in (a, b):
                ar.step(dt)
                hits = [e for e in ar.events if e[0] == "hit"]
                if hits:
                    audio.append((t_real, "hit_one" if not ar.many else "hit_many", len(hits), ar.damage))
                    if not ar.many:
                        fx.pop(ar.kind, hits[-1][1], f"-{fmt(hits[-1][2])}", sc.cols[ar.kind])
                for e in ar.events:
                    if e[0] == "break":
                        audio.append((t_real, "break", 1, 0))
                        fx.burst(ar.kind, e[1], WALL_COLORS[(e[2] - 1) % len(WALL_COLORS)])
                        pulse[ar.kind] = 1.0
            budget -= dt; ts += dt
            if banner_t is None and ts >= t_slow:
                banner_t = t_real
                audio.append((t_real, "final", 1, 0))
        fx.step(1 / FPS * (0.4 if rate == SLOW else 1))
        for k in pulse:
            pulse[k] = max(0, pulse[k] - 3 / FPS)
        banner = 0.0
        if banner_t is not None and t_real - banner_t < 1.4:
            banner = 1 - (t_real - banner_t) / 1.4
        emit(sc.frame(a, b, fx, t_real, pulse, speed_n, banner))
        if fr > FPS * 60:
            raise RuntimeError("race too long")
    t_fin = fr / FPS
    audio.append((t_fin, "end", 1, 0))
    base = sc.frame(a, b, fx, t_fin, {}, speed_n)
    for i in range(int(4.6 * FPS)):
        emit(sc.end_card(base, min(1, i / (0.4 * FPS)), a, b))
    last = sc.end_card(base, 1, a, b)
    nx = int(0.6 * FPS)
    for i in range(nx):
        emit(Image.blend(last, start_img, (i + 1) / nx))
    if proc:
        proc.stdin.close(); proc.wait()
    dur = fr / FPS
    if out_audio:
        make_audio(audio, dur, out_audio)
    return {"duration": dur, "L": a.walls, "R": b.walls, "nL": a.n, "nR": b.n,
            "dL": a.damage, "dR": b.damage}


def make_audio(events, dur, path):
    sr = 44100
    out = np.zeros(int(sr * (dur + 1)), np.float32)
    rng = np.random.default_rng(3)

    def add(t, sig, gain):
        i = int(t * sr); j = min(len(out), i + len(sig))
        if i < len(out):
            out[i:j] += sig[: j - i] * gain

    def tone(freq, length, decay):
        tt = np.arange(int(sr * length)) / sr
        return np.sin(2 * np.pi * freq * tt) * np.exp(-tt * decay)

    last_one = -1
    for t, kind, n, dmg in events:
        if kind == "hit_one" and t - last_one > 0.03:
            last_one = t
            f0 = 320 + 120 * math.log2(1 + float(dmg))
            add(t, tone(min(1500, f0), 0.12, 38), 0.32)
        elif kind == "hit_many":
            tick = rng.standard_normal(int(sr * 0.03)) * np.exp(-np.arange(int(sr * 0.03)) / sr * 140)
            add(t, tick, 0.12 * min(4, math.sqrt(n)))
        elif kind == "break":
            tt = np.arange(int(sr * 0.35)) / sr
            sig = np.sin(2 * np.pi * (90 - 40 * tt) * tt) * np.exp(-tt * 10) * 0.7 + \
                rng.standard_normal(len(tt)) * np.exp(-tt * 25) * 0.25
            add(t, sig, 0.8)
        elif kind == "final":
            tt = np.arange(int(sr * 0.9)) / sr
            add(t, np.sin(2 * np.pi * (300 + 900 * tt) * tt) * np.sin(np.pi * tt / 0.9), 0.35)
        elif kind == "end":
            for i, fq in enumerate((523, 659, 784, 1047)):
                add(t + i * 0.09, tone(fq, 0.6, 5), 0.25)
    out /= max(1e-6, np.abs(out).max()) / 0.85
    pcm = (out[: int(sr * dur)] * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm.tobytes())
