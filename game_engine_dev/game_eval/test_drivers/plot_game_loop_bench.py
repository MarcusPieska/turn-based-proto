#!/usr/bin/env python3
import sys
from pathlib import Path

import matplotlib.pyplot as plt

#================================================================================================================================
#=> - Load -
#================================================================================================================================

COLS = [
    "cities",
    "units",
    "bld",
    "techs",
    "farms",
    "mines",
    "plantations",
    "forts",
    "roads",
    "tiles_owned",
    "cities_conquered",
]

def load_bench(path: Path):
    turns = []
    rows = []
    with path.open() as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            if line.startswith("#"):
                body = line[1:].strip()
                if body.startswith("turns"):
                    parts = body.split()
                    turns = [int(x) for x in parts[1:]]
                continue
            vals = [int(x) for x in line.split(":")]
            if len(vals) != len(COLS):
                raise ValueError(f"{path}: expected {len(COLS)} cols, got {len(vals)}")
            rows.append(vals)
    if not rows:
        raise ValueError(f"{path}: no data rows")
    if not turns:
        turns = list(range(len(rows)))
    if len(turns) != len(rows):
        raise ValueError(f"{path}: turns={len(turns)} rows={len(rows)}")
    series = {name: [row[i] for row in rows] for i, name in enumerate(COLS)}
    return turns, series

#================================================================================================================================
#=> - Plot -
#================================================================================================================================

def plot_one(turns, series, label, out_path: Path, title: str):
    fig, axes = plt.subplots(4, 3, figsize=(12, 10), sharex=True)
    flat = axes.flatten()
    for i, name in enumerate(COLS):
        ax = flat[i]
        ax.plot(turns, series[name], linewidth=1.8, label=label)
        ax.set_title(name)
        ax.grid(True, alpha=0.3)
        ax.set_ylim(bottom=0)
    flat[-1].axis("off")
    fig.suptitle(title)
    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=140)
    plt.close(fig)
    print(f"wrote {out_path}")

def plot_compare(turns_a, series_a, turns_b, series_b, label_a, label_b, out_path: Path):
    fig, axes = plt.subplots(4, 3, figsize=(12, 10), sharex=True)
    flat = axes.flatten()
    for i, name in enumerate(COLS):
        ax = flat[i]
        ax.plot(turns_a, series_a[name], linewidth=1.8, label=label_a)
        ax.plot(turns_b, series_b[name], linewidth=1.8, label=label_b)
        ax.set_title(name)
        ax.grid(True, alpha=0.3)
        ax.set_ylim(bottom=0)
        if i == 0:
            ax.legend(fontsize=8)
    flat[-1].axis("off")
    fig.suptitle("Game loop bench compare")
    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=140)
    plt.close(fig)
    print(f"wrote {out_path}")

def write_delta(turns_a, series_a, turns_b, series_b, out_path: Path):
    n = min(len(turns_a), len(turns_b))
    with out_path.open("w") as f:
        f.write("# game_loop_bench_delta b_minus_a\n")
        f.write("# turns " + " ".join(str(turns_a[i]) for i in range(n)) + "\n")
        f.write("# " + ":".join(COLS) + "\n")
        for i in range(n):
            vals = [series_b[c][i] - series_a[c][i] for c in COLS]
            f.write(":".join(str(v) for v in vals) + "\n")
    print(f"wrote {out_path}")

#================================================================================================================================
#=> - Main -
#================================================================================================================================

def main():
    if len(sys.argv) == 3:
        bench = Path(sys.argv[1])
        out_dir = Path(sys.argv[2])
        turns, series = load_bench(bench)
        plot_one(turns, series, bench.stem, out_dir / "game_loop_bench.png", "Game loop bench")
        return 0
    if len(sys.argv) == 4:
        a = Path(sys.argv[1])
        b = Path(sys.argv[2])
        out_dir = Path(sys.argv[3])
        turns_a, series_a = load_bench(a)
        turns_b, series_b = load_bench(b)
        plot_compare(turns_a, series_a, turns_b, series_b, a.stem, b.stem, out_dir / "game_loop_bench_compare.png")
        write_delta(turns_a, series_a, turns_b, series_b, out_dir / "game_loop_bench_delta.txt")
        return 0
    print("usage: plot_game_loop_bench.py <bench.txt> <out_dir>")
    print("       plot_game_loop_bench.py <bench_a.txt> <bench_b.txt> <out_dir>")
    return 1

if __name__ == "__main__":
    raise SystemExit(main())

#================================================================================================================================
#=> - End of file -
#================================================================================================================================
