"""Vectorised two-arena ball race.

Each side starts with ONE ball dealing 1 damage. A side has one growth rule:
    {"grow": "damage"|"balls", "op": "add"|"mul", "k": number, "on": "hit"|"wall"}
  damage/add/hit  : damage per hit += k after every hit
  damage/mul/hit  : damage per hit *= k after every hit
  damage/*/wall   : same, but applied when a wall breaks
  balls/add/hit   : every hit spawns k new balls
  balls/mul/hit   : every hitting ball becomes k balls
  balls/add/wall  : a wall break spawns k new balls
  balls/mul/wall  : a wall break multiplies the ball count by k
Both sides face identical walls: wall n has HP = round(base * g**(n-1)).
"""
import math
import numpy as np

W, H, WALL_H = 430, 860, 80
SPEED = 2300.0
R_ONE, R_MANY = 26, 5
MAX_BALLS = 3000
ANG_MIN, ANG_MAX = math.radians(52), math.radians(128)


def wall_hp(n, base, g):
    return max(1, int(round(base * g ** (n - 1))))


class Arena:
    def __init__(self, kind, rule, base, g, seed):
        self.kind, self.rule, self.base, self.g = kind, rule, base, g
        self.rng = np.random.default_rng(seed)
        self.many = rule["grow"] == "balls"
        self.r = R_MANY if self.many else R_ONE
        a = -math.radians(62) + self.rng.uniform(-0.15, 0.15)
        self.x = np.array([W * 0.5]); self.y = np.array([H - 100.0])
        self.vx = np.array([SPEED * math.cos(a)]); self.vy = np.array([SPEED * math.sin(a)])
        self.flash = np.zeros(1)
        self.damage = 1.0
        self.walls = 0
        self.hp_max = wall_hp(1, base, g); self.hp = self.hp_max
        self.events = []
        self.shake = 0.0
        self.overflow = False

    @property
    def n(self):
        return len(self.x)

    def _spawn(self, xs, ys, count_each):
        if count_each <= 0 or len(xs) == 0:
            return
        xs = np.repeat(xs, count_each); ys = np.repeat(ys, count_each)
        m = len(xs)
        ang = self.rng.uniform(ANG_MIN, ANG_MAX, m)  # downward (vy > 0)
        self.x = np.concatenate([self.x, xs]); self.y = np.concatenate([self.y, ys])
        self.vx = np.concatenate([self.vx, SPEED * np.cos(ang)])
        self.vy = np.concatenate([self.vy, SPEED * np.sin(ang)])
        self.flash = np.concatenate([self.flash, np.ones(m)])
        if self.n > MAX_BALLS:
            self.overflow = True

    def _break_wall(self, at_x):
        self.walls += 1
        self.events.append(("break", at_x, self.walls))
        self.shake = 1.0
        r = self.rule
        if r["on"] == "wall":
            if r["grow"] == "damage":
                self.damage = self.damage + r["k"] if r["op"] == "add" else self.damage * r["k"]
            elif r["op"] == "add":
                self._spawn(np.array([W / 2]), np.array([WALL_H + 40.0]), int(r["k"]))
            else:
                extra = int(round(self.n * (r["k"] - 1)))
                idx = self.rng.integers(0, self.n, extra)
                self._spawn(self.x[idx], self.y[idx], 1)
        self.hp_max = wall_hp(self.walls + 1, self.base, self.g)
        self.hp = self.hp_max

    def step(self, dt):
        self.events = []
        r = self.r
        self.x += self.vx * dt; self.y += self.vy * dt
        self.flash = np.maximum(0, self.flash - dt * 4)
        m = self.x < r; self.x[m] = r; self.vx[m] = np.abs(self.vx[m])
        m = self.x > W - r; self.x[m] = W - r; self.vx[m] = -np.abs(self.vx[m])
        m = self.y > H - r; self.y[m] = H - r; self.vy[m] = -np.abs(self.vy[m])
        hit = (self.y < WALL_H + r) & (self.vy < 0)
        idx = np.nonzero(hit)[0]
        if len(idx):
            self.y[idx] = WALL_H + r
            ang = np.arctan2(np.abs(self.vy[idx]), self.vx[idx]) + self.rng.uniform(-0.12, 0.12, len(idx))
            ang = np.clip(ang, ANG_MIN, ANG_MAX)
            self.vx[idx] = SPEED * np.cos(ang); self.vy[idx] = SPEED * np.sin(ang)
            self.flash[idx] = 1.0
            rule = self.rule
            for i in idx:
                d = self.damage
                self.hp -= d
                self.events.append(("hit", float(self.x[i]), d))
                if rule["on"] == "hit" and rule["grow"] == "damage":
                    self.damage = d + rule["k"] if rule["op"] == "add" else d * rule["k"]
                while self.hp <= 0:
                    carry = -self.hp
                    self._break_wall(float(self.x[i]))
                    self.hp -= carry
            if rule["on"] == "hit" and rule["grow"] == "balls":
                each = int(rule["k"]) if rule["op"] == "add" else int(rule["k"]) - 1
                self._spawn(self.x[idx], self.y[idx], each)
        self.shake = max(0.0, self.shake - dt * 3)


def race(left, right, base, g, seed, target, dt=1 / 120, t_max=60.0, record=False):
    a = Arena("L", left, base, g, seed)
    b = Arena("R", right, base, g, seed + 1000)
    t, lead, changes, t_pen = 0.0, None, 0, None
    while max(a.walls, b.walls) < target and t < t_max:
        a.step(dt); b.step(dt); t += dt
        if t_pen is None and max(a.walls, b.walls) >= target - 1:
            t_pen = t
        if a.overflow or b.overflow:
            return None
        cur = "L" if a.walls > b.walls else "R" if b.walls > a.walls else lead
        if cur != lead and lead is not None:
            changes += 1
        lead = cur
    if t >= t_max:
        return None
    win = "L" if a.walls >= target else "R"
    return {"t": t, "t_pen": t_pen, "win": win, "L": a.walls, "R": b.walls, "margin": abs(a.walls - b.walls),
            "changes": changes, "nL": a.n, "nR": b.n, "dL": a.damage, "dR": b.damage}
