"""Format: «Битва цветов» (pong-wars style territory fight).

A square field split into a left colour and a right colour. Each side's balls fly through their own
territory; when a ball touches an enemy cell, the cell flips to the ball's colour and the ball bounces.
The outcome is not knowable in advance. Whoever owns more cells when time runs out wins.
Honesty: a single deterministic simulation run per seed; nothing is edited after the fact.
"""
import math, random
from common import *

FIELD = 860
FX0, FY0 = CX - FIELD // 2, 360
RACE_S = 20.0
SUB = 4


class Ball:
    def __init__(self, side, x, y, ang, speed, r, power=3):
        self.side, self.x, self.y, self.r = side, x, y, r
        self.power = self.max_power = power
        self.returning = False
        self.vx, self.vy = speed * math.cos(ang), speed * math.sin(ang)


def simulate_step(grid, balls, n, cell, dt):
    """grid[i][j]: 0 = left colour, 1 = right colour. Ball coordinates in field pixels.

    A ball in attack mode flips enemy cells it touches (power decreases). When power runs out it
    turns back and flies home in 'return' mode, passing through enemy cells without touching them,
    until it is back on its own colour — so a ball can never get trapped jittering in enemy land.
    """
    flips = 0
    for b in balls:
        own = 0 if b.side == "L" else 1
        b.x += b.vx * dt; b.y += b.vy * dt
        if b.x < b.r: b.x, b.vx = b.r, abs(b.vx)
        if b.x > FIELD - b.r: b.x, b.vx = FIELD - b.r, -abs(b.vx)
        if b.y < b.r: b.y, b.vy = b.r, abs(b.vy)
        if b.y > FIELD - b.r: b.y, b.vy = FIELD - b.r, -abs(b.vy)
        ci, cj = min(n - 1, int(b.x // cell)), min(n - 1, int(b.y // cell))
        if grid[ci][cj] == own:
            if b.returning or b.power < b.max_power:
                b.returning = False
                b.power = b.max_power                  # recharge at home
        if b.returning:
            continue
        hit_x = hit_y = False
        for ang in (0, math.pi / 2, math.pi, 3 * math.pi / 2):
            px, py = b.x + math.cos(ang) * b.r, b.y + math.sin(ang) * b.r
            i, j = int(px // cell), int(py // cell)
            if 0 <= i < n and 0 <= j < n and grid[i][j] != own:
                grid[i][j] = own; flips += 1
                b.power -= 1
                if abs(math.cos(ang)) > 0.5:
                    hit_x = True
                else:
                    hit_y = True
                if b.power <= 0:
                    break
        if b.power <= 0:                               # exhausted: turn round and fly home
            b.vx, b.vy = -b.vx, -b.vy
            b.returning = True
        # while it still has power the ball ploughs straight through enemy cells
    return flips


def setup(spec):
    n = spec["grid"]; cell = FIELD / n
    grid = [[0 if i < n // 2 else 1 for j in range(n)] for i in range(n)]
    rng = random.Random(spec["seed"])
    balls = []
    for side, cnt, spd, pw in (("L", spec["nL"], spec["vL"], spec.get("pL", 5)), ("R", spec["nR"], spec["vR"], spec.get("pR", 5))):
        for k in range(cnt):
            x = FIELD * (0.25 if side == "L" else 0.75) + rng.uniform(-60, 60)
            y = FIELD * (k + 1) / (cnt + 1)
            ang = rng.uniform(0, 2 * math.pi)
            balls.append(Ball(side, x, y, ang, spd * 10 * cell, cell * 0.42, pw))
    return grid, balls, n, cell


def label(cnt, spd):
    sp = {0.7: "медленный", 1.0: "", 1.4: "быстрый", 2.0: "очень быстрый"}.get(spd, f"×{spd:g}")
    word = "шар" if cnt == 1 else ("шара" if cnt < 5 else "шаров")
    if cnt > 1 and sp:
        sp = {"медленный": "медленных", "быстрый": "быстрых", "очень быстрый": "очень быстрых"}.get(sp, sp)
    return f"{cnt} {sp + ' ' if sp else ''}{word}".strip()


# colour names per palette (same order as common.PALETTES): used when both sides have identical balls
COLOR_NAMES = [("оранжевый", "голубой"), ("розовый", "зелёный"), ("жёлтый", "фиолетовый"),
               ("красный", "бирюзовый"), ("синий", "оранжевый")]


def mirror(spec):
    return (spec["nL"], spec["vL"]) == (spec["nR"], spec["vR"])


def side_name(spec, side):
    """Winner/side name: the rule label, or the colour when both sides are identical."""
    if mirror(spec):
        return COLOR_NAMES[spec["palette"] % len(COLOR_NAMES)]["LR".index(side)]
    return label(spec["n" + side], spec["v" + side])


def render(spec, out, preview=None):
    grid, balls, n, cell = setup(spec)
    cols = dict(zip("LR", PALETTES[spec["palette"]]))
    dark = {k: mix(v, 0.55, BG) for k, v in cols.items()}
    w = Writer(out, preview)
    frames = int(RACE_S * FPS)
    img = None
    sub = (f"одинаковые шары: {label(spec['nL'], spec['vL'])} у каждого цвета" if mirror(spec)
           else f"слева {label(spec['nL'], spec['vL'])}, справа {label(spec['nR'], spec['vR'])}")
    for f in range(frames + 1):
        if f > 0:
            fl = 0
            for _ in range(SUB):
                fl += simulate_step(grid, balls, n, cell, 1 / FPS / SUB)
            if fl and f % 2 == 0:
                w.sound("tone", f=500 + 30 * (f % 12), gain=0.08, len=0.04)
        left = sum(1 for i in range(n) for j in range(n) if grid[i][j] == 0)
        pL = left / (n * n)
        img, d = canvas()
        header(d, "Кто захватит больше поля?", sub)
        for i in range(n):
            for j in range(n):
                c = dark["L"] if grid[i][j] == 0 else dark["R"]
                d.rectangle([FX0 + i * cell, FY0 + j * cell, FX0 + (i + 1) * cell - 1, FY0 + (j + 1) * cell - 1], fill=c)
        for b in balls:
            c = cols["L"] if b.side == "L" else cols["R"]
            d.ellipse([FX0 + b.x - b.r, FY0 + b.y - b.r, FX0 + b.x + b.r, FY0 + b.y + b.r], fill=c, outline=WHITE, width=3)
        # score bar
        by = FY0 + FIELD + 40
        d.rounded_rectangle([FX0, by, FX0 + FIELD, by + 26], 13, fill=cols["R"])
        d.rounded_rectangle([FX0, by, FX0 + FIELD * pL, by + 26], 13, fill=cols["L"])
        text(d, (FX0 + 10, by + 75), f"{pL * 100:.0f}%", 56, cols["L"], "lm")
        text(d, (FX0 + FIELD - 10, by + 75), f"{(1 - pL) * 100:.0f}%", 56, cols["R"], "rm")
        rem = max(0.0, RACE_S - f / FPS)
        text(d, (CX, by + 75), f"{rem:.0f}", 50, WHITE)
        if f % FPS == 0 and rem <= 5 and rem > 0:
            w.sound("clock")
        w.emit(img)
    left = sum(1 for i in range(n) for j in range(n) if grid[i][j] == 0)
    right = n * n - left
    if left == right:
        lines = [("НИЧЬЯ", 84, WHITE, True), (f"{left} : {right} клеток", 46, WHITE, True)]
        winner = "ничья"
    else:
        win = "L" if left > right else "R"
        winner = side_name(spec, win)
        plural = spec["n" + win] > 1 and not mirror(spec)
        lines = [(winner.upper(), 70, cols[win], True), ("ПОБЕДИЛИ" if plural else "ПОБЕДИЛ", 56, cols[win], True),
                 (f"{max(left, right)} клеток против {min(left, right)}", 46, WHITE, True),
                 ("одна честная симуляция, без монтажа", 30, GREY, False)]
    dur = w.finish(img, lines)
    return {"duration": dur, "winner": winner, "result": f"{left}:{right}"}


def meta(spec, res):
    a, b = label(spec["nL"], spec["vL"]), label(spec["nR"], spec["vR"])
    if mirror(spec):
        cl, cr = side_name(spec, "L"), side_name(spec, "R")
        return {"title": f"Битва цветов: {cl} против {cr}, шары одинаковые. Кто захватит поле? #shorts",
                "description": (f"{cl.capitalize()} и {cr}: у каждого {a}, скорость одинаковая. Шар перекрашивает чужие клетки. "
                                "20 секунд — у кого больше поля, тот победил. За кого болели?"),
                "ig_caption": f"Битва цветов: {cl} против {cr}, шары одинаковые. За кого болели? 👇 #симуляция #satisfying #битвацветов #ктопобедит #анимация",
                "tags": ["битва цветов", "симуляция", "satisfying", "кто победит", "анимация", "shorts"]}
    return {"title": f"Битва цветов: {a} или {b}? Кто захватит поле? #shorts",
            "description": (f"Слева {a}, справа {b}. Шар перекрашивает чужие клетки и отскакивает. "
                            "20 секунд — у кого больше поля, тот победил. За кого болели? Какие правила дальше?"),
            "ig_caption": f"Битва цветов: {a} или {b}? За кого болели? 👇 #симуляция #satisfying #битвацветов #ктопобедит #анимация",
            "tags": ["битва цветов", "симуляция", "satisfying", "кто победит", "анимация", "shorts"]}


# (nL, vL, nR, vR, grid). Speeds are in cells per second /10 units (1.0 = 10 cells/s).
MATCHUPS = [(1, 1.0, 1, 1.0, 20), (1, 1.4, 2, 0.7, 20), (1, 2.0, 3, 0.7, 24), (2, 1.0, 2, 1.0, 24),
            (1, 1.0, 2, 0.7, 20), (3, 1.0, 1, 2.0, 24), (2, 1.4, 4, 0.7, 28), (1, 1.4, 1, 1.0, 20),
            (4, 1.0, 4, 1.0, 28), (1, 2.0, 2, 1.0, 24)]
