"""Make the next Short: pick an unused matchup, balance it, render it, write metadata.

    python3 make.py OUT_DIR [--index N]

Reads catalog.json and OUT_DIR/log.json (history), writes
OUT_DIR/videos/<date>_<n>.mp4 and appends to log.json. Prints the metadata as JSON.
"""
import datetime, json, os, subprocess, sys
from balance import tune, TARGET
from render import render, short_label, long_label, PALETTES, TARGET_REAL

HERE = os.path.dirname(os.path.abspath(__file__))


def title_for(L, R):
    a, b = short_label(L), short_label(R)
    if L["grow"] == R["grow"]:
        a, b = long_label(L), long_label(R)
    return f"{a} против {b}. Кто победит? #shorts"


def main_race(out):
    os.makedirs(os.path.join(out, "videos"), exist_ok=True)
    log_path = os.path.join(out, "log.json")
    log = json.load(open(log_path)) if os.path.exists(log_path) else []
    catalog = json.load(open(os.path.join(HERE, "catalog.json")))
    used = {e["catalog_index"] for e in log if "catalog_index" in e}
    if "--index" in sys.argv:
        order = [int(sys.argv[sys.argv.index("--index") + 1])]
    else:
        order = [i for i in range(len(catalog)) if i not in used] or list(range(len(catalog)))
    for idx in order:
        L, R = catalog[idx]["left"], catalog[idx]["right"]
        if L["grow"] == "balls" and R["grow"] == "damage":
            L, R = R, L  # keep the single damage ball on the left for consistency
        t = tune(L, R)
        if t is None:
            print(f"skip {idx}: no watchable balance", file=sys.stderr)
            continue
        break
    else:
        sys.exit("no matchup could be balanced")
    run = t["run"]
    spec = {"left": L, "right": R, "base": t["base"], "g": t["g"], "seed": t["seed"],
            "target": TARGET, "t_slow": run["t_pen"],
            "speed": max(0.6, min(1.6, run["t_pen"] / TARGET_REAL)),
            "palette": len(log) % len(PALETTES), "share": t["share"]}
    date = datetime.date.today().isoformat()
    name = f"{date}_{len(log) + 1:03d}"
    tmp_v = os.path.join(out, "videos", name + ".tmp.mp4")
    tmp_a = os.path.join(out, name + ".wav")
    final = os.path.join(out, "videos", name + ".mp4")
    res = render(spec, tmp_v, tmp_a)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp_v, "-i", tmp_a, "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-shortest", final], check=True)
    os.remove(tmp_v); os.remove(tmp_a)
    won = "L" if res["L"] >= res["R"] else "R"
    meta = {
        "name": name, "date": date, "catalog_index": idx, "file": f"videos/{name}.mp4",
        "title": title_for(L, R),
        "description": (f"Слева {long_label(L)}, справа {long_label(R)}. "
                        "Угадали победителя до финальной стены? "
                        "Пишите в комментариях, какие правила взять дальше."),
        "tags": ["шары", "симуляция", "анимация", "кто победит", "satisfying", "shorts"],
        "ig_caption": (f"Кто пробьёт больше стен: {long_label(L)} или {long_label(R)}? Угадали до финала? 👇 "
                       "#симуляция #анимация #шары #satisfying #ктопобедит"),
        "result": f"{res['L']}:{res['R']}", "winner": short_label(L if won == 'L' else R),
        "share": t["share"], "duration": round(res["duration"], 1), "spec": spec,
        "format": "race", "published": False,
    }
    log.append(meta)
    json.dump(log, open(log_path, "w"), ensure_ascii=False, indent=1)
    print(json.dumps(meta, ensure_ascii=False))


def main_other(out, fmt):
    import importlib
    mod = importlib.import_module("fmt_" + fmt)
    os.makedirs(os.path.join(out, "videos"), exist_ok=True)
    log_path = os.path.join(out, "log.json")
    log = json.load(open(log_path)) if os.path.exists(log_path) else []
    used = {e.get("matchup") for e in log if e.get("format") == fmt}
    if "--index" in sys.argv:
        idx = int(sys.argv[sys.argv.index("--index") + 1])
    else:
        free = [i for i in range(len(mod.MATCHUPS)) if i not in used]
        if not free:
            sys.exit(f"all {fmt} matchups used: add new ones to MATCHUPS in fmt_{fmt}.py")
        idx = free[0]
    m = mod.MATCHUPS[idx]
    spec = {"palette": len(log) % len(PALETTES)}
    if hasattr(mod, "spec_from"):
        spec.update(mod.spec_from(m, idx))
    elif fmt == "quiz":
        spec["rounds"] = [list(p) for p in m]
    elif fmt == "territory":
        spec.update({"nL": m[0], "vL": m[1], "nR": m[2], "vR": m[3], "grid": m[4], "seed": idx + 1})
    else:
        spec.update({"left": m[0], "right": m[1]})
    if fmt == "sort":
        spec.update({"case": m[2], "n": 40, "seed": idx + 1})
    elif fmt == "speed":
        spec["distance"] = m[2]
    date = datetime.date.today().isoformat()
    name = f"{date}_{len(log) + 1:03d}"
    final = os.path.join(out, "videos", name + ".mp4")
    res = mod.render(spec, final)
    meta = {"name": name, "date": date, "format": fmt, "matchup": idx, "file": f"videos/{name}.mp4",
            **mod.meta(spec, res), "result": res["result"], "winner": res["winner"],
            "duration": round(res["duration"], 1), "spec": spec, "published": False}
    log.append(meta)
    json.dump(log, open(log_path, "w"), ensure_ascii=False, indent=1)
    print(json.dumps(meta, ensure_ascii=False))


if __name__ == "__main__":
    out = sys.argv[1]
    fmt = sys.argv[sys.argv.index("--format") + 1] if "--format" in sys.argv else "race"
    if fmt == "race":
        main_race(out)
    else:
        main_other(out, fmt)
