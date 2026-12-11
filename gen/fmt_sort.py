"""Format: sorting-algorithm race. Both sides sort the SAME array; one step = one comparison."""
import random
from common import *

NAMES = {"bubble": "Пузырьковая", "cocktail": "Шейкерная", "insertion": "Вставками", "selection": "Выбором",
         "shell": "Шелла", "merge": "Слиянием", "quick": "Быстрая", "heap": "Пирамидальная"}
CASES = {"random": "случайный порядок", "nearly": "почти отсортировано", "reversed": "задом наперёд"}


def trace(alg, arr):
    """Return list of (array snapshot, highlighted indices) — one entry per comparison."""
    a = list(arr); out = []

    def cmp(i, j):
        out.append((tuple(a), (i, j)))
        return a[i] > a[j]

    n = len(a)
    if alg == "bubble":
        for e in range(n - 1, 0, -1):
            sw = False
            for i in range(e):
                if cmp(i, i + 1):
                    a[i], a[i + 1] = a[i + 1], a[i]; sw = True
            if not sw:
                break
    elif alg == "cocktail":
        lo, hi, sw = 0, n - 1, True
        while sw:
            sw = False
            for i in range(lo, hi):
                if cmp(i, i + 1):
                    a[i], a[i + 1] = a[i + 1], a[i]; sw = True
            hi -= 1
            for i in range(hi, lo, -1):
                if cmp(i - 1, i):
                    a[i - 1], a[i] = a[i], a[i - 1]; sw = True
            lo += 1
    elif alg == "insertion":
        for i in range(1, n):
            j = i
            while j > 0 and cmp(j - 1, j):
                a[j - 1], a[j] = a[j], a[j - 1]; j -= 1
    elif alg == "selection":
        for i in range(n - 1):
            m = i
            for j in range(i + 1, n):
                if cmp(m, j):
                    m = j
            a[i], a[m] = a[m], a[i]
    elif alg == "shell":
        gap = n // 2
        while gap:
            for i in range(gap, n):
                j = i
                while j >= gap and cmp(j - gap, j):
                    a[j - gap], a[j] = a[j], a[j - gap]; j -= gap
            gap //= 2
    elif alg == "merge":
        def ms(lo, hi):
            if hi - lo < 2:
                return
            mid = (lo + hi) // 2
            ms(lo, mid); ms(mid, hi)
            left, right = a[lo:mid], a[mid:hi]
            i = j = 0; k = lo
            while i < len(left) and j < len(right):
                # display snapshot must stay a permutation: merged part + what is left of both halves
                snap = a[:k] + left[i:] + right[j:] + a[hi:]
                out.append((tuple(snap), (k, k + len(left) - i)))
                if left[i] <= right[j]:
                    a[k] = left[i]; i += 1
                else:
                    a[k] = right[j]; j += 1
                k += 1
            for v in left[i:] + right[j:]:
                a[k] = v; k += 1
        ms(0, n)
    elif alg == "quick":
        def qs(lo, hi):
            if lo >= hi:
                return
            p = hi; i = lo
            for j in range(lo, hi):
                if not cmp(j, p):
                    a[i], a[j] = a[j], a[i]; i += 1
            a[i], a[hi] = a[hi], a[i]
            qs(lo, i - 1); qs(i + 1, hi)
        qs(0, n - 1)
    elif alg == "heap":
        def sift(s, e):
            r = s
            while 2 * r + 1 <= e:
                c = 2 * r + 1; sw = r
                if cmp(c, sw):
                    sw = c
                if c + 1 <= e and cmp(c + 1, sw):
                    sw = c + 1
                if sw == r:
                    return
                a[r], a[sw] = a[sw], a[r]; r = sw
        for s in range((n - 2) // 2, -1, -1):
            sift(s, n - 1)
        for e in range(n - 1, 0, -1):
            a[0], a[e] = a[e], a[0]; sift(0, e - 1)
    out.append((tuple(a), ()))
    assert list(a) == sorted(arr), alg
    return out


def make_array(case, n, seed):
    rng = random.Random(seed)
    a = list(range(1, n + 1))
    if case == "random":
        rng.shuffle(a)
    elif case == "nearly":
        for _ in range(max(2, n // 12)):
            i = rng.randrange(n - 3); j = i + rng.randint(1, 3)
            a[i], a[j] = a[j], a[i]
    else:
        a.reverse()
    return a


def draw_bars(d, side, snap, hi, col, done, disp, fly_min=0.08):
    """disp: value -> displayed (float) position; bars glide to their new slot and lift while moving."""
    x0 = COL_X[side]; top, bot = 380, 1180
    d.rounded_rectangle([x0 - 5, top - 25, x0 + COL_W + 5, bot + 15], 22, fill=PANEL, outline=col, width=4)
    n = len(snap); w = (COL_W - 20) / n
    for i, v in enumerate(snap):
        disp[v] = disp.get(v, i) + (i - disp.get(v, i)) * 0.32
    moving = []
    for v, p in disp.items():
        h = (bot - top - 90) * v / n
        delta = abs(p - snap.index(v)) if False else 0
        moving.append((v, p, h))
    pos_now = {v: i for i, v in enumerate(snap)}
    still = [(v, p, h) for v, p, h in moving if abs(p - pos_now[v]) < fly_min]
    fly = [(v, p, h) for v, p, h in moving if abs(p - pos_now[v]) >= fly_min]
    for v, p, h in still:
        c = WHITE if pos_now[v] in hi else (mix(col, 0.55, WHITE) if done else col)
        d.rectangle([x0 + 10 + p * w + 1, bot - h, x0 + 10 + (p + 1) * w - 1, bot], fill=c)
    for v, p, h in fly:                      # moving bars on top: white, lifted in an arc
        dist = abs(p - pos_now[v])
        lift = min(70, 18 + dist * 14)
        d.rectangle([x0 + 10 + p * w - 1, bot - h - lift, x0 + 10 + (p + 1) * w + 1, bot - lift], fill=WHITE)
        d.rectangle([x0 + 10 + p * w + 1, bot - 6, x0 + 10 + (p + 1) * w - 1, bot], fill=mix(col, 0.35, PANEL))


def render(spec, out, preview=None):
    arr = make_array(spec["case"], spec["n"], spec["seed"])
    tL, tR = trace(spec["left"], arr), trace(spec["right"], arr)
    cols = dict(zip("LR", PALETTES[spec["palette"]]))
    win = "L" if len(tL) <= len(tR) else "R"
    fast = min(len(tL), len(tR))
    per = fast / (13 * FPS)                      # comparisons per frame: winner finishes at ~13 s (may be <1)
    w = Writer(out, preview)
    pL = pR = 0.0; done_at = None
    disps = {"L": {}, "R": {}}
    slow = max(len(tL), len(tR))
    # loser fast-forward: ramp over ~1.5 s to a cap that lets it finish within ~5 s of the winner
    cap = max(12.0, (slow - fast) / (per * FPS * 4.0))
    while True:
        boost = 1.0 if done_at is None else 1.0 + min(cap - 1, (w.t - done_at) * (cap - 1) / 1.5)   # fast-forward the loser
        pL = min(len(tL) - 1, pL + per * boost); pR = min(len(tR) - 1, pR + per * boost)
        img, d = canvas()
        header(d, "Какая сортировка быстрее?", f"один массив: {CASES[spec['case']]}, {spec['n']} чисел")
        for side, tr, p in (("L", tL, pL), ("R", tR, pR)):
            snap, hi = tr[int(p)]
            fin = int(p) >= len(tr) - 1
            alg = spec["left"] if side == "L" else spec["right"]
            draw_bars(d, side, snap, hi, cols[side], fin, disps[side], 1.5 if alg == "merge" else 0.08)
            cx = COL_X[side] + COL_W / 2
            fit_text(d, (cx, 318), NAMES[spec["left"] if side == "L" else spec["right"]], COL_W - 20, 44, cols[side])
            text(d, (cx, 1225), "сравнений", 28, GREY, bold=False)
            text(d, (cx, 1275), f"{int(p) + 1 if not fin else len(tr) - 1}", 52, cols[side])
            if fin:
                text(d, (cx, 1335), "ГОТОВО", 34, WHITE)
            if hi and w.fr % 2 == 0:
                w.sound("tone", f=200 + 900 * snap[hi[0]] / spec["n"], gain=0.12)
        if done_at is None and (pL >= len(tL) - 1 or pR >= len(tR) - 1):
            done_at = w.t; w.sound("whoosh")
        if done_at is not None and done_at + 0.0 < w.t and boost > 1:
            text(d, (CX, 1395), f"проигравший ускорен ×{boost:.0f}", 28, GREY, bold=False)
        w.emit(img)
        if pL >= len(tL) - 1 and pR >= len(tR) - 1:
            break
        if w.t > 28:
            break
    lose = "R" if win == "L" else "L"
    nm = lambda s: NAMES[spec["left"] if s == "L" else spec["right"]]
    lines = [(nm(win).upper(), 84, cols[win], True), ("ПОБЕДИЛА", 56, cols[win], True),
             (f"{len(tL if win == 'L' else tR) - 1} сравнений против {len(tL if lose == 'L' else tR) - 1}", 46, WHITE, True),
             (f"массив: {CASES[spec['case']]}", 34, GREY, False)]
    dur = w.finish(img, lines)
    return {"duration": dur, "winner": nm(win), "result": f"{len(tL) - 1}:{len(tR) - 1}"}


def meta(spec, res):
    a, b = NAMES[spec["left"]], NAMES[spec["right"]]
    return {"title": f"{a} или {b.lower()}: какая сортировка быстрее? #shorts",
            "description": (f"Две сортировки, один и тот же массив ({CASES[spec['case']]}, {spec['n']} чисел). "
                            "Считаем каждое сравнение. Угадали победителя? Какие алгоритмы столкнуть дальше?"),
            "ig_caption": f"Какая сортировка быстрее: {a.lower()} или {b.lower()}? Угадали? 👇 #алгоритмы #программирование #satisfying #сортировка #ктопобедит",
            "tags": ["сортировка", "алгоритмы", "программирование", "satisfying", "визуализация", "shorts"]}


MATCHUPS = [("bubble", "quick", "random"), ("insertion", "quick", "nearly"), ("merge", "quick", "random"),
            ("selection", "insertion", "random"), ("bubble", "cocktail", "random"), ("heap", "merge", "random"),
            ("shell", "insertion", "random"), ("quick", "merge", "reversed"), ("merge", "heap", "reversed"),
            ("selection", "bubble", "nearly"), ("shell", "quick", "random"), ("cocktail", "insertion", "nearly")]
