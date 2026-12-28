"""Compare default vs tuned knobs, metriques points ET positions, 2000 runs seed 42."""
import json
from pathlib import Path

import numpy as np

from .simulate import SimParams
from .positions import run_season_full, position_metrics
from .season import load_season, validate

ROOT = Path(__file__).resolve().parents[2]
PARAMS = ROOT / "params"

data = load_season()
base = json.loads((PARAMS / "global.json").read_text(encoding="utf-8"))
tuned_all = json.loads((PARAMS / "positions_tuned.json").read_text(encoding="utf-8"))["knobs"]
tuned_dyn = json.loads((PARAMS / "positions_tuned_dyn.json").read_text(encoding="utf-8"))["knobs"]

rows = []
for name, knobs in [("default", {}), ("tuned_all(noise=0.8)", tuned_all), ("tuned_dyn", tuned_dyn)]:
    g = dict(base)
    g.update(knobs)
    params = SimParams.load(PARAMS)
    params.glob = g
    full = run_season_full(n_runs=2000, seed=42, params=params, verbose=False)
    val = validate({k: full[k] for k in ("driver_points_mean", "constructor_points_mean", "sim_standings")}, data)
    m = position_metrics(full, data)
    rows.append({
        "params": name,
        "points_mae": val["points_mae"], "spearman": val["spearman"],
        "top10": val["top10_overlap"], "ctor_mae": val["ctor_points_mae"],
        "race_pos_mae": m["race_pos_mae"], "sprint_pos_mae": m["sprint_pos_mae"],
        "quali_pos_mae": m["quali_pos_mae"], "champ_rank_mae": m["champ_rank_mae"],
        "race_top10": m["race_top10"],
    })
    print(name, "->", {k: v for k, v in rows[-1].items() if k != "params"}, flush=True)

out = ROOT / "results" / "positions_compare.json"
out.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
print("\nEcrit dans", out)
