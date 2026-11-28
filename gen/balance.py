"""Pick wall parameters and a seed that make an honest, watchable race."""
import itertools, time
from engine import race

BASES = [1, 2, 4, 8, 16, 32]
GROWTHS = [1.0, 1.5, 2.0, 3.0]
TARGET = 10
SEEDS = 6


def evaluate(left, right, base, g, seeds=SEEDS):
    runs = []
    for s in range(1, seeds + 1):
        r = race(left, right, base, g, s, TARGET, t_max=45)
        if r is None:
            return None
        runs.append((s, r))
    return runs


def score(runs):
    ts = [r["t"] for _, r in runs]
    wins = [r["win"] for _, r in runs]
    maj = max(set(wins), key=wins.count)
    share = wins.count(maj) / len(wins)
    avg_t = sum(ts) / len(ts)
    margin = sum(r["margin"] for _, r in runs) / len(runs)
    changes = sum(r["changes"] for _, r in runs) / len(runs)
    # want ~10-24 s of simulated race, close margins, some lead changes
    s = -abs(avg_t - 15) * 0.6 - margin * 1.5 + changes * 1.2
    if avg_t < 6 or avg_t > 35:
        s -= 50
    return s, maj, share


def tune(left, right, verbose=False):
    best = None
    for base, g in itertools.product(BASES, GROWTHS):
        runs = evaluate(left, right, base, g)
        if runs is None:
            continue
        s, maj, share = score(runs)
        if verbose:
            print(base, g, round(s, 1), maj, share, [round(r["t"], 1) for _, r in runs])
        if best is None or s > best[0]:
            best = (s, base, g, runs, maj, share)
    if best is None:
        return None
    s, base, g, runs, maj, share = best
    # honest pick: a run won by the side that wins most runs; prefer drama inside that
    cands = [(r["changes"] * 2 - r["margin"], seed, r) for seed, r in runs if r["win"] == maj]
    _, seed, r = max(cands)
    return {"base": base, "g": g, "seed": seed, "run": r, "majority": maj,
            "share": f"{int(share * len(runs))} из {len(runs)}"}


if __name__ == "__main__":
    import json, sys
    L = json.loads(sys.argv[1]); R = json.loads(sys.argv[2])
    t0 = time.time()
    print(tune(L, R, verbose=True), round(time.time() - t0, 1), "s")
